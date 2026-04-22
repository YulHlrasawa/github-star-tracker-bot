from telegram import Update
from telegram.ext import ContextTypes
from sqlalchemy import select
from bot.database import AsyncSessionLocal, User


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    async with AsyncSessionLocal() as db:
        stmt = select(User).where(User.telegram_id == user.id)
        result = await db.execute(stmt)
        db_user = result.scalar_one_or_none()

        if not db_user:
            db_user = User(telegram_id=user.id, username=user.username)
            db.add(db_user)
            await db.commit()

    text = (
        "GitHub Star Tracker — Growth Copilot\n\n"
        "Track stars, viral spikes, predictions, and competitors.\n\n"
        "Core commands:\n"
        "/add owner/repo — add repository\n"
        "/list — list tracked repos\n"
        "/remove — remove repository\n\n"
        "Analytics:\n"
        "/predict owner/repo — growth forecast\n"
        "/benchmark repo1 repo2 — compare up to 5 repos\n"
        "/wrapped — monthly statistics\n\n"
        "Settings:\n"
        "/status — subscription status\n"
        "/spy owner/repo — Spy Mode (Pro)\n"
        "/upgrade — upgrade to Pro\n\n"
        "Pro: 10 repositories, 5-minute checks, Spy Mode"
    )

    await update.message.reply_text(text, disable_web_page_preview=True)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await start(update, context)