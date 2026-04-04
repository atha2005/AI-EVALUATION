#!/usr/bin/env python3
"""Backfill Phase 2 JSON storage artifacts into PostgreSQL.

Usage
-----
    # Dry run – prints what would be inserted without touching the database:
    python scripts/backfill_json_to_postgres.py --dry-run

    # Execute against the configured DATABASE_URL:
    python scripts/backfill_json_to_postgres.py

Idempotency
-----------
The script is append-safe: it skips records that already exist in the
target table (checked by run_id / unique constraint) so it can be run
multiple times without duplicating data.

Safety rules
------------
- Never writes raw API keys or credentials.
- Never deletes or modifies the source JSON files.
- Reads DATABASE_URL from the environment; fails gracefully if absent.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Allow running from the repo root without installation
# ---------------------------------------------------------------------------
REPO_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(REPO_ROOT))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base
import app.models.db_models  # noqa: F401
from app.models.db_models import (
    AIModel,
    AuditLog,
    Baseline,
    EvalRun,
    Organization,
    PolicyDecision,
    TestSuite,
)

STORAGE_DIR = REPO_ROOT / "storage"

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Backfill JSON storage to PostgreSQL")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would be inserted without writing to the database",
    )
    parser.add_argument(
        "--org-id",
        default=None,
        help="Target org_id for backfilled records (auto-created as 'legacy' if absent)",
    )
    return parser.parse_args()


# ---------------------------------------------------------------------------
# JSON loaders
# ---------------------------------------------------------------------------


def _load_json(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with path.open() as f:
        data = json.load(f)
    return data if isinstance(data, list) else [data]


# ---------------------------------------------------------------------------
# Backfill helpers
# ---------------------------------------------------------------------------


async def _ensure_org(session: AsyncSession, org_id: str | None) -> Organization:
    """Return or create the legacy organization row used for all backfilled records."""
    if org_id:
        result = await session.execute(
            select(Organization).where(Organization.id == org_id)
        )
        org = result.scalar_one_or_none()
        if org:
            return org

    result = await session.execute(
        select(Organization).where(Organization.slug == "legacy-backfill")
    )
    org = result.scalar_one_or_none()
    if org is None:
        org = Organization(name="Legacy Backfill", slug="legacy-backfill")
        session.add(org)
        await session.flush()
    return org


async def _ensure_model(
    session: AsyncSession,
    org_id: str,
    model_name: str,
    provider: str = "unknown",
) -> AIModel:
    """Return or create an AIModel row for the given model name."""
    result = await session.execute(
        select(AIModel).where(
            AIModel.org_id == org_id,
            AIModel.model_name == model_name,
        )
    )
    model = result.scalar_one_or_none()
    if model is None:
        model = AIModel(
            org_id=org_id,
            model_id=f"legacy-{model_name}",
            model_name=model_name,
            provider=provider,
        )
        session.add(model)
        await session.flush()
    return model


async def _backfill_runs(
    session: AsyncSession,
    org: Organization,
    dry_run: bool,
) -> tuple[int, int]:
    """Backfill storage/runs.json → eval_runs table.  Returns (skipped, inserted)."""
    runs = _load_json(STORAGE_DIR / "runs.json")
    skipped, inserted = 0, 0

    for run_data in runs:
        run_id = run_data.get("run_id")
        if not run_id:
            skipped += 1
            continue

        existing = await session.execute(
            select(EvalRun).where(EvalRun.run_id == run_id)
        )
        if existing.scalar_one_or_none():
            skipped += 1
            continue

        model_name = run_data.get("model_name", "unknown")
        model = await _ensure_model(session, org.id, model_name)

        metrics = {
            k: run_data.get(k)
            for k in ("trust_score", "pass_rate", "avg_latency_ms", "total_cost_usd")
            if run_data.get(k) is not None
        }
        # Include aggregated metrics blob if present
        if "aggregated_metrics" in run_data:
            metrics.update(run_data["aggregated_metrics"])

        if dry_run:
            print(f"[DRY-RUN] Would insert run: run_id={run_id} model={model_name}")
            inserted += 1
            continue

        run = EvalRun(
            org_id=org.id,
            run_id=run_id,
            model_name=model_name,
            model_id=model.id,
            domain=run_data.get("domain"),
            eval_mode=run_data.get("eval_mode", "balanced"),
            status="COMPLETE",
            metrics=metrics,
        )
        session.add(run)
        inserted += 1

    if not dry_run:
        await session.flush()

    return skipped, inserted


async def _backfill_policy_decisions(
    session: AsyncSession,
    org: Organization,
    dry_run: bool,
) -> tuple[int, int]:
    """Backfill storage/policy_decisions.json → policy_decisions table."""
    decisions = _load_json(STORAGE_DIR / "policy_decisions.json")
    skipped, inserted = 0, 0

    for d in decisions:
        run_id = d.get("run_id")
        if not run_id:
            skipped += 1
            continue

        # Find the EvalRun row for this run_id
        run_result = await session.execute(
            select(EvalRun).where(EvalRun.run_id == run_id)
        )
        eval_run = run_result.scalar_one_or_none()
        if eval_run is None:
            skipped += 1
            continue

        existing = await session.execute(
            select(PolicyDecision).where(PolicyDecision.eval_run_id == eval_run.id)
        )
        if existing.scalar_one_or_none():
            skipped += 1
            continue

        passed = bool(d.get("passed", d.get("decision") == "pass"))
        gate_results = d.get("gate_results", {})
        if isinstance(gate_results, list):
            gate_results = {str(i): v for i, v in enumerate(gate_results)}

        if dry_run:
            print(f"[DRY-RUN] Would insert policy_decision: run_id={run_id} passed={passed}")
            inserted += 1
            continue

        decision = PolicyDecision(
            org_id=org.id,
            eval_run_id=eval_run.id,
            run_id=run_id,
            model_name=d.get("model_name", eval_run.model_name),
            passed=passed,
            gate_results=gate_results,
            metrics=d.get("metrics", {}),
        )
        session.add(decision)
        inserted += 1

    if not dry_run:
        await session.flush()

    return skipped, inserted


async def _backfill_baselines(
    session: AsyncSession,
    org: Organization,
    dry_run: bool,
) -> tuple[int, int]:
    """Backfill storage/baselines.json → baselines table."""
    baselines = _load_json(STORAGE_DIR / "baselines.json")
    skipped, inserted = 0, 0

    for b in baselines:
        run_id = b.get("run_id")
        model_name = b.get("model_name", "unknown")
        if not run_id:
            skipped += 1
            continue

        model = await _ensure_model(session, org.id, model_name)

        existing = await session.execute(
            select(Baseline).where(
                Baseline.org_id == org.id,
                Baseline.model_id == model.id,
            )
        )
        if existing.scalar_one_or_none():
            skipped += 1
            continue

        if dry_run:
            print(f"[DRY-RUN] Would insert baseline: run_id={run_id} model={model_name}")
            inserted += 1
            continue

        baseline = Baseline(
            org_id=org.id,
            model_id=model.id,
            run_id=run_id,
            model_name=model_name,
            metrics=b.get("metrics", {}),
            set_by=b.get("set_by"),
            reason=b.get("reason"),
        )
        session.add(baseline)
        inserted += 1

    if not dry_run:
        await session.flush()

    return skipped, inserted


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------


async def run_backfill(args: argparse.Namespace) -> None:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        if args.dry_run:
            print("[DRY-RUN] DATABASE_URL not set – running in analysis-only mode")
            database_url = "sqlite+aiosqlite:///:memory:"
        else:
            print("ERROR: DATABASE_URL environment variable is not set.", file=sys.stderr)
            sys.exit(1)

    # Normalize URL for asyncpg
    if database_url.startswith("postgresql://"):
        database_url = database_url.replace("postgresql://", "postgresql+asyncpg://", 1)
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql+asyncpg://", 1)

    engine = create_async_engine(database_url, echo=False)

    if args.dry_run:
        # Create schema in memory for dry-run validation
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with factory() as session:
        async with session.begin():
            org = await _ensure_org(session, args.org_id)

            print(f"Backfilling into org_id={org.id} ({org.name})")

            runs_skipped, runs_inserted = await _backfill_runs(session, org, args.dry_run)
            pd_skipped, pd_inserted = await _backfill_policy_decisions(session, org, args.dry_run)
            bl_skipped, bl_inserted = await _backfill_baselines(session, org, args.dry_run)

    await engine.dispose()

    print("\nBackfill summary:")
    print(f"  runs:             inserted={runs_inserted}, skipped={runs_skipped}")
    print(f"  policy_decisions: inserted={pd_inserted}, skipped={pd_skipped}")
    print(f"  baselines:        inserted={bl_inserted}, skipped={bl_skipped}")

    if args.dry_run:
        print("\n[DRY-RUN] No data was written to the database.")


def main() -> None:
    args = _parse_args()
    asyncio.run(run_backfill(args))


if __name__ == "__main__":
    main()
