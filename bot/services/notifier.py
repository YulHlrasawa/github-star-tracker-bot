from telegram import Bot
from bot.database import User, Repo


class Notifier:
    def __init__(self, bot: Bot):
        self.bot = bot

    async def send_star_notification(self, user: User, repo: Repo, new_count: int, new_stargazers: list, is_viral: bool = False):
        if repo.is_spy_mode:
            return
        text = f"New star on *{repo.full_name}*\nTotal: *{new_count}*"
        if new_stargazers:
            text += f"\nFrom: {', '.join('@' + s for s in new_stargazers[:5])}"
        if is_viral:
            text += "\nVIRAL SPIKE DETECTED"
        try:
            await self.bot.send_message(user.telegram_id, text, parse_mode='Markdown')
        except:
            pass

    async def send_viral_alert(self, user: User, repo: Repo, multiplier: float):
        text = f"VIRAL ALERT\n*{repo.full_name}* is growing {multiplier:.1f}x faster than usual"
        try:
            await self.bot.send_message(user.telegram_id, text, parse_mode='Markdown')
        except:
            pass