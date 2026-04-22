from datetime import datetime, timedelta
from sqlalchemy import select
from bot.database import StarSnapshot
from bot.config import config


class Predictor:
    def __init__(self, db):
        self.db = db
        self._cache = {}
        self._cache_time = {}

    async def get_daily_growth_rate(self, repo_id: int) -> float:
        cache_key = f"rate_{repo_id}"
        if cache_key in self._cache:
            cached_time = self._cache_time.get(cache_key)
            if cached_time and (datetime.utcnow() - cached_time).seconds < 300:
                return self._cache[cache_key]

        week_ago = datetime.utcnow() - timedelta(days=7)
        stmt = select(StarSnapshot).where(
            StarSnapshot.repo_id == repo_id,
            StarSnapshot.timestamp >= week_ago
        ).order_by(StarSnapshot.timestamp.asc())
        result = await self.db.execute(stmt)
        snaps = result.scalars().all()

        if len(snaps) < 2:
            rate = 0.0
        else:
            first, last = snaps[0], snaps[-1]
            days = (last.timestamp - first.timestamp).total_seconds() / 86400
            rate = (last.star_count - first.star_count) / days if days > 0 else 0.0

        self._cache[cache_key] = rate
        self._cache_time[cache_key] = datetime.utcnow()
        return rate

    async def detect_viral_spike(self, repo_id: int) -> tuple:
        cache_key = f"viral_{repo_id}"
        if cache_key in self._cache:
            cached_time = self._cache_time.get(cache_key)
            if cached_time and (datetime.utcnow() - cached_time).seconds < 300:
                return self._cache[cache_key]

        day_ago = datetime.utcnow() - timedelta(days=1)
        stmt = select(StarSnapshot).where(
            StarSnapshot.repo_id == repo_id,
            StarSnapshot.timestamp >= day_ago
        ).order_by(StarSnapshot.timestamp.asc())
        recent = (await self.db.execute(stmt)).scalars().all()

        week_ago = datetime.utcnow() - timedelta(days=8)
        week_before = datetime.utcnow() - timedelta(days=7)
        stmt_hist = select(StarSnapshot).where(
            StarSnapshot.repo_id == repo_id,
            StarSnapshot.timestamp >= week_ago,
            StarSnapshot.timestamp < week_before
        )
        historical = (await self.db.execute(stmt_hist)).scalars().all()

        if len(recent) < 2 or len(historical) < 2:
            result = (False, 1.0)
        else:
            def calc_rate(snaps):
                hours = (snaps[-1].timestamp - snaps[0].timestamp).total_seconds() / 3600
                return (snaps[-1].star_count - snaps[0].star_count) / hours if hours > 0 else 0.0

            r_rate = calc_rate(recent)
            h_rate = calc_rate(historical)
            mult = r_rate / h_rate if h_rate > 0 else r_rate
            result = (mult >= config.SPIKE_THRESHOLD_MULTIPLIER, mult)

        self._cache[cache_key] = result
        self._cache_time[cache_key] = datetime.utcnow()
        return result

    async def get_monthly_stats(self, repo_id: int) -> dict:
        month_ago = datetime.utcnow() - timedelta(days=30)
        stmt = select(StarSnapshot).where(
            StarSnapshot.repo_id == repo_id,
            StarSnapshot.timestamp >= month_ago
        ).order_by(StarSnapshot.timestamp.asc())
        result = await self.db.execute(stmt)
        snaps = result.scalars().all()

        if len(snaps) < 2:
            return {"gained": 0, "avg_daily": 0.0}

        first, last = snaps[0], snaps[-1]
        gained = last.star_count - first.star_count
        days = (last.timestamp - first.timestamp).days or 1
        return {"gained": gained, "avg_daily": gained / days}