# CLAUDE.md — Pointer File

Before touching any code, read in this order:
1. `AGENTS.md` — live task claims, blockers, completions
2. `PHASE_3_IMPLEMENTATION_GUIDE.md` — task scope and order
3. The specific task's target files

Full rules live in those two docs. What follows is the minimum you need on every turn.

---

## Stack (do not substitute)
- Backend: FastAPI · Pydantic · SQLAlchemy 2 async · Alembic · PostgreSQL · pgvector · Redis · Celery · WeasyPrint · Click · Rich
- Frontend: Next.js 14 App Router · TypeScript · Tailwind · Clerk · React Query · Zustand · Recharts · D3
- Platform: Railway · Docker Compose · Kubernetes · Prometheus/Grafana

## Hard Rules
- `app/core/schemas.py` is the single source of truth for domain Pydantic models.
- ORM models go in `app/models/db_models.py` — never redefine canonical schemas there.
- `run_id` is created once; never duplicate it or persist `"unknown"`.
- `app/main.py` and `api/main.py` are entrypoints only — no business logic inside.
- Every DB query must scope by `org_id` from verified auth context, never the request body.
- Every Phase 3 entity (except the org row) carries `org_id`.
- No hardcoded secrets. Read from env vars. Fail gracefully if missing.
- Dependencies use `>=` pins in `requirements.txt`. Never `==`.
- JSON storage is legacy — do not delete until migration parity is verified.

## Execution Loop (every task)
1. Read `AGENTS.md` + task block → confirm prerequisites.
2. Implement only files listed for the task.
3. Add/update tests for new behavior.
4. Run verification commands from the task block.
5. Prepare commit: `phase3(<task-id>): <imperative summary>` — do not auto-commit unless explicitly allowed.
6. Update `AGENTS.md` with completion note or blocker; release claim.

## When Things Break
- Test fails → stop, reproduce minimally, fix only task-caused defect, re-run.
- Dependency breaks → fix manifest (`>=` pin), re-run smoke tests, document in `.env.example`.
- Migration fails → fix Alembic script, re-run on clean DB, make backfills idempotent.
- Auth/tenant suspect → stop-the-line; add negative cross-org test before continuing.
- Secret missing → fail gracefully, record prerequisite, do not fake data.

## Definition of Done
All must be true: implementation matches task scope · tests pass · verification commands pass · no secrets exposed · org scoping preserved · `AGENTS.md` updated · commit message prepared.

## Do Not
- Reintroduce deleted files listed in `AGENTS.md`.
- Put business logic in `main.py`.
- Trust client-provided `org_id`.
- Skip verification.
- Change Phase 3 order silently.
- Mix frontend + backend + infra in one task.
