from datetime import datetime, timedelta
from telegram import Update, LabeledPrice
from telegram.ext import ContextTypes
from sqlalchemy import select, func
from bot.database import AsyncSessionLocal, User, Repo
from bot.config import config


async def upgrade(update: Update, context: ContextTypes.DEFAULT_TYPE):
    prices = [LabeledPrice("Pro Subscription (30 days)", 399)]
    await update.message.reply_invoice(
        title="GitHub Star Tracker Pro",
        description="10 repositories • 5-minute checks • Spy Mode • Full analytics",
        payload="pro_month",
        provider_token="",
        currency="XTR",
        prices=prices
    )


async def pre_checkout(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.pre_checkout_query.answer(ok=True)


async def successful_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    async with AsyncSessionLocal() as db:
        stmt = select(User).where(User.telegram_id == user.id)
        result = await db.execute(stmt)
        db_user = result.scalar_one_or_none()

        if not db_user:
            db_user = User(telegram_id=user.id)
            db.add(db_user)

        db_user.subscription_tier = 'pro'
        db_user.subscription_expires = datetime.utcnow() + timedelta(days=30)
        await db.commit()

    await update.message.reply_text("Pro subscription activated for 30 days")


async def spy_mode(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    if not context.args:
        await update.message.reply_text(
            "Specify repository.\nExample: `/spy owner/repo`",
            parse_mode="Markdown"
        )
        return

    full_name = context.args[0]

    async with AsyncSessionLocal() as db:
        stmt = select(User).where(User.telegram_id == user.id)
        result = await db.execute(stmt)
        db_user = result.scalar_one_or_none()

        if not db_user:
            await update.message.reply_text("Use /start first")
            return

        is_pro = db_user.subscription_tier == 'pro'
        if db_user.subscription_expires and db_user.subscription_expires < datetime.utcnow():
            is_pro = False

        if not is_pro:
            await update.message.reply_text(
                "Spy Mode requires Pro subscription.\nUse /upgrade to upgrade."
            )
            return

        stmt_repo = select(Repo).where(
            Repo.user_id == db_user.id,
            Repo.full_name == full_name
        )
        result_repo = await db.execute(stmt_repo)
        repo = result_repo.scalar_one_or_none()

        if not repo:
            await update.message.reply_text(
                f"Repository `{full_name}` is not tracked",
                parse_mode="Markdown"
            )
            return

        repo.is_spy_mode = not repo.is_spy_mode
        await db.commit()

        status_text = "ENABLED (silent mode)" if repo.is_spy_mode else "DISABLED (notifications on)"
        await update.message.reply_text(
            f"Spy Mode for `{full_name}`: {status_text}",
            parse_mode="Markdown"
        )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    async with AsyncSessionLocal() as db:
        stmt = select(User).where(User.telegram_id == user.id)
        result = await db.execute(stmt)
        db_user = result.scalar_one_or_none()

        if not db_user:
            await update.message.reply_text("Use /start first")
            return

        is_pro = db_user.subscription_tier == 'pro'
        if db_user.subscription_expires and db_user.subscription_expires < datetime.utcnow():
            is_pro = False
            db_user.subscription_tier = 'free'
            await db.commit()

        stmt_count = select(func.count(Repo.id)).where(Repo.user_id == db_user.id, Repo.is_spy_mode == False)
        result_count = await db.execute(stmt_count)
        active = result_count.scalar() or 0

        max_repos = 10 if is_pro else 1

        text = "*Subscription Status*\n\n"
        text += f"Plan: *{'PRO' if is_pro else 'FREE'}*\n"
        text += f"Repositories: *{active}/{max_repos}*\n"

        if is_pro and db_user.subscription_expires:
            days_left = (db_user.subscription_expires - datetime.utcnow()).days
            text += f"Days left: *{days_left}*\n"

        await update.message.reply_text(text, parse_mode="Markdown")


async def admin_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    if user.id not in config.ADMIN_IDS:
        await update.message.reply_text("Access denied")
        return

    async with AsyncSessionLocal() as db:
        stmt_users = select(func.count(User.id))
        result_users = await db.execute(stmt_users)
        total_users = result_users.scalar() or 0

        stmt_pro = select(func.count(User.id)).where(User.subscription_tier == 'pro')
        result_pro = await db.execute(stmt_pro)
        total_pro = result_pro.scalar() or 0

        stmt_repos = select(func.count(Repo.id))
        result_repos = await db.execute(stmt_repos)
        total_repos = result_repos.scalar() or 0

        text = "*Admin Statistics*\n\n"
        text += f"Total users: *{total_users}*\n"
        text += f"Pro subscriptions: *{total_pro}*\n"
        text += f"Tracked repos: *{total_repos}*\n"

        await update.message.reply_text(text, parse_mode="Markdown")