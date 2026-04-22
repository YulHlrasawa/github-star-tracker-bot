from telegram import Update
from telegram.ext import ContextTypes
from sqlalchemy import select
from bot.database import AsyncSessionLocal, Repo


async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data.startswith("remove_"):
        repo_id = int(query.data.split("_")[1])

        async with AsyncSessionLocal() as db:
            repo = await db.get(Repo, repo_id)
            if repo:
                name = repo.full_name
                await db.delete(repo)
                await db.commit()
                await query.edit_message_text(f"Stopped tracking `{name}`", parse_mode="Markdown")
            else:
                await query.edit_message_text("Repository not found")