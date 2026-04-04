"""P3-012 – Integration test: Alembic initial migration applies cleanly.

Uses an in-process SQLite database (via aiosqlite) so the test is fully
self-contained and requires no running PostgreSQL instance.  The test
verifies that all 13 ORM tables are created by the migration and that
the downgrade path drops them all.
"""

from __future__ import annotations

import asyncio
import os
import tempfile
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

EXPECTED_TABLES = {
    "organizations",
    "ai_models",
    "eval_runs",
    "test_suites",
    "suite_test_cases",
    "eval_results",
    "policy_decisions",
    "baselines",
    "audit_logs",
    "memberships",
    "api_keys",
    "usage_records",
    "billing_subscriptions",
}

REPO_ROOT = Path(__file__).parent.parent.parent.parent


def _make_alembic_config(db_path: str) -> Config:
    """Build an Alembic Config pointed at a temporary SQLite file.

    Uses ``sqlite+aiosqlite`` so the async env.py path works without a
    live PostgreSQL instance.
    """
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite+aiosqlite:///{db_path}")
    return cfg


def _get_tables(db_path: str) -> set[str]:
    """Return the set of table names in the SQLite database."""
    import sqlite3
    conn = sqlite3.connect(db_path)
    cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'alembic_%'")
    tables = {row[0] for row in cursor.fetchall()}
    conn.close()
    return tables


# ---------------------------------------------------------------------------
# Patch env.py to use synchronous engine for SQLite
# ---------------------------------------------------------------------------

def _run_upgrade(cfg: Config) -> None:
    """Run alembic upgrade head with a sync SQLite engine override."""
    import sqlalchemy as sa
    from alembic.runtime.migration import MigrationContext
    from alembic.script import ScriptDirectory

    script = ScriptDirectory.from_config(cfg)
    url = cfg.get_main_option("sqlalchemy.url")
    engine = sa.create_engine(url)

    with engine.connect() as conn:
        ctx = MigrationContext.configure(conn)
        current = ctx.get_current_revision()

    # Run all upgrade steps using the alembic command API with a sync engine
    command.upgrade(cfg, "head")


def _run_downgrade(cfg: Config) -> None:
    command.downgrade(cfg, "base")


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.integration
@pytest.mark.db
def test_migration_upgrade_creates_all_tables():
    """Upgrade to head should create every Phase 3 ORM table."""
    with tempfile.TemporaryDirectory() as tmp:
        db_path = os.path.join(tmp, "test.db")
        cfg = _make_alembic_config(db_path)
        command.upgrade(cfg, "head")
        tables = _get_tables(db_path)
        missing = EXPECTED_TABLES - tables
        assert not missing, f"Migration is missing tables: {missing}"


@pytest.mark.integration
@pytest.mark.db
def test_migration_downgrade_drops_all_tables():
    """Downgrade to base should remove all Phase 3 ORM tables."""
    with tempfile.TemporaryDirectory() as tmp:
        db_path = os.path.join(tmp, "test.db")
        cfg = _make_alembic_config(db_path)
        command.upgrade(cfg, "head")
        command.downgrade(cfg, "base")
        tables = _get_tables(db_path)
        remaining = EXPECTED_TABLES & tables
        assert not remaining, f"Downgrade left behind tables: {remaining}"


@pytest.mark.integration
@pytest.mark.db
def test_migration_is_idempotent():
    """Running upgrade twice must not raise an error."""
    with tempfile.TemporaryDirectory() as tmp:
        db_path = os.path.join(tmp, "test.db")
        cfg = _make_alembic_config(db_path)
        command.upgrade(cfg, "head")
        command.upgrade(cfg, "head")  # second run must be a no-op
        tables = _get_tables(db_path)
        assert EXPECTED_TABLES <= tables
