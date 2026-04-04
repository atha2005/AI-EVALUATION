"""Base repository pattern for Phase 3.

All concrete repositories inherit from ``BaseRepository`` which holds a
reference to the ``AsyncSession`` injected at construction time.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession


class BaseRepository:
    """Base class for all Phase 3 async repositories."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @property
    def session(self) -> AsyncSession:
        return self._session
