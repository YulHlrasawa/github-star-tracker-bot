import asyncio
from datetime import datetime
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, PreCheckoutQueryHandler, MessageHandler, filters
from sqlalchemy import select
from bot.config import config
from bot.database import init_db, AsyncSessionLocal, Repo, User, StarSnapshot
from bot.services.github_poller import GitHubPoller
from bot.services.predictor import Predictor
from bot.services.notifier import Notifier
from bot.logger import logger
from bot.handlers import (
    start, help_command,
    add_repo, list_repos, remove_repo,
    predict, benchmark, wrapped,
    upgrade, pre_checkout, successful_payment,
    button_callback, spy_mode, status, admin_stats
)


async def check_single_repo(repo, user, poller, predictor, notifier, db, now, retry=0):
    try:
        changed, new_count, new_etag, new_stargazers = await poller.check_star_change(repo, db)

        if changed:
            logger.info(f"Star change: {repo.full_name}: {repo.last_star_count} -> {new_count}")

            await poller.take_snapshot(db, repo.id, new_count)

            repo.last_star_count = new_count
            repo.etag = new_etag

            is_viral, mult = await predictor.detect_viral_spike(repo.id)

            await notifier.send_star_notification(
                user, repo, new_count, new_stargazers, is_viral
            )

            if is_viral and not repo.is_spy_mode:
                await notifier.send_viral_alert(user, repo, mult)

        repo.last_checked = now
        return True

    except Exception as e:
        logger.error(f"Check failed {repo.full_name} (attempt {retry+1}): {e}")
        if retry < 2:
            await asyncio.sleep(2)
            return await check_single_repo(repo, user, poller, predictor, notifier, db, now, retry + 1)
        return False


async def check_due_repos(context):
    async with AsyncSessionLocal() as db:
        now = datetime.utcnow()

        stmt = select(Repo, User).join(User, Repo.user_id == User.id)
        result = await db.execute(stmt)
        repo_user_pairs = result.all()

        if not repo_user_pairs:
            return

        due_pairs = []
        for repo, user in repo_user_pairs:
            if user is None:
                logger.warning(f"Repo {repo.id} ({repo.full_name}) has no user, skipping")
                continue

            is_pro = user.subscription_tier == 'pro'
            if user.subscription_expires and user.subscription_expires < now:
                is_pro = False

            interval = config.DEFAULT_PRO_INTERVAL if is_pro else config.DEFAULT_FREE_INTERVAL

            if repo.last_checked is None or (now - repo.last_checked).total_seconds() >= interval:
                due_pairs.append((repo, user))

        if not due_pairs:
            return

        logger.info(f"Scheduler: checking {len(due_pairs)} repos")

        poller = GitHubPoller(config.GITHUB_TOKEN)
        predictor = Predictor(db)
        notifier = Notifier(context.bot)

        semaphore = asyncio.Semaphore(5)

        async def check_with_limit(repo, user):
            async with semaphore:
                return await check_single_repo(repo, user, poller, predictor, notifier, db, now)

        tasks = [check_with_limit(repo, user) for repo, user in due_pairs]
        await asyncio.gather(*tasks, return_exceptions=True)

        await db.commit()
        await poller.close()

    logger.info("Scheduler: check cycle completed")


async def error_handler(update, context):
    logger.error(f"Update {update} caused error: {context.error}")


async def post_init(app: Application):
    await init_db()
    logger.info("Database initialized")

    app.job_queue.run_repeating(
        check_due_repos,
        interval=60,
        first=10,
        name="check_due_repos"
    )

    logger.info("Scheduler started")


def main():
    app = Application.builder().token(config.BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("add", add_repo))
    app.add_handler(CommandHandler("list", list_repos))
    app.add_handler(CommandHandler("remove", remove_repo))
    app.add_handler(CommandHandler("predict", predict))
    app.add_handler(CommandHandler("benchmark", benchmark))
    app.add_handler(CommandHandler("wrapped", wrapped))
    app.add_handler(CommandHandler("upgrade", upgrade))
    app.add_handler(CommandHandler("spy", spy_mode))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("admin", admin_stats))

    app.add_handler(PreCheckoutQueryHandler(pre_checkout))
    app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment))
    app.add_handler(CallbackQueryHandler(button_callback))

    app.add_error_handler(error_handler)
    app.post_init = post_init

    logger.info("GitHub Star Tracker Bot started")
    app.run_polling()


if __name__ == "__main__":
    main()