"""SQLAlchemy 2.x models and session helpers.

Sync engine on purpose — async SQLAlchemy adds complexity that rarely
pays off in a Telegram bot. Wrap blocking calls in `asyncio.to_thread`
when calling from handlers.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import BigInteger, Boolean, DateTime, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from .config import settings


class Base(DeclarativeBase):
    pass


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class UserProfile(Base):
    __tablename__ = "user_profiles"

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    username: Mapped[Optional[str]] = mapped_column(String(64), default=None)
    is_banned: Mapped[bool] = mapped_column(Boolean, default=False)
    ban_reason: Mapped[Optional[str]] = mapped_column(String(255), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        onupdate=_utc_now,
    )


_engine = create_engine(
    settings.database_url,
    pool_size=5,
    max_overflow=10,
    pool_pre_ping=True,
)


def init_db() -> None:
    """Create tables if they don't exist. Use Alembic in production."""
    Base.metadata.create_all(_engine)


def upsert_profile(user_id: int, username: str | None) -> UserProfile:
    """Insert or update a user profile. Idempotent."""
    with Session(_engine) as session:
        existing = session.execute(
            select(UserProfile).where(UserProfile.user_id == user_id)
        ).scalar_one_or_none()
        if existing:
            existing.username = username
            existing.last_seen_at = _utc_now()
            session.commit()
            return existing
        row = UserProfile(user_id=user_id, username=username)
        session.add(row)
        session.commit()
        session.refresh(row)
        return row


def get_profile(user_id: int) -> UserProfile | None:
    with Session(_engine) as session:
        return session.execute(
            select(UserProfile).where(UserProfile.user_id == user_id)
        ).scalar_one_or_none()


def set_banned(user_id: int, banned: bool, reason: str | None = None) -> None:
    with Session(_engine) as session:
        profile = session.execute(
            select(UserProfile).where(UserProfile.user_id == user_id)
        ).scalar_one_or_none()
        if not profile:
            return
        profile.is_banned = banned
        profile.ban_reason = reason
        session.commit()
