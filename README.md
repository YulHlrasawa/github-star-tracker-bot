# github-star-tracker-bot
Telegram bot that tracks GitHub stars. Real-time notifications, milestone predictions, viral growth detection, competitor tracking, /wrapped stats. Free tier + Telegram Stars monetization built-in.
## Features
Real-time star tracking with stargazer usernames. Milestone predictions for 100, 500, 1000, 5000, 10000 stars. Viral spike detection comparing 24h growth against historical baseline. Spy Mode for silent competitor tracking (Pro). Benchmark up to 5 repositories by growth rate. Monthly statistics summary via /wrapped. Built-in monetization via Telegram Stars with Free and Pro tiers.
## Tech Stack
Python 3.11, python-telegram-bot 20.x, aiohttp, SQLAlchemy 2.x, aiosqlite, ETag-based GitHub API caching. PostgreSQL ready.
## Quick Start
git clone https://github.com/YulHlrasawa/github-star-tracker-bot.git
cd github-star-tracker-bot
pip install -r requirements.txt
Create .env file:
BOT_TOKEN=your_telegram_bot_token
GITHUB_TOKEN=your_github_personal_access_token
ADMIN_IDS=123456789
DEFAULT_FREE_INTERVAL=3600
DEFAULT_PRO_INTERVAL=300
SPIKE_THRESHOLD_MULTIPLIER=5
Run:
python -m bot.main
## Commands
/start - setup and command overview
/help - same as start
/add owner/repo - add repository
/list - show tracked repositories
/remove - remove repository
/predict owner/repo - growth forecast
/benchmark repo1 repo2 - compare up to 5 repositories
/wrapped - monthly statistics
/status - subscription status
/spy owner/repo - toggle Spy Mode (Pro only)
/upgrade - upgrade to Pro via Telegram Stars
/admin - admin statistics (restricted)
## Project Structure
bot/
  main.py
  config.py
  database.py
  logger.py
  handlers/
    start.py
    repo_management.py
    analytics.py
    settings.py
    callback.py
  services/
    github_poller.py
    predictor.py
    notifier.py

## License

MIT

## Author

YulHlrasawa
Custom bot development: kwork.ru/user/yulhirasawa
