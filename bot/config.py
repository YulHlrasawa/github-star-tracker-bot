import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    BOT_TOKEN = os.getenv("BOT_TOKEN")
    GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
    ADMIN_IDS = [int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip()]

    DEFAULT_FREE_INTERVAL = int(os.getenv("DEFAULT_FREE_INTERVAL", 3600))
    DEFAULT_PRO_INTERVAL = int(os.getenv("DEFAULT_PRO_INTERVAL", 300))
    SPIKE_THRESHOLD_MULTIPLIER = float(os.getenv("SPIKE_THRESHOLD_MULTIPLIER", 5))


config = Config()

if not config.BOT_TOKEN or not config.GITHUB_TOKEN:
    raise ValueError("BOT_TOKEN and GITHUB_TOKEN are required in .env file")