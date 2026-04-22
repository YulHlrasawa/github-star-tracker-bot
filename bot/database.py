import os
from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Boolean, ForeignKey
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.orm import declarative_base

os.makedirs("data", exist_ok=True)

engine = create_async_engine("sqlite+aiosqlite:///data/bot.db", echo=False)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)

Base = declarative_base()


class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True)
    telegram_id = Column(Integer, unique=True, nullable=False, index=True)
    username = Column(String, nullable=True)
    subscription_tier = Column(String, default='free')
    subscription_expires = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class Repo(Base):
    __tablename__ = 'repos'
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    full_name = Column(String, nullable=False)
    last_star_count = Column(Integer, default=0)
    etag = Column(String, nullable=True)
    is_spy_mode = Column(Boolean, default=False)
    last_checked = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class StarSnapshot(Base):
    __tablename__ = 'star_snapshots'
    id = Column(Integer, primary_key=True)
    repo_id = Column(Integer, ForeignKey('repos.id'), nullable=False, index=True)
    star_count = Column(Integer, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)


class Stargazer(Base):
    __tablename__ = 'stargazers'
    id = Column(Integer, primary_key=True)
    repo_id = Column(Integer, ForeignKey('repos.id'), nullable=False, index=True)
    username = Column(String, nullable=False)
    location = Column(String, nullable=True)
    avatar_url = Column(String, nullable=True)
    first_seen = Column(DateTime, default=datetime.utcnow)


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)