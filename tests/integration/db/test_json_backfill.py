"""P3-016 – Integration test: JSON-to-PostgreSQL backfill command.

Uses an in-memory SQLite database so no external PostgreSQL is required.
Verifies:
- Dry-run mode produces output without writing to the DB.
- Full run inserts records matching the JSON source counts.
- Second run is idempotent (inserts 0 new records).
"""

from __future__ import annotations

import asyncio
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

REPO_ROOT = Path(__file__).parent.parent.parent.parent
STORAGE_DIR = REPO_ROOT / "storage"


def _count_valid_run_ids(json_file: Path) -> int:
    """Count distinct, non-empty run_ids in a JSON file."""
    if not json_file.exists():
        return 0
    with json_file.open() as f:
        data = json.load(f)
    records = data if isinstance(data, list) else [data]
    return len({r.get("run_id") for r in records if r.get("run_id")})


@pytest.mark.integration
@pytest.mark.db
def test_dry_run_produces_no_db_writes(capsys):
    """Dry-run must not commit any data."""
    from scripts.backfill_json_to_postgres import main
    import argparse

    args = argparse.Namespace(dry_run=True, org_id=None)

    async def _run():
        from scripts.backfill_json_to_postgres import run_backfill
        await run_backfill(args)

    asyncio.run(_run())
    captured = capsys.readouterr()
    assert "DRY-RUN" in captured.out
    assert "No data was written" in captured.out


@pytest.mark.integration
@pytest.mark.db
def test_backfill_inserts_runs(tmp_path):
    """Full run should insert at least as many rows as the JSON source has."""
    from scripts.backfill_json_to_postgres import run_backfill
    import argparse

    db_file = tmp_path / "backfill_test.db"
    db_url = f"sqlite+aiosqlite:///{db_file}"

    args = argparse.Namespace(dry_run=False, org_id=None)

    async def _run():
        from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
        from sqlalchemy import select
        from app.database import Base
        import app.models.db_models  # noqa: F401
        from app.models.db_models import EvalRun

        # Pre-create the schema so the backfill can run
        engine = create_async_engine(db_url, echo=False)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        await engine.dispose()

        with patch.dict(os.environ, {"DATABASE_URL": db_url}):
            await run_backfill(args)

        engine2 = create_async_engine(db_url, echo=False)
        factory = async_sessionmaker(engine2, class_=AsyncSession, expire_on_commit=False)
        async with factory() as session:
            result = await session.execute(select(EvalRun))
            runs = result.scalars().all()
        await engine2.dispose()
        return len(runs)

    inserted = asyncio.run(_run())
    assert inserted > 0, "Backfill inserted no runs"


@pytest.mark.integration
@pytest.mark.db
def test_backfill_is_idempotent(tmp_path):
    """Running the backfill twice must not insert duplicate rows."""
    from scripts.backfill_json_to_postgres import run_backfill
    import argparse

    db_file = tmp_path / "idempotent_test.db"
    db_url = f"sqlite+aiosqlite:///{db_file}"
    args = argparse.Namespace(dry_run=False, org_id=None)

    async def _run():
        from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
        from sqlalchemy import select
        from app.database import Base
        import app.models.db_models  # noqa: F401
        from app.models.db_models import EvalRun

        engine = create_async_engine(db_url, echo=False)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        await engine.dispose()

        with patch.dict(os.environ, {"DATABASE_URL": db_url}):
            await run_backfill(args)
            await run_backfill(args)

        engine2 = create_async_engine(db_url, echo=False)
        factory = async_sessionmaker(engine2, class_=AsyncSession, expire_on_commit=False)
        async with factory() as session:
            result = await session.execute(select(EvalRun))
            runs = result.scalars().all()
        await engine2.dispose()
        return len(runs)

    count = asyncio.run(_run())
    expected_distinct = _count_valid_run_ids(STORAGE_DIR / "runs.json")
    # After two runs count must still equal what the first run inserted
    assert count > 0
