"""Database models and session management using SQLAlchemy."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import Boolean, DateTime, Integer, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool


def utc_now() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Base declarative class for SQLAlchemy models."""


class Palette(Base):
    """Color palette entity stored in SQLite/PostgreSQL."""

    __tablename__ = "palettes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    colors_json: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False, default="general")
    tags_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    is_favorite: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    likes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    @property
    def colors(self) -> list[str]:
        return json.loads(self.colors_json)

    @colors.setter
    def colors(self, values: list[str]) -> None:
        self.colors_json = json.dumps(values, ensure_ascii=False)

    @property
    def tags(self) -> list[str]:
        return json.loads(self.tags_json)

    @tags.setter
    def tags(self, values: list[str]) -> None:
        self.tags_json = json.dumps(values, ensure_ascii=False)

    def to_dict(self) -> dict[str, Any]:
        """Serialize palette entity to JSON-ready dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "colors": self.colors,
            "category": self.category,
            "tags": self.tags,
            "is_favorite": bool(self.is_favorite),
            "likes": int(self.likes),
            "created_at": _format_iso(self.created_at),
            "updated_at": _format_iso(self.updated_at),
        }


def _format_iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def init_database(database_url: str) -> sessionmaker:
    """Create SQLAlchemy engine, ensure tables exist, and return sessionmaker."""
    if database_url.startswith("sqlite:///") and ":memory:" not in database_url:
        db_file = Path(database_url.replace("sqlite:///", "", 1))
        if not db_file.is_absolute():
            db_file = Path.cwd() / db_file
        db_file.parent.mkdir(parents=True, exist_ok=True)
        engine_kwargs: dict[str, Any] = {
            "connect_args": {"check_same_thread": False},
        }
    elif ":memory:" in database_url:
        engine_kwargs = {
            "connect_args": {"check_same_thread": False},
            "poolclass": StaticPool,
        }
    else:
        engine_kwargs = {}

    engine = create_engine(database_url, future=True, **engine_kwargs)
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session_factory.engine = engine  # type: ignore[attr-defined]
    return session_factory
