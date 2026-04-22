import aiohttp
import asyncio
from datetime import datetime
from typing import Tuple, List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from bot.database import Repo, StarSnapshot, Stargazer
from bot.logger import logger


class GitHubPoller:
    def __init__(self, token: str):
        self.token = token
        self.http = None

    async def _get_http(self):
        if not self.http or self.http.closed:
            connector = aiohttp.TCPConnector(limit=10, limit_per_host=5)
            self.http = aiohttp.ClientSession(
                headers={
                    "Authorization": f"token {self.token}",
                    "Accept": "application/vnd.github.v3+json",
                    "User-Agent": "GitHub-Star-Tracker-Bot"
                },
                connector=connector
            )
        return self.http

    async def check_repo_exists(self, full_name: str) -> Tuple[bool, int, Optional[str]]:
        http = await self._get_http()
        try:
            async with http.get(f"https://api.github.com/repos/{full_name}") as r:
                if r.status == 200:
                    data = await r.json()
                    return True, data.get("stargazers_count", 0), None
                return False, 0, f"Error {r.status}"
        except Exception as e:
            return False, 0, str(e)

    async def check_star_change(self, repo: Repo, db: AsyncSession) -> Tuple[bool, int, Optional[str], List[str]]:
        http = await self._get_http()
        headers = {"If-None-Match": repo.etag} if repo.etag else {}

        try:
            async with http.get(
                f"https://api.github.com/repos/{repo.full_name}",
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=10)
            ) as r:
                if r.status == 304:
                    return False, repo.last_star_count, repo.etag, []
                if r.status != 200:
                    return False, repo.last_star_count, repo.etag, []

                data = await r.json()
                new_count = data.get("stargazers_count", repo.last_star_count)
                new_etag = r.headers.get("ETag")

                if new_count == repo.last_star_count:
                    return False, new_count, new_etag, []

                new_stargazers = await self._get_new_stargazers(repo, db)
                return True, new_count, new_etag, new_stargazers

        except asyncio.TimeoutError:
            logger.warning(f"Timeout checking {repo.full_name}")
            return False, repo.last_star_count, repo.etag, []
        except Exception as e:
            logger.error(f"Error checking {repo.full_name}: {e}")
            return False, repo.last_star_count, repo.etag, []

    async def _get_new_stargazers(self, repo: Repo, db: AsyncSession) -> List[str]:
        http = await self._get_http()

        stmt = select(Stargazer.username).where(Stargazer.repo_id == repo.id)
        result = await db.execute(stmt)
        known = set(result.scalars().all())

        new_stargazers = []
        try:
            async with http.get(
                f"https://api.github.com/repos/{repo.full_name}/stargazers",
                params={"per_page": 10, "page": 1},
                headers={"Accept": "application/vnd.github.v3+json"},
                timeout=aiohttp.ClientTimeout(total=5)
            ) as resp:
                if resp.status == 200:
                    stargazers = await resp.json()
                    for sg in stargazers:
                        username = sg.get("login")
                        if username and username not in known:
                            new_stargazers.append(username)
                            known.add(username)

                            db.add(Stargazer(
                                repo_id=repo.id,
                                username=username,
                                avatar_url=sg.get("avatar_url")
                            ))

                    if new_stargazers:
                        await db.flush()
        except Exception as e:
            logger.error(f"Failed to fetch stargazers: {e}")

        return new_stargazers

    async def take_snapshot(self, db: AsyncSession, repo_id: int, count: int):
        db.add(StarSnapshot(repo_id=repo_id, star_count=count, timestamp=datetime.utcnow()))
        await db.flush()

    async def close(self):
        if self.http and not self.http.closed:
            await self.http.close()