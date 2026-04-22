import re
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from sqlalchemy import select, func
from bot.database import AsyncSessionLocal, User, Repo
from bot.services.github_poller import GitHubPoller
from bot.config import config


def parse_repo(input_str: str) -> str | None:
    match = re.search(r'(?:github\.com/)?([^/]+/[^/\s]+)', input_str)
    return match.group(1).rstrip('/') if match else None


async def add_repo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: `/add owner/repo`", parse_mode="Markdown")
        return

    full_name = parse_repo(context.args[0])
    if not full_name:
        await update.message.reply_text("Invalid format")
        return

    async with AsyncSessionLocal() as db:
        stmt = select(User).where(User.telegram_id == update.effective_user.id)
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()

        if not user:
            user = User(telegram_id=update.effective_user.id, username=update.effective_user.username)
            db.add(user)
            await db.commit()
            await db.refresh(user)

        stmt_count = select(func.count(Repo.id)).where(Repo.user_id == user.id, Repo.is_spy_mode == False)
        result_count = await db.execute(stmt_count)
        active = result_count.scalar() or 0

        is_pro = user.subscription_tier == 'pro'
        if user.subscription_expires and user.subscription_expires < datetime.utcnow():
            is_pro = False
        max_repos = 10 if is_pro else 1

        if active >= max_repos:
            await update.message.reply_text(f"Limit reached ({max_repos}). Use /upgrade to get Pro.")
            return

        stmt_dup = select(Repo).where(Repo.user_id == user.id, Repo.full_name == full_name)
        result_dup = await db.execute(stmt_dup)
        if result_dup.scalar_one_or_none():
            await update.message.reply_text(f"Already tracking: `{full_name}`", parse_mode="Markdown")
            return

        poller = GitHubPoller(config.GITHUB_TOKEN)
        exists, stars, _ = await poller.check_repo_exists(full_name)
        await poller.close()

        if not exists:
            await update.message.reply_text(f"Repository not found: {full_name}")
            return

        repo = Repo(user_id=user.id, full_name=full_name, last_star_count=stars)
        db.add(repo)
        await db.commit()

        await update.message.reply_text(f"Added `{full_name}` ({stars} stars)", parse_mode="Markdown")


async def list_repos(update: Update, context: ContextTypes.DEFAULT_TYPE):
    async with AsyncSessionLocal() as db:
        stmt = select(User).where(User.telegram_id == update.effective_user.id)
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()

        if not user:
            await update.message.reply_text("Use /start first")
            return

        stmt_repos = select(Repo).where(Repo.user_id == user.id)
        result_repos = await db.execute(stmt_repos)
        repos = result_repos.scalars().all()

        if not repos:
            await update.message.reply_text("No repositories tracked.")
            return

        text = "*Tracked repositories:*\n\n"
        for r in repos:
            mode = "[Spy]" if r.is_spy_mode else ""
            text += f"{mode} `{r.full_name}` — {r.last_star_count} stars\n"
        await update.message.reply_text(text, parse_mode="Markdown")


async def remove_repo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    if context.args:
        full_name = parse_repo(context.args[0])
        if not full_name:
            await update.message.reply_text("Invalid format")
            return

        async with AsyncSessionLocal() as db:
            stmt_user = select(User).where(User.telegram_id == user.id)
            result_user = await db.execute(stmt_user)
            db_user = result_user.scalar_one_or_none()

            if not db_user:
                await update.message.reply_text("No repositories")
                return

            stmt_repo = select(Repo).where(Repo.user_id == db_user.id, Repo.full_name == full_name)
            result_repo = await db.execute(stmt_repo)
            repo = result_repo.scalar_one_or_none()

            if not repo:
                await update.message.reply_text(f"{full_name} is not tracked")
                return

            await db.delete(repo)
            await db.commit()
            await update.message.reply_text(f"Stopped tracking `{full_name}`", parse_mode="Markdown")
        return

    async with AsyncSessionLocal() as db:
        stmt_user = select(User).where(User.telegram_id == user.id)
        result_user = await db.execute(stmt_user)
        db_user = result_user.scalar_one_or_none()

        if not db_user:
            await update.message.reply_text("No repositories")
            return

        stmt_repos = select(Repo).where(Repo.user_id == db_user.id)
        result_repos = await db.execute(stmt_repos)
        repos = result_repos.scalars().all()

        if not repos:
            await update.message.reply_text("No repositories")
            return

        keyboard = [
            [InlineKeyboardButton(f"Remove {r.full_name} ({r.last_star_count} stars)", callback_data=f"remove_{r.id}")]
            for r in repos
        ]
        await update.message.reply_text("Select repository to remove:", reply_markup=InlineKeyboardMarkup(keyboard))