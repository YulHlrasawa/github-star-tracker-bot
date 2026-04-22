from telegram import Update
from telegram.ext import ContextTypes
from sqlalchemy import select
from bot.database import AsyncSessionLocal, User, Repo
from bot.services.predictor import Predictor
from bot.services.github_poller import GitHubPoller
from bot.config import config
from bot.logger import logger


async def predict(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: /predict owner/repo")
        return

    full_name = context.args[0]

    async with AsyncSessionLocal() as db:
        stmt_user = select(User).where(User.telegram_id == update.effective_user.id)
        result_user = await db.execute(stmt_user)
        user = result_user.scalar_one_or_none()

        if not user:
            await update.message.reply_text("Use /start first")
            return

        stmt_repo = select(Repo).where(Repo.user_id == user.id, Repo.full_name == full_name)
        result_repo = await db.execute(stmt_repo)
        repo = result_repo.scalar_one_or_none()

        if not repo:
            await update.message.reply_text(f"Repository {full_name} is not tracked")
            return

        predictor = Predictor(db)
        rate = await predictor.get_daily_growth_rate(repo.id)
        is_viral, mult = await predictor.detect_viral_spike(repo.id)

        milestones = [100, 500, 1000, 5000, 10000]
        next_ms = next((m for m in milestones if m > repo.last_star_count), None)

        text = f"*Forecast for* `{full_name}`\n\n"
        text += f"Current stars: *{repo.last_star_count}*\n"
        text += f"Growth rate: *{rate:.1f}* stars/day\n"

        if next_ms and rate > 0:
            days = int((next_ms - repo.last_star_count) / rate)
            text += f"\nNext milestone: *{next_ms}* stars\n"
            text += f"Estimated: *{days}* days\n"

        if is_viral:
            text += f"\n*VIRAL SPIKE DETECTED* (growth x{mult:.1f})"

        await update.message.reply_text(text, parse_mode="Markdown")


async def benchmark(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 2:
        await update.message.reply_text("Usage: /benchmark owner/repo1 owner/repo2")
        return

    repos_to_check = context.args[:5]
    logger.info(f"Benchmark requested for: {repos_to_check}")

    async with AsyncSessionLocal() as db:
        predictor = Predictor(db)
        poller = GitHubPoller(config.GITHUB_TOKEN)
        results = []

        for full_name in repos_to_check:
            stmt = select(Repo).where(Repo.full_name == full_name)
            result = await db.execute(stmt)
            repo = result.scalar_one_or_none()

            if repo:
                rate = await predictor.get_daily_growth_rate(repo.id)
                results.append((full_name, repo.last_star_count, rate, True))
            else:
                exists, stars, _ = await poller.check_repo_exists(full_name)
                if exists:
                    results.append((full_name, stars, 0.0, False))
                else:
                    results.append((full_name, None, None, False))

        await poller.close()

        if not results:
            await update.message.reply_text("Could not fetch data")
            return

        text = "*Benchmark Results*\n\n"
        text += "Repository | Stars | Growth/day\n"
        text += "-----------|-------|-----------\n"

        for name, stars, rate, tracked in results:
            if stars is not None:
                track_icon = "✓" if tracked else "🌐"
                if rate > 0:
                    text += f"{track_icon} `{name}` | {stars} | {rate:.1f}\n"
                else:
                    text += f"{track_icon} `{name}` | {stars} | —\n"
            else:
                text += f"✗ `{name}` | not found | —\n"

        valid_results = [(n, s, r) for n, s, r, _ in results if s is not None and r is not None]
        if len(valid_results) >= 2:
            sorted_results = sorted(valid_results, key=lambda x: x[2], reverse=True)
            leader = sorted_results[0]
            text += f"\n*Leader:* `{leader[0]}` ({leader[2]:.1f} stars/day)"

        await update.message.reply_text(text, parse_mode="Markdown")


async def wrapped(update: Update, context: ContextTypes.DEFAULT_TYPE):
    async with AsyncSessionLocal() as db:
        stmt_user = select(User).where(User.telegram_id == update.effective_user.id)
        result_user = await db.execute(stmt_user)
        user = result_user.scalar_one_or_none()

        if not user:
            await update.message.reply_text("Use /start first")
            return

        stmt_repos = select(Repo).where(Repo.user_id == user.id)
        result_repos = await db.execute(stmt_repos)
        repos = result_repos.scalars().all()

        if not repos:
            await update.message.reply_text("No tracked repositories")
            return

        predictor = Predictor(db)
        text = "*Monthly Statistics*\n\n"

        total_gained = 0
        for repo in repos:
            stats = await predictor.get_monthly_stats(repo.id)
            gained = stats["gained"]
            total_gained += gained
            text += f"`{repo.full_name}`: +{gained} stars ({stats['avg_daily']:.1f}/day)\n"

        text += f"\n*Total this month: +{total_gained} stars*"

        await update.message.reply_text(text, parse_mode="Markdown")