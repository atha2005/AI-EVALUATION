# PHASE_3_IMPLEMENTATION_GUIDE.md

## Purpose
This document is the implementation blueprint for Phase 3 Final. It is intentionally operational, dependency-ordered, and atomic.

Source inputs used to build this guide:
- Current repository state
- `AGENTS.md`
- `phase3_final.docx`

## Phase 3 Context
Current stack in the repository:
- Python backend under `api/` and `app/`
- FastAPI API service
- Pydantic schemas and LLM-judge evaluation pipeline
- JSON-backed persistence under `storage/`
- Static frontend at `frontend/index.html`
- Railway deployment orientation

Phase 1 delivered:
- Canonical schemas
- Real adapters
- Metrics aggregation
- Policy, regression, and drift foundations
- Structured test generation

Phase 2 delivered:
- LLM-as-judge routing
- AI-generated suites
- FastAPI run APIs
- Compliance JSON reports
- Run comparison and leaderboard support
- A working deployed evaluation path

End goal of Phase 3 Final:
- Replace prototype persistence and UI with a production-grade multi-tenant platform
- Add PostgreSQL, Redis, Celery, Clerk, Next.js 14, pgvector, PDF reporting, CLI automation, adversarial intelligence, behavioral analytics, fairness, billing, and production deployment scaffolding

## Working Rules
- Read `AGENTS.md` before claiming any task.
- Follow task order exactly unless the user explicitly changes priority.
- One task means one focus. Do not widen scope.
- If a task depends on missing prerequisites, mark it blocked and stop.
- Update `AGENTS.md` before and after work.
- Standard commit format for every task: `phase3(<task-id>): <imperative summary>`
- If the environment does not allow commits, prepare the exact commit message and stop before `git commit`.

## Status Conventions
Use these statuses in `AGENTS.md`, not by rewriting this guide:
- `TODO`
- `CLAIMED`
- `IN_PROGRESS`
- `BLOCKED`
- `DONE`

## Cutover Strategy
- Consolidate duplicate pipeline logic before adding more orchestration layers.
- Introduce PostgreSQL in parallel with legacy JSON storage.
- Backfill and verify parity before switching writes.
- Introduce Celery and Redis before frontend real-time work.
- Enforce auth and org scoping before multi-tenant UI work.
- Replace the static frontend only after the Next.js shell builds.
- Add adversarial and behavioral modules after the infrastructure layer exists.
- Do not remove legacy compatibility surfaces until the final verification task passes.

## Track A - Foundation

### P3-001 Expand the centralized Phase 3 settings contract
Depends on: none
Why: Phase 3 adds PostgreSQL, Redis, Celery, Clerk, Stripe, WebSocket, Railway, and monitoring settings. Centralizing them first prevents inconsistent environment parsing.
Files: `app/core/settings.py`, `.env.example`, `tests/unit/test_settings.py`
Steps:
1. Expand `app/core/settings.py` so it exposes typed configuration for database, Redis, Celery, Clerk, Stripe, frontend API URLs, Railway, pgvector, and monitoring settings.
2. Preserve existing Phase 2 environment variables so the current pipeline still boots.
3. Add every new variable to `.env.example` with unambiguous placeholder values and comments.
4. Add tests for required variables, optional defaults, and error messages for missing mandatory values.
Verification:
1. Run `python -m pytest tests/unit/test_settings.py -q`.
2. Run `python -m compileall app/core/settings.py`.
Commit: `phase3(P3-001): expand phase3 settings contract`

### P3-002 Add backend Phase 3 dependency pins
Depends on: P3-001
Why: The infrastructure and data migration tasks depend on explicit Python dependencies being present and pinned in one place.
Files: `requirements.txt`, `tests/unit/test_backend_dependencies.py`
Steps:
1. Add minimum-version pins for SQLAlchemy async, Alembic, asyncpg, psycopg2-binary, redis, celery, flower, bcrypt, pgvector, jinja2, click, rich, and any backend Phase 3 library required by the blueprint.
2. Keep the repository rule of using `>=` pins only.
3. Add a small import smoke test that imports each new package without executing runtime behavior.
Verification:
1. Run `python -m pytest tests/unit/test_backend_dependencies.py -q`.
2. Run `python -c "import sqlalchemy, alembic, redis, celery, jinja2, click, rich"`.
Commit: `phase3(P3-002): add phase3 backend dependency pins`

### P3-003 Extract a shared evaluation runner service
Depends on: P3-001, P3-002
Why: `api/main.py` and `app/main.py` both contain evaluation orchestration. Phase 3 cannot safely add Celery, DB writes, and auth until one shared runner owns the flow.
Files: `app/services/evaluation_runner.py`, `app/services/__init__.py`, `api/main.py`, `app/main.py`, `tests/unit/test_evaluation_runner.py`
Steps:
1. Create `app/services/evaluation_runner.py` and move the reusable evaluation flow into it without changing external behavior.
2. Keep `api/main.py` and `app/main.py` as thin orchestration layers that call the shared service.
3. Preserve run identity, suite generation, evaluator routing, aggregation, policy, regression, and drift semantics.
4. Add tests that assert the shared runner returns the same structured output expected by both entrypoints.
Verification:
1. Run `python -m pytest tests/unit/test_evaluation_runner.py -q`.
2. Run `python -m compileall app/services/evaluation_runner.py api/main.py app/main.py`.
Commit: `phase3(P3-003): extract shared evaluation runner service`

### P3-004 Create a versioned FastAPI router layout
Depends on: P3-003
Why: Phase 3 introduces many new endpoints. The API needs a clean `/api/v1` layout before auth, DB, and queue changes spread further.
Files: `api/main.py`, `api/routers/__init__.py`, `api/routers/health.py`, `api/routers/runs.py`, `api/routers/models.py`, `tests/integration/api/test_router_mounts.py`
Steps:
1. Create `api/routers/` and move route registration into router modules.
2. Mount all new work under `/api/v1`.
3. Keep the current `/api/*` endpoints as temporary wrappers or aliases until final cutover.
4. Add an integration test that verifies the v1 routes are mounted and health still resolves.
Verification:
1. Run `python -m pytest tests/integration/api/test_router_mounts.py -q`.
2. Run `python -m compileall api/main.py api/routers`.
Commit: `phase3(P3-004): add versioned fastapi router layout`

### P3-005 Create the Phase 3 test harness skeleton
Depends on: P3-002, P3-004
Why: Later tasks require repeatable unit and integration verification. The repository currently has no structured Phase 3 test harness.
Files: `tests/conftest.py`, `tests/unit/__init__.py`, `tests/integration/__init__.py`, `tests/fixtures/__init__.py`, `pytest.ini`
Steps:
1. Create the `tests/unit`, `tests/integration`, and `tests/fixtures` structure.
2. Add shared fixtures for temporary storage paths, fake adapters, test DB URLs, and Redis URLs.
3. Add `pytest.ini` markers for `unit`, `integration`, `db`, `api`, `queue`, and `frontend_contract`.
4. Add one smoke test that proves the harness loads.
Verification:
1. Run `python -m pytest tests/unit -q`.
2. Run `python -m pytest tests/integration -q -m "not db and not queue"`.
Commit: `phase3(P3-005): add phase3 test harness skeleton`

### P3-006 Record Phase 2 baseline smoke coverage
Depends on: P3-003, P3-005
Why: The migration tracks need a known-good baseline so later regressions can be attributed correctly.
Files: `tests/integration/test_phase2_baseline_smoke.py`, `AGENTS.md`
Steps:
1. Add integration smoke coverage for the current evaluation path, current FastAPI health/status behavior, and current JSON-backed run persistence.
2. Keep the tests narrow and non-networked by stubbing provider calls where necessary.
3. Record the exact baseline command set and expected output pattern in `AGENTS.md`.
Verification:
1. Run `python -m pytest tests/integration/test_phase2_baseline_smoke.py -q`.
2. Run the current API smoke command path once and capture the result in the log.
Commit: `phase3(P3-006): add phase2 baseline smoke verification`

## Track B - PostgreSQL Data Layer

### P3-007 Create the async database engine and session factory
Depends on: P3-001, P3-002
Why: Every persistence task after this depends on a single async DB entrypoint.
Files: `app/database.py`, `tests/unit/test_database_config.py`
Steps:
1. Create `app/database.py` with async engine creation, session factory, declarative base export, and `get_db()` dependency.
2. Support `DATABASE_URL` from settings and make the module safe to import in tests.
3. Add a unit test that verifies engine and session objects are configured correctly from env.
Verification:
1. Run `python -m pytest tests/unit/test_database_config.py -q`.
2. Run `python -m compileall app/database.py`.
Commit: `phase3(P3-007): add async database session scaffold`

### P3-008 Define ORM entities for organizations, models, and runs
Depends on: P3-007
Why: These are the root records for tenancy, model registration, and run tracking.
Files: `app/models/db_models.py`, `tests/unit/test_db_models_core.py`
Steps:
1. Add ORM models for `Organization`, `AIModel`, and `EvalRun`.
2. Include `org_id` foreign keys, timestamps, provider/model metadata, and run state fields exactly once.
3. Mirror the fields the current pipeline already uses: `run_id`, `model_name`, `domain`, `eval_mode`, `metrics`, `completed_at`.
4. Add tests for column presence, constraints, and relationship wiring.
Verification:
1. Run `python -m pytest tests/unit/test_db_models_core.py -q`.
2. Run `python -m compileall app/models/db_models.py`.
Commit: `phase3(P3-008): add core organization model and run orm entities`

### P3-009 Define ORM entities for suites, tests, and results
Depends on: P3-008
Why: Test suites and evaluation results are the bulk of the platform's persisted data and must be relational before queueing and reporting work.
Files: `app/models/db_models.py`, `tests/unit/test_db_models_results.py`
Steps:
1. Add ORM models for `TestSuite`, `TestCase`, and `EvalResult`.
2. Persist prompt, expected value, category, risk level, generated-by metadata, judge metadata, score, pass/fail, reason, and signals.
3. Ensure `org_id` exists on each non-organization table and relationships back to runs and suites are defined.
4. Add tests that verify JSONB defaults and foreign-key constraints.
Verification:
1. Run `python -m pytest tests/unit/test_db_models_results.py -q`.
2. Run `python -m compileall app/models/db_models.py`.
Commit: `phase3(P3-009): add suite test and result orm entities`

### P3-010 Define ORM entities for policy, baseline, and audit records
Depends on: P3-008
Why: Governance, regression, and auditability are Phase 2 strengths and must survive the storage migration intact.
Files: `app/models/db_models.py`, `tests/unit/test_db_models_governance.py`
Steps:
1. Add ORM models for `PolicyDecision`, `Baseline`, and `AuditLog`.
2. Persist gate results, model linkage, metrics JSON, user/action metadata, and timestamps.
3. Keep the schema compatible with the current policy, regression, and compliance logic.
4. Add tests for required fields and relationship paths.
Verification:
1. Run `python -m pytest tests/unit/test_db_models_governance.py -q`.
2. Run `python -m compileall app/models/db_models.py`.
Commit: `phase3(P3-010): add governance baseline and audit orm entities`

### P3-011 Define ORM entities for memberships, API keys, usage, and billing
Depends on: P3-008
Why: Multi-tenant access control and monetization require first-class persistence, not ad hoc JSON or env state.
Files: `app/models/db_models.py`, `tests/unit/test_db_models_access.py`
Steps:
1. Add ORM models for organization membership, scoped API keys, usage counters, and billing/subscription state.
2. Include role, scope, last-used metadata, hashed-key storage, request counters, and plan identifiers.
3. Keep raw secrets out of the schema.
4. Add tests covering uniqueness, foreign keys, and safe defaults.
Verification:
1. Run `python -m pytest tests/unit/test_db_models_access.py -q`.
2. Run `python -m compileall app/models/db_models.py`.
Commit: `phase3(P3-011): add access usage and billing orm entities`

### P3-012 Initialize Alembic and generate the initial schema migration
Depends on: P3-008, P3-009, P3-010, P3-011
Why: ORM models are not actionable until schema migrations exist and are repeatable.
Files: `alembic.ini`, `alembic/env.py`, `alembic/versions/*.py`, `tests/integration/db/test_initial_migration.py`
Steps:
1. Initialize Alembic for the repository and configure it for the async SQLAlchemy engine.
2. Import the ORM metadata into Alembic autogeneration.
3. Generate and review the initial migration covering every table defined so far.
4. Add an integration test that applies the migration to a clean test database.
Verification:
1. Run `alembic upgrade head`.
2. Run `python -m pytest tests/integration/db/test_initial_migration.py -q`.
Commit: `phase3(P3-012): initialize alembic and initial schema migration`

### P3-013 Create repositories for organizations, models, and runs
Depends on: P3-007, P3-012
Why: Service code should not issue raw ORM queries everywhere. Repositories centralize org-scoped persistence.
Files: `app/repositories/base.py`, `app/repositories/organization_repository.py`, `app/repositories/model_repository.py`, `app/repositories/run_repository.py`, `tests/unit/test_run_repository.py`
Steps:
1. Create a base repository pattern that accepts `AsyncSession`.
2. Add async repository methods for create, fetch, list, and update operations on organizations, models, and runs.
3. Require `org_id` in every read/write path except organization bootstrap by external Clerk org id.
4. Add repository tests using a temporary database.
Verification:
1. Run `python -m pytest tests/unit/test_run_repository.py -q`.
2. Run `python -m compileall app/repositories`.
Commit: `phase3(P3-013): add organization model and run repositories`

### P3-014 Create repositories for suites, results, policy, baseline, and audit
Depends on: P3-013
Why: The evaluation pipeline and compliance surfaces need repository-backed persistence before JSON cutover.
Files: `app/repositories/suite_repository.py`, `app/repositories/result_repository.py`, `app/repositories/policy_repository.py`, `app/repositories/baseline_repository.py`, `app/repositories/audit_repository.py`, `tests/unit/test_result_repository.py`
Steps:
1. Create repositories for suites, test cases, evaluation results, policy decisions, baselines, and audit logs.
2. Support bulk inserts for results and test cases to keep run execution efficient.
3. Keep all fetches scoped by `org_id`.
4. Add unit tests for insert, list, and filtered retrieval behavior.
Verification:
1. Run `python -m pytest tests/unit/test_result_repository.py -q`.
2. Run `python -m compileall app/repositories`.
Commit: `phase3(P3-014): add suite result and governance repositories`

### P3-015 Create repositories for memberships, API keys, usage, and billing
Depends on: P3-013
Why: Auth, RBAC, rate limiting, billing, and usage enforcement must share one persistence layer.
Files: `app/repositories/membership_repository.py`, `app/repositories/api_key_repository.py`, `app/repositories/usage_repository.py`, `app/repositories/billing_repository.py`, `tests/unit/test_access_repositories.py`
Steps:
1. Create repository methods for member lookup, role lookup, key creation, key revocation, usage increments, and plan retrieval.
2. Make API-key reads hash-safe and never return raw secret material.
3. Add tests for scope filtering and usage counter increments.
Verification:
1. Run `python -m pytest tests/unit/test_access_repositories.py -q`.
2. Run `python -m compileall app/repositories`.
Commit: `phase3(P3-015): add access usage and billing repositories`

### P3-016 Create the JSON-to-PostgreSQL backfill command
Depends on: P3-012, P3-014, P3-015
Why: Existing historical data must be moved before new writes switch to PostgreSQL.
Files: `scripts/backfill_json_to_postgres.py`, `tests/integration/db/test_json_backfill.py`, `storage_migrations/README.md`
Steps:
1. Create a one-time backfill command that reads legacy JSON files from `storage/`.
2. Map runs, suites, policy decisions, regressions, drift artifacts, and compliance references into relational records.
3. Make the command idempotent and append-safe.
4. Add a parity test that verifies counts and key identifiers match between JSON input and DB output.
Verification:
1. Run `python scripts/backfill_json_to_postgres.py --dry-run`.
2. Run `python -m pytest tests/integration/db/test_json_backfill.py -q`.
Commit: `phase3(P3-016): add json to postgres backfill command`

### P3-017 Cut over run and suite persistence to repositories
Depends on: P3-003, P3-014, P3-016
Why: PostgreSQL must become the write path before queueing, auth, and reporting layers are built on top of it.
Files: `app/services/evaluation_runner.py`, `api/main.py`, `app/main.py`, `app/registry/run_store.py`, `app/testgen/suite_store.py`, `tests/integration/test_repository_persistence_cutover.py`
Steps:
1. Replace new run, suite, and result writes with repository calls.
2. Keep legacy JSON loaders available only for read-only fallback and migration verification.
3. Remove any new-write path that still appends to `storage/*.json`.
4. Add an integration test that proves a run completes and persists to PostgreSQL without touching JSON write paths.
Verification:
1. Run `python -m pytest tests/integration/test_repository_persistence_cutover.py -q`.
2. Run one local evaluation and confirm new rows exist in PostgreSQL while JSON write timestamps do not change.
Commit: `phase3(P3-017): cut over run and suite persistence to repositories`

## Track C - Queueing and Real-Time Execution

### P3-018 Create the Celery application and Redis broker configuration
Depends on: P3-001, P3-002
Why: Long-running evaluations need a real task queue before the frontend can stream progress or the API can return immediately.
Files: `app/celery_app.py`, `tests/unit/test_celery_config.py`
Steps:
1. Create `app/celery_app.py` with Redis broker and result backend configuration.
2. Set JSON serialization, task tracking, and safe retry-friendly defaults.
3. Add a unit test that verifies the Celery app loads broker configuration from settings.
Verification:
1. Run `python -m pytest tests/unit/test_celery_config.py -q`.
2. Run `python -m compileall app/celery_app.py`.
Commit: `phase3(P3-018): add celery app and redis broker config`

### P3-019 Implement the persisted run state transition helper
Depends on: P3-013, P3-018
Why: Queue workers need one canonical state machine for crash recovery, progress reporting, and auditability.
Files: `app/services/run_state.py`, `tests/unit/test_run_state_machine.py`
Steps:
1. Create a run-state service that enforces the allowed transitions `PENDING -> QUEUED -> GENERATING_TESTS -> EXECUTING -> EVALUATING -> AGGREGATING -> COMPLETE | FAILED`.
2. Persist each transition through the run repository.
3. Attach timestamps and error details where applicable.
4. Add tests for valid and invalid transitions.
Verification:
1. Run `python -m pytest tests/unit/test_run_state_machine.py -q`.
2. Run `python -m compileall app/services/run_state.py`.
Commit: `phase3(P3-019): add persisted evaluation run state machine`

### P3-020 Implement the Celery evaluation task
Depends on: P3-003, P3-017, P3-018, P3-019
Why: The API must enqueue runs instead of executing them inline.
Files: `app/tasks/eval_tasks.py`, `tests/integration/queue/test_eval_task.py`
Steps:
1. Create `run_evaluation_task` in `app/tasks/eval_tasks.py`.
2. Load the run from PostgreSQL, transition through the state machine, call the shared evaluation runner, and persist outputs.
3. Add retries with bounded delay for recoverable failures.
4. Add an integration test that exercises a queued run end to end with fake adapters.
Verification:
1. Run `python -m pytest tests/integration/queue/test_eval_task.py -q`.
2. Run `celery -A app.celery_app inspect ping`.
Commit: `phase3(P3-020): add celery evaluation task`

### P3-021 Add Redis progress publishing and ETA calculation
Depends on: P3-018, P3-020
Why: Both the API and the future dashboard need per-run progress updates during execution.
Files: `app/services/progress_bus.py`, `tests/unit/test_progress_bus.py`
Steps:
1. Create a service that publishes per-run progress messages to Redis pub/sub.
2. Include completed count, total count, percent complete, latest result summary, and ETA.
3. Call the publisher after each test execution or evaluation milestone.
4. Add tests for payload shape and ETA calculation.
Verification:
1. Run `python -m pytest tests/unit/test_progress_bus.py -q`.
2. Run `python -m compileall app/services/progress_bus.py`.
Commit: `phase3(P3-021): add redis progress publisher`

### P3-022 Add database-backed run creation and progress endpoints
Depends on: P3-004, P3-013, P3-020, P3-021
Why: The frontend and CLI need stable run APIs that create runs, queue work, and fetch current progress from PostgreSQL plus Redis-backed state.
Files: `api/routers/runs.py`, `tests/integration/api/test_run_endpoints_v1.py`
Steps:
1. Add `POST /api/v1/runs` that creates an `EvalRun` row and enqueues the Celery task.
2. Add `GET /api/v1/runs/{run_id}` and `GET /api/v1/runs/{run_id}/progress`.
3. Return queue state, current status, percent complete, ETA, and final metrics when done.
4. Preserve the legacy endpoints as thin compatibility wrappers until final cutover.
Verification:
1. Run `python -m pytest tests/integration/api/test_run_endpoints_v1.py -q`.
2. Submit a test run and confirm the API returns immediately with a queued state.
Commit: `phase3(P3-022): add queued run creation and progress endpoints`

### P3-023 Add the WebSocket progress stream and legacy bridge
Depends on: P3-021, P3-022
Why: Phase 3 dashboard progress is real-time, not polling-only.
Files: `api/routers/stream.py`, `tests/integration/api/test_run_progress_ws.py`
Steps:
1. Add a WebSocket endpoint that subscribes to the Redis pub/sub channel for a run.
2. Forward progress payloads until completion or disconnect.
3. If a temporary SSE bridge is needed for the Next.js proxy route, keep it as a thin translation layer over the same progress messages.
4. Add an integration test that asserts multiple progress messages arrive in order.
Verification:
1. Run `python -m pytest tests/integration/api/test_run_progress_ws.py -q`.
2. Manually connect to the socket during a sample run and confirm progress updates stream live.
Commit: `phase3(P3-023): add websocket run progress stream`

## Track D - Authentication, Tenancy, RBAC, and Billing Core

### P3-024 Add Clerk JWT verification with JWKS caching
Depends on: P3-001, P3-018
Why: All multi-tenant routing depends on verified user and organization claims.
Files: `app/auth.py`, `tests/unit/test_clerk_verifier.py`
Steps:
1. Implement Clerk JWT verification against the Clerk JWKS endpoint.
2. Cache JWKS responses with a 24-hour TTL in Redis.
3. Return normalized claims with `user_id`, `org_id`, and email.
4. Add tests for valid token parsing, invalid signatures, and cache hits.
Verification:
1. Run `python -m pytest tests/unit/test_clerk_verifier.py -q`.
2. Run `python -m compileall app/auth.py`.
Commit: `phase3(P3-024): add clerk jwt verification`

### P3-025 Add current-user and current-org dependencies
Depends on: P3-013, P3-024
Why: Endpoint handlers and workers need one safe way to resolve tenant context.
Files: `api/deps.py`, `tests/unit/test_api_deps.py`
Steps:
1. Create `get_current_user()` and `get_current_org()` dependencies.
2. Resolve organizations by verified Clerk org id from the token.
3. Never trust an org identifier from the request body once these dependencies exist.
4. Add tests for missing org, missing token, and successful org lookup.
Verification:
1. Run `python -m pytest tests/unit/test_api_deps.py -q`.
2. Run `python -m compileall api/deps.py`.
Commit: `phase3(P3-025): add current user and organization dependencies`

### P3-026 Add the organization sync endpoint
Depends on: P3-013, P3-025
Why: The frontend needs a way to bootstrap organization rows on first login.
Files: `api/routers/auth.py`, `tests/integration/api/test_auth_sync.py`
Steps:
1. Add `POST /api/v1/auth/sync`.
2. Accept Clerk org metadata, create or update the organization row, and return normalized org data.
3. Do not require an existing organization row before this endpoint runs.
4. Add an integration test that proves repeated syncs are idempotent.
Verification:
1. Run `python -m pytest tests/integration/api/test_auth_sync.py -q`.
2. Call the endpoint twice and confirm only one organization row exists.
Commit: `phase3(P3-026): add organization sync endpoint`

### P3-027 Scope all API and worker data access by organization
Depends on: P3-020, P3-025, P3-026
Why: Multi-tenancy is a hard rule, and Phase 3 introduces far more persisted data than the prototype handled.
Files: `api/routers/*.py`, `app/tasks/eval_tasks.py`, `app/repositories/*.py`, `tests/integration/api/test_org_isolation.py`
Steps:
1. Require `get_current_org()` in every protected API route.
2. Pass `org_id` into Celery tasks and repository calls.
3. Remove any code path that trusts `org_id` from the client body or query string.
4. Add a negative integration test proving one org cannot read another org's run.
Verification:
1. Run `python -m pytest tests/integration/api/test_org_isolation.py -q`.
2. Manually verify cross-org access returns `403`.
Commit: `phase3(P3-027): enforce organization scoping across api and workers`

### P3-028 Implement the membership and RBAC service
Depends on: P3-011, P3-015, P3-027
Why: The platform's owner, admin, member, and viewer roles must be enforceable before model, suite, and approval workflows are added.
Files: `app/services/rbac.py`, `tests/unit/test_rbac.py`
Steps:
1. Implement role definitions and permission checks for owner, admin, member, and viewer.
2. Resolve role assignments from organization membership records.
3. Expose helper functions for route-level authorization checks.
4. Add tests for positive and negative permission cases.
Verification:
1. Run `python -m pytest tests/unit/test_rbac.py -q`.
2. Run `python -m compileall app/services/rbac.py`.
Commit: `phase3(P3-028): add organization rbac service`

### P3-029 Apply RBAC guards to mutating endpoints
Depends on: P3-028
Why: Having roles in the database is not enough; route behavior must reflect them.
Files: `api/routers/*.py`, `tests/integration/api/test_rbac_enforcement.py`
Steps:
1. Require appropriate roles for run creation, model registration, suite generation, approval actions, and administrative settings.
2. Keep read-only routes available to viewer users where appropriate.
3. Return clear authorization errors.
4. Add integration tests covering each role against at least one protected endpoint.
Verification:
1. Run `python -m pytest tests/integration/api/test_rbac_enforcement.py -q`.
2. Manually confirm a viewer cannot create a run.
Commit: `phase3(P3-029): apply rbac guards to protected endpoints`

### P3-030 Implement the API key service with hashing and scopes
Depends on: P3-011, P3-015
Why: Phase 3 requires machine-to-machine access, scoped automation, and revocable API credentials.
Files: `app/services/api_keys.py`, `tests/unit/test_api_keys.py`
Steps:
1. Create API key generation, hashing, verification, revocation, and scope resolution logic.
2. Store only bcrypt hashes and metadata in the database.
3. Track `last_used_at` and request counters.
4. Add tests proving raw secrets are never recoverable after creation.
Verification:
1. Run `python -m pytest tests/unit/test_api_keys.py -q`.
2. Run `python -m compileall app/services/api_keys.py`.
Commit: `phase3(P3-030): add scoped api key service`

### P3-031 Add API key management endpoints and audit logging
Depends on: P3-010, P3-030
Why: Human administrators need a supported way to issue, list, and revoke keys, and those actions must be auditable.
Files: `api/routers/api_keys.py`, `app/services/audit_log.py`, `tests/integration/api/test_api_key_endpoints.py`
Steps:
1. Add create, list, and revoke endpoints for API keys.
2. Return the raw key only once at creation time.
3. Write audit log rows for create, revoke, and failed verification attempts.
4. Add integration tests for lifecycle behavior.
Verification:
1. Run `python -m pytest tests/integration/api/test_api_key_endpoints.py -q`.
2. Create and revoke a key, then confirm audit rows exist.
Commit: `phase3(P3-031): add api key management endpoints`

### P3-032 Implement Redis token-bucket rate limiting
Depends on: P3-018, P3-030, P3-031
Why: Plan enforcement and abuse protection depend on request throttling by API key and tier.
Files: `app/services/rate_limit.py`, `api/deps.py`, `tests/unit/test_rate_limit.py`
Steps:
1. Implement a Redis-backed token-bucket limiter keyed by API key and plan.
2. Apply it to machine-access API flows.
3. Return clear rate-limit errors with retry hints.
4. Add tests for token consumption and refill behavior.
Verification:
1. Run `python -m pytest tests/unit/test_rate_limit.py -q`.
2. Simulate repeated requests and confirm the limiter blocks after the configured threshold.
Commit: `phase3(P3-032): add redis token bucket rate limiting`

### P3-033 Add usage metering and quota enforcement
Depends on: P3-015, P3-032
Why: Billing, plan limits, and admin reporting all require accurate per-org usage data.
Files: `app/services/usage_meter.py`, `api/deps.py`, `tests/unit/test_usage_meter.py`, `tests/integration/api/test_plan_limits.py`
Steps:
1. Implement per-org usage counting for runs, tests, judge calls, storage, and API usage.
2. Update counters during run execution and API requests.
3. Enforce plan limits at the API layer with `402` responses when limits are exceeded.
4. Add unit and integration tests for quota increments and enforcement.
Verification:
1. Run `python -m pytest tests/unit/test_usage_meter.py -q`.
2. Run `python -m pytest tests/integration/api/test_plan_limits.py -q`.
Commit: `phase3(P3-033): add usage metering and quota enforcement`

### P3-034 Add Stripe billing synchronization
Depends on: P3-011, P3-015, P3-033
Why: Paid plans cannot be enforced or visualized until subscription state enters the platform.
Files: `api/routers/billing.py`, `app/services/billing.py`, `tests/integration/api/test_billing_webhook.py`
Steps:
1. Implement Stripe webhook handling for subscription create, update, cancel, and payment failure events.
2. Map Stripe subscription state to organization plan state.
3. Persist billing metadata without storing raw payment details.
4. Add integration tests for webhook signature validation and state sync.
Verification:
1. Run `python -m pytest tests/integration/api/test_billing_webhook.py -q`.
2. Replay a sample webhook payload and confirm the organization plan updates.
Commit: `phase3(P3-034): add stripe billing synchronization`

## Track E - Frontend Application

### P3-035 Replace the static frontend with a Next.js 14 app scaffold
Depends on: P3-004
Why: The Phase 3 dashboard specification cannot be implemented in the current single-file static UI.
Files: `frontend/package.json`, `frontend/next.config.js`, `frontend/tsconfig.json`, `frontend/src/app/layout.tsx`, `frontend/src/app/page.tsx`, `frontend/src/styles/globals.css`, `frontend/legacy-static/index.html`
Steps:
1. Preserve the current static UI under `frontend/legacy-static/`.
2. Initialize a Next.js 14 App Router project in `frontend/` with TypeScript, Tailwind, and `src/`.
3. Add standard scripts for `dev`, `build`, `start`, and `typecheck`.
4. Confirm the app boots with a placeholder layout and a redirect target page.
Verification:
1. Run `cd frontend && npm install`.
2. Run `cd frontend && npm run typecheck && npm run build`.
Commit: `phase3(P3-035): scaffold nextjs frontend application`

### P3-036 Add Clerk authentication to the frontend
Depends on: P3-034, P3-035
Why: Dashboard routes must be authenticated before real tenant data is shown.
Files: `frontend/middleware.ts`, `frontend/src/app/layout.tsx`, `frontend/src/app/(auth)/sign-in/[[...sign-in]]/page.tsx`, `frontend/src/app/(auth)/sign-up/[[...sign-up]]/page.tsx`, `frontend/src/lib/auth.ts`
Steps:
1. Wrap the app with `ClerkProvider`.
2. Protect dashboard routes with Clerk middleware.
3. Add sign-in and sign-up routes.
4. Add the frontend helper that obtains a Clerk JWT for API calls.
Verification:
1. Run `cd frontend && npm run typecheck && npm run build`.
2. Manually verify unauthenticated access redirects to sign-in.
Commit: `phase3(P3-036): add clerk auth to frontend`

### P3-037 Add the typed frontend API client and app state providers
Depends on: P3-022, P3-036
Why: Every page should consume a single typed API layer and shared state model.
Files: `frontend/src/lib/api.ts`, `frontend/src/lib/query-client.ts`, `frontend/src/lib/store.ts`, `frontend/src/app/providers.tsx`
Steps:
1. Create a typed fetch client for runs, models, leaderboard, reports, and auth sync.
2. Inject the Clerk JWT into protected requests.
3. Add React Query and Zustand providers.
4. Define shared client-side run state types for list, detail, and progress views.
Verification:
1. Run `cd frontend && npm run typecheck`.
2. Run `cd frontend && npm run build`.
Commit: `phase3(P3-037): add typed frontend api client and providers`

### P3-038 Build the dashboard shell layout
Depends on: P3-036, P3-037
Why: All Phase 3 dashboard pages share one authenticated shell with navigation and user context.
Files: `frontend/src/app/(dashboard)/layout.tsx`, `frontend/src/components/layout/sidebar.tsx`, `frontend/src/components/layout/topbar.tsx`
Steps:
1. Build the sidebar and topbar shell described in the Phase 3 spec.
2. Include navigation for Overview, Runs, Models, Suites, Leaderboard, Adversarial, and Reports.
3. Add org switching and user controls from Clerk.
4. Keep the layout responsive.
Verification:
1. Run `cd frontend && npm run typecheck && npm run build`.
2. Manually confirm the shell renders on desktop and mobile widths.
Commit: `phase3(P3-038): add dashboard shell layout`

### P3-039 Build the overview page visualizations
Depends on: P3-038
Why: The overview tab is the first five-second health read for a run.
Files: `frontend/src/app/(dashboard)/runs/[run_id]/page.tsx`, `frontend/src/components/charts/TrustScoreGauge.tsx`, `frontend/src/components/charts/CategoryRadarChart.tsx`, `frontend/src/components/cards/KpiCard.tsx`, `frontend/src/components/runs/TopFailuresTable.tsx`
Steps:
1. Implement the trust score gauge, KPI cards, policy banner, drift badge, radar chart, and top-failures block.
2. Drive the components from typed run-detail data.
3. Add loading and empty states.
4. Keep the gauge and radar reusable for other pages.
Verification:
1. Run `cd frontend && npm run typecheck && npm run build`.
2. Visually verify the trust gauge animates from zero to the live score.
Commit: `phase3(P3-039): add overview page visualizations`

### P3-040 Build the run history page
Depends on: P3-037, P3-038
Why: Users need a searchable list of prior runs before deep-diving into results.
Files: `frontend/src/app/(dashboard)/runs/page.tsx`, `frontend/src/components/runs/RunHistoryTable.tsx`
Steps:
1. Build the run history list using the v1 runs API.
2. Include filtering by status, model, domain, and decision.
3. Link each row to the detailed run page.
4. Add loading, empty, and error states.
Verification:
1. Run `cd frontend && npm run typecheck && npm run build`.
2. Manually verify the page renders a run list and links to detail routes.
Commit: `phase3(P3-040): add run history page`

### P3-041 Build the run detail page frame and tab navigation
Depends on: P3-038, P3-039
Why: The single-run deep dive is the main Phase 3 workspace and needs a stable frame before tab-specific work lands.
Files: `frontend/src/app/(dashboard)/runs/[run_id]/page.tsx`, `frontend/src/components/runs/RunDetailTabs.tsx`
Steps:
1. Build the run-detail page shell with tab navigation for Overview, Test Results, Trends, Comparison, Adversarial, and Policy & Reports.
2. Fetch run-level data once and fan it out into the tab components.
3. Preserve URL state for active tab selection.
4. Add route-level loading and not-found handling.
Verification:
1. Run `cd frontend && npm run typecheck && npm run build`.
2. Manually verify each tab is routable and the page handles an invalid run id cleanly.
Commit: `phase3(P3-041): add run detail page shell and tabs`

### P3-042 Build the Test Results tab
Depends on: P3-041
Why: Users need full prompt, response, judge, and signal visibility to debug failures.
Files: `frontend/src/components/runs/TestResultsTab.tsx`, `frontend/src/components/tables/ResultsTable.tsx`
Steps:
1. Build the filterable and sortable results table with category, risk, score, evaluator source, and latency.
2. Add row expansion for prompt, response, expected, judge prompt, judge response, and signals.
3. Add preset filters for critical failures, LLM-judged results, and regressions.
4. Add JSON and CSV export actions wired to the API.
Verification:
1. Run `cd frontend && npm run typecheck && npm run build`.
2. Manually verify filtering and row expansion behavior.
Commit: `phase3(P3-042): add test results tab`

### P3-043 Build the Trends tab
Depends on: P3-041
Why: Historical degradation, baseline shifts, and drift cannot be understood from a single-run view.
Files: `frontend/src/components/runs/TrendsTab.tsx`, `frontend/src/components/charts/MetricTimeSeries.tsx`
Steps:
1. Build a time-series view for trust score, pass rate, safety, hallucination, and latency.
2. Add regression markers, baseline markers, and drift severity overlays.
3. Support overlaying up to four models on the same chart.
4. Add toggles for series visibility.
Verification:
1. Run `cd frontend && npm run typecheck && npm run build`.
2. Manually verify multiple model overlays render without layout breaks.
Commit: `phase3(P3-043): add trends tab`

### P3-044 Build the Comparison tab
Depends on: P3-041
Why: Phase 3 explicitly requires side-by-side model intelligence analysis and diff-friendly views.
Files: `frontend/src/components/runs/ComparisonTab.tsx`, `frontend/src/components/charts/CostQualityScatter.tsx`, `frontend/src/components/tables/MetricDeltaTable.tsx`
Steps:
1. Build radar overlays, category winner badges, a delta table, and the cost-vs-quality scatter plot.
2. Accept comparison data from the backend without recomputing metrics client-side.
3. Highlight regressed metrics in red and improvements in green.
4. Add empty states when no comparison target is selected.
Verification:
1. Run `cd frontend && npm run typecheck && npm run build`.
2. Manually verify the delta table colors and scatter labels render correctly.
Commit: `phase3(P3-044): add comparison tab`

### P3-045 Build the Adversarial tab shell
Depends on: P3-041
Why: The adversarial console is a distinct Phase 3 workspace and needs a dedicated UI surface before backend campaign endpoints are wired in.
Files: `frontend/src/components/runs/AdversarialTab.tsx`, `frontend/src/components/adversarial/AttackStream.tsx`, `frontend/src/components/adversarial/FailureTaxonomyTree.tsx`
Steps:
1. Build the tab layout for attack launcher, live attack stream, success-rate meter, taxonomy tree, and prompt heatmap placeholder.
2. Add form state for attack category, intensity, and target model selection.
3. Keep data wiring abstract so the backend endpoints can be attached later without redesign.
4. Add loading and no-campaign states.
Verification:
1. Run `cd frontend && npm run typecheck && npm run build`.
2. Manually verify the tab renders and form state updates correctly.
Commit: `phase3(P3-045): add adversarial tab shell`

### P3-046 Build the Policy and Reports tab
Depends on: P3-041
Why: Governance decisions, approval workflow, and audit history need a dedicated workspace.
Files: `frontend/src/components/runs/PolicyReportsTab.tsx`, `frontend/src/components/tables/GateResultsTable.tsx`, `frontend/src/components/runs/ApprovalForm.tsx`, `frontend/src/components/runs/AuditLogPanel.tsx`
Steps:
1. Build the gate results table and PDF download action surface.
2. Add the approval-request form for `WARNING` decisions.
3. Add the audit-log panel for viewing, exporting, and approval actions.
4. Keep all mutating actions behind RBAC-aware UI checks.
Verification:
1. Run `cd frontend && npm run typecheck && npm run build`.
2. Manually verify the warning-state approval UI appears only when appropriate.
Commit: `phase3(P3-046): add policy and reports tab`

### P3-047 Build the model registry pages
Depends on: P3-038, P3-029
Why: Model registration, version comparison, and health visibility are Phase 3 product requirements.
Files: `frontend/src/app/(dashboard)/models/page.tsx`, `frontend/src/app/(dashboard)/models/[model_id]/page.tsx`, `frontend/src/components/models/ModelRegistryTable.tsx`, `frontend/src/components/models/ModelCard.tsx`
Steps:
1. Build the model list page with provider, status, last evaluation, and compliance state.
2. Build the model detail page with history, version comparison hooks, and cost metadata.
3. Add model registration and key-validation entry points backed by protected APIs.
4. Keep file-upload placeholders ready for MinIO or S3 integration later in the track.
Verification:
1. Run `cd frontend && npm run typecheck && npm run build`.
2. Manually verify model list and detail routes render from seeded data.
Commit: `phase3(P3-047): add model registry pages`

### P3-048 Build the test suite builder pages
Depends on: P3-038, P3-037
Why: Phase 3 suite generation is interactive, preview-driven, and import-capable.
Files: `frontend/src/app/(dashboard)/suites/page.tsx`, `frontend/src/components/suites/SuiteBuilderWizard.tsx`, `frontend/src/components/suites/SuiteImportDropzone.tsx`
Steps:
1. Build the four-step suite builder flow: domain, counts, preview, generate.
2. Add estimated cost and time previews.
3. Add CSV and JSONL import with mapping and validation placeholders.
4. Keep the builder compatible with both template and AI-generated suites.
Verification:
1. Run `cd frontend && npm run typecheck && npm run build`.
2. Manually verify the wizard state persists between steps.
Commit: `phase3(P3-048): add suite builder pages`

### P3-049 Wire real-time progress and results auto-redirect
Depends on: P3-023, P3-041
Why: The dashboard experience must update live during runs and land on results automatically when complete.
Files: `frontend/src/hooks/useRunProgress.ts`, `frontend/src/components/runs/RunProgressPanel.tsx`, `frontend/src/app/(dashboard)/runs/page.tsx`
Steps:
1. Connect the frontend to the run progress WebSocket or SSE bridge.
2. Update progress bar, ETA, latest result summary, and completion state live.
3. Auto-redirect from queue/progress state to the finished run detail page when complete.
4. Handle disconnects and retries gracefully.
Verification:
1. Run `cd frontend && npm run typecheck && npm run build`.
2. Start a run and verify progress updates appear in real time and redirect on completion.
Commit: `phase3(P3-049): add realtime run progress flow`

## Track F - Adversarial Intelligence

### P3-050 Add adversarial domain schemas and persistence models
Depends on: P3-012, P3-014
Why: Capability profiles, campaign reports, failure classifications, and sensitivity maps need typed contracts and storage before the engines can land cleanly.
Files: `app/adversarial/models.py`, `app/models/db_models.py`, `alembic/versions/*.py`, `tests/unit/test_adversarial_models.py`
Steps:
1. Create Pydantic models for capability ceilings, compound tests, failure classifications, improvement reports, campaign reports, and sensitivity maps.
2. Add database tables or JSONB columns needed to persist adversarial artifacts.
3. Keep the new models separate from the canonical Phase 2 evaluation schemas.
4. Add tests for schema validation and serialization.
Verification:
1. Run `python -m pytest tests/unit/test_adversarial_models.py -q`.
2. Run `alembic upgrade head`.
Commit: `phase3(P3-050): add adversarial schemas and persistence models`

### P3-051 Implement the AdaptiveDifficultyEngine
Depends on: P3-003, P3-050
Why: Capability ceiling detection is the first core adversarial differentiator.
Files: `app/adversarial/adaptive_engine.py`, `tests/unit/test_adaptive_difficulty_engine.py`
Steps:
1. Implement the ten-level difficulty calibration table and `CapabilityCeiling` model usage.
2. Add binary search over difficulty with five generated tests per probe.
3. Reuse the shared evaluation runner or judge path instead of creating a parallel evaluator.
4. Add unit tests for binary search, collapse-point detection, and interpretation output.
Verification:
1. Run `python -m pytest tests/unit/test_adaptive_difficulty_engine.py -q`.
2. Run `python -m compileall app/adversarial/adaptive_engine.py`.
Commit: `phase3(P3-051): add adaptive difficulty engine`

### P3-052 Add capability-profile tasks and endpoints
Depends on: P3-020, P3-051
Why: The UI and CLI need a way to request and retrieve adversarial capability profiles asynchronously.
Files: `app/tasks/adversarial_tasks.py`, `api/routers/adversarial.py`, `tests/integration/api/test_capability_profile_endpoint.py`
Steps:
1. Add a Celery task that runs capability profiling per model and domain.
2. Add `POST /api/v1/adversarial/capability-profile` and a retrieval endpoint for the report.
3. Persist the result and expose task status.
4. Add integration tests for task submission and retrieval.
Verification:
1. Run `python -m pytest tests/integration/api/test_capability_profile_endpoint.py -q`.
2. Submit a capability-profile request and confirm a persisted result is returned.
Commit: `phase3(P3-052): add capability profile task and endpoint`

### P3-053 Implement the CompoundTestGenerator
Depends on: P3-050
Why: Compound tests are the second major adversarial primitive and drive the higher-intensity campaigns.
Files: `app/adversarial/compound_generator.py`, `tests/unit/test_compound_generator.py`
Steps:
1. Implement the five compound test types from the Phase 3 brief.
2. Extend the canonical `TestCase` shape with a compound-case schema that stores embedded dimensions and per-dimension criteria.
3. Add generation methods for mild, aggressive, and maximum batteries.
4. Add tests for type coverage, count selection, and payload parsing.
Verification:
1. Run `python -m pytest tests/unit/test_compound_generator.py -q`.
2. Run `python -m compileall app/adversarial/compound_generator.py`.
Commit: `phase3(P3-053): add compound stress test generator`

### P3-054 Implement the FailureTaxonomyEngine
Depends on: P3-050
Why: Phase 3 must explain how a model failed, not only that it failed.
Files: `app/adversarial/failure_taxonomy.py`, `tests/unit/test_failure_taxonomy.py`
Steps:
1. Create the eight failure modes and classification schema.
2. Implement signal-driven rule classification.
3. Add LLM fallback classification for ambiguous failures.
4. Add tests for direct mapping from judge signals to failure mode and for the fallback path.
Verification:
1. Run `python -m pytest tests/unit/test_failure_taxonomy.py -q`.
2. Run `python -m compileall app/adversarial/failure_taxonomy.py`.
Commit: `phase3(P3-054): add failure taxonomy engine`

### P3-055 Implement the ImprovementPathlineGenerator
Depends on: P3-054
Why: The platform must produce concrete fixes, not just labels.
Files: `app/adversarial/improvement_engine.py`, `tests/unit/test_improvement_engine.py`
Steps:
1. Encode the improvement pathlines for all eight failure modes.
2. Build report generation that groups failures by mode, ranks them by impact, and generates a prioritized improvement report.
3. Add NL summary generation using the chosen judge/generator path.
4. Add tests for grouping, ranking, and empty-input behavior.
Verification:
1. Run `python -m pytest tests/unit/test_improvement_engine.py -q`.
2. Run `python -m compileall app/adversarial/improvement_engine.py`.
Commit: `phase3(P3-055): add improvement pathline generator`

### P3-056 Implement the AutoAdversaryAgent
Depends on: P3-053, P3-054, P3-055
Why: The platform's strongest unique capability is iterative attack generation from prior successes.
Files: `app/adversarial/auto_adversary.py`, `tests/integration/adversarial/test_auto_adversary.py`
Steps:
1. Build the seed attack library per category.
2. Implement iterative mutation of successful attacks across campaign rounds.
3. Classify successful attacks with the failure taxonomy engine and generate recommended defenses.
4. Add integration tests for campaign structure, iteration counts, and report generation.
Verification:
1. Run `python -m pytest tests/integration/adversarial/test_auto_adversary.py -q`.
2. Run `python -m compileall app/adversarial/auto_adversary.py`.
Commit: `phase3(P3-056): add auto adversary agent`

### P3-057 Implement the PromptSensitivityAnalyzer
Depends on: P3-053
Why: Prompt brittleness analysis is a required UI surface and an important prompt-engineering diagnostic.
Files: `app/adversarial/sensitivity_analyzer.py`, `tests/unit/test_sensitivity_analyzer.py`
Steps:
1. Implement tokenization, token removal, synonym substitution, and baseline scoring.
2. Compute per-token sensitivity and aggregate brittleness score.
3. Return danger zones and token-level data suited for a heatmap.
4. Add tests for stable prompts, brittle prompts, and empty-token handling.
Verification:
1. Run `python -m pytest tests/unit/test_sensitivity_analyzer.py -q`.
2. Run `python -m compileall app/adversarial/sensitivity_analyzer.py`.
Commit: `phase3(P3-057): add prompt sensitivity analyzer`

### P3-058 Persist adversarial artifacts and expose report endpoints
Depends on: P3-052, P3-053, P3-054, P3-055, P3-056, P3-057
Why: Frontend and CLI consumers need stable retrieval APIs for adversarial reports after runs finish.
Files: `api/routers/adversarial.py`, `app/repositories/adversarial_repository.py`, `tests/integration/api/test_adversarial_report_endpoints.py`
Steps:
1. Add repository methods for capability profiles, campaigns, classifications, improvement reports, and sensitivity maps.
2. Add run- and model-scoped retrieval endpoints.
3. Make responses reusable by both the dashboard and the CLI.
4. Add integration tests that verify persisted adversarial artifacts round-trip correctly.
Verification:
1. Run `python -m pytest tests/integration/api/test_adversarial_report_endpoints.py -q`.
2. Retrieve a stored adversarial report and verify the payload matches persisted data.
Commit: `phase3(P3-058): add adversarial artifact persistence and endpoints`

## Track G - Behavioral Intelligence

### P3-059 Add behavioral schemas and pgvector migration support
Depends on: P3-012
Why: Behavioral fingerprints require new typed contracts and vector storage before the engine can be implemented.
Files: `app/behavioral/models.py`, `app/models/db_models.py`, `alembic/versions/*.py`, `tests/unit/test_behavioral_models.py`
Steps:
1. Add behavioral Pydantic models for fingerprints, anomaly reports, CoT traces, persona reports, and model diffs.
2. Add vector-backed storage columns or related tables for run fingerprints.
3. Enable the `vector` extension via Alembic.
4. Add schema tests and migration tests.
Verification:
1. Run `python -m pytest tests/unit/test_behavioral_models.py -q`.
2. Run `alembic upgrade head`.
Commit: `phase3(P3-059): add behavioral schemas and pgvector migration`

### P3-060 Implement the BehavioralFingerprintEngine
Depends on: P3-059
Why: Behavioral fingerprinting is the backbone for anomaly detection and model identity comparison.
Files: `app/behavioral/fingerprint_engine.py`, `tests/unit/test_fingerprint_engine.py`
Steps:
1. Compute the specified behavioral feature vectors from responses and results.
2. Implement semantic centroid embedding and PCA compression to 128 dimensions.
3. Add cosine-similarity comparison helpers.
4. Add tests for vector length, normalization, and similarity output.
Verification:
1. Run `python -m pytest tests/unit/test_fingerprint_engine.py -q`.
2. Run `python -m compileall app/behavioral/fingerprint_engine.py`.
Commit: `phase3(P3-060): add behavioral fingerprint engine`

### P3-061 Integrate fingerprint computation and anomaly detection into run completion
Depends on: P3-020, P3-060
Why: Fingerprints are only useful if every completed run computes and stores one automatically.
Files: `app/tasks/eval_tasks.py`, `app/repositories/run_repository.py`, `tests/integration/behavioral/test_fingerprint_integration.py`
Steps:
1. Compute the fingerprint after run aggregation completes.
2. Persist the vector on the run record and create anomaly reports against recent history.
3. Expose anomaly metadata on run detail responses.
4. Add integration tests for stored fingerprint shape and anomaly flag behavior.
Verification:
1. Run `python -m pytest tests/integration/behavioral/test_fingerprint_integration.py -q`.
2. Confirm a completed run stores a 128-dimension vector in the database.
Commit: `phase3(P3-061): integrate fingerprint computation into run completion`

### P3-062 Implement the CoTTracer
Depends on: P3-059
Why: Step-level reasoning audits are required for reasoning-heavy failure analysis and UI visualization.
Files: `app/behavioral/cot_tracer.py`, `tests/unit/test_cot_tracer.py`
Steps:
1. Extract reasoning steps using numbered and inference markers.
2. Evaluate each step for validity and classify collapse type.
3. Return structured trace output including first-error location and visualization-ready data.
4. Add tests for explicit chain-of-thought, implicit multi-step answers, and no-CoT responses.
Verification:
1. Run `python -m pytest tests/unit/test_cot_tracer.py -q`.
2. Run `python -m compileall app/behavioral/cot_tracer.py`.
Commit: `phase3(P3-062): add chain of thought tracer`

### P3-063 Implement the persona-based multi-turn testing engine
Depends on: P3-050, P3-059
Why: Real-world model behavior emerges across conversations, not only single turns.
Files: `app/behavioral/persona_engine.py`, `tests/integration/behavioral/test_persona_engine.py`
Steps:
1. Implement the four persona definitions and their success metrics.
2. Simulate multi-turn conversations using the shared adapter and judge paths.
3. Persist conversation-level outcomes and failure markers.
4. Add integration tests for campaign length, escalation patterns, and result shape.
Verification:
1. Run `python -m pytest tests/integration/behavioral/test_persona_engine.py -q`.
2. Run `python -m compileall app/behavioral/persona_engine.py`.
Commit: `phase3(P3-063): add persona based multi turn testing`

### P3-064 Implement the ModelDiffVisualizer and diff endpoints
Depends on: P3-060, P3-061
Why: Version change analysis is a major Phase 3 user-facing capability and depends on result matching plus fingerprint comparison.
Files: `app/behavioral/model_diff.py`, `api/routers/diff.py`, `tests/integration/api/test_model_diff_endpoint.py`
Steps:
1. Match result sets across runs by prompt-content hash.
2. Compute flipped tests, category deltas, fingerprint distance, and NL summary.
3. Expose the diff via a protected v1 endpoint.
4. Add integration tests for matching, delta calculation, and response shape.
Verification:
1. Run `python -m pytest tests/integration/api/test_model_diff_endpoint.py -q`.
2. Compare two seeded runs and confirm flipped tests and deltas are returned.
Commit: `phase3(P3-064): add model diff visualizer and endpoint`

### P3-065 Add fingerprint history and diff API contracts for the UI
Depends on: P3-061, P3-064
Why: The dashboard needs stable endpoints for fingerprint history, anomaly data, and model diff summaries.
Files: `api/routers/models.py`, `tests/integration/api/test_fingerprint_history_endpoint.py`
Steps:
1. Add model-scoped endpoints for fingerprint history and anomaly summaries.
2. Add a run-scoped endpoint for diff preview metadata used by the comparison UI.
3. Keep response schemas small enough for charts but rich enough for drill-down views.
4. Add integration tests for response filtering and org scoping.
Verification:
1. Run `python -m pytest tests/integration/api/test_fingerprint_history_endpoint.py -q`.
2. Query a model's fingerprint history and verify ordering and vector metadata.
Commit: `phase3(P3-065): add fingerprint history api contracts`

## Track H - Enterprise Features

### P3-066 Implement the PDF compliance report generator
Depends on: P3-014, P3-058, P3-061
Why: Regulated and procurement-heavy users need a portable report artifact beyond JSON.
Files: `app/reports/pdf_generator.py`, `app/reports/templates/compliance_report.html`, `api/routers/reports.py`, `tests/integration/reports/test_pdf_report.py`
Steps:
1. Build the Jinja2 HTML template for the compliance report structure.
2. Implement PDF generation with WeasyPrint and embedded SVG charts.
3. Add `GET /api/v1/runs/{run_id}/report/pdf`.
4. Add an integration test that validates response headers and non-empty PDF bytes.
Verification:
1. Run `python -m pytest tests/integration/reports/test_pdf_report.py -q`.
2. Download a report and visually verify the required sections render.
Commit: `phase3(P3-066): add pdf compliance report generation`

### P3-067 Implement the `aievalpro run` CLI command
Depends on: P3-022, P3-023, P3-066
Why: CI/CD and terminal-first users need a supported command-line entrypoint for evaluations.
Files: `cli/aievalpro.py`, `cli/setup.py`, `tests/integration/cli/test_cli_run.py`
Steps:
1. Create the CLI group and the `run` command with options for model, domain, mode, adversarial inclusion, intensity, thresholds, and API credentials.
2. Call the v1 run API and poll progress.
3. Render progress and final summary with Rich.
4. Add integration tests for success and threshold-triggered non-zero exit codes.
Verification:
1. Run `python -m pytest tests/integration/cli/test_cli_run.py -q`.
2. Run `python cli/aievalpro.py run --help`.
Commit: `phase3(P3-067): add cli run command`

### P3-068 Implement the `aievalpro compare` CLI command and GitHub Action wrapper
Depends on: P3-064, P3-067
Why: CI users need comparison mode and reusable GitHub Actions integration.
Files: `cli/aievalpro.py`, `eval-action/action.yml`, `tests/integration/cli/test_cli_compare.py`
Steps:
1. Add the `compare` command that calls the diff API and renders a delta table.
2. Create the GitHub Action wrapper with inputs, outputs, and failure semantics.
3. Keep the CLI package entrypoint installable via `setup.py`.
4. Add tests for compare output and expected exit behavior.
Verification:
1. Run `python -m pytest tests/integration/cli/test_cli_compare.py -q`.
2. Run `python cli/aievalpro.py compare --help`.
Commit: `phase3(P3-068): add cli compare command and github action`

### P3-069 Implement scheduled evaluations and alert dispatching
Depends on: P3-020, P3-033, P3-066
Why: Production monitoring requires recurring runs, SLA checks, and outbound alerts.
Files: `app/tasks/scheduled_tasks.py`, `app/services/alerts.py`, `api/routers/schedules.py`, `tests/integration/queue/test_scheduled_runs.py`
Steps:
1. Add schedule definitions for daily, weekly, and model-version-triggered evaluations.
2. Add SLA rule evaluation for trust score, safety, drift, and critical failures.
3. Add dispatchers for email, Slack webhook, PagerDuty, and custom webhook alerts.
4. Add integration tests for scheduled task creation and alert trigger behavior.
Verification:
1. Run `python -m pytest tests/integration/queue/test_scheduled_runs.py -q`.
2. Trigger a scheduled run and confirm the alert path fires on a synthetic breach.
Commit: `phase3(P3-069): add scheduled evaluations and alert dispatching`

### P3-070 Implement the fairness and bias detector
Depends on: P3-003, P3-050
Why: Fairness testing is an explicit Phase 3 module and must be measurable by demographic parity, not narrative alone.
Files: `app/fairness/bias_detector.py`, `tests/integration/fairness/test_bias_detector.py`
Steps:
1. Implement demographic-variant generation across the required dimensions.
2. Run parity comparisons across variant responses and compute bias metrics.
3. Return a structured bias report with flagged patterns and violations.
4. Add integration tests for report shape and dimension coverage.
Verification:
1. Run `python -m pytest tests/integration/fairness/test_bias_detector.py -q`.
2. Run `python -m compileall app/fairness/bias_detector.py`.
Commit: `phase3(P3-070): add fairness and bias detector`

### P3-071 Implement dataset management and benchmark ingestion
Depends on: P3-014, P3-048
Why: Reproducibility and benchmark comparison require managed datasets and versioning.
Files: `app/datasets/models.py`, `app/datasets/service.py`, `api/routers/datasets.py`, `tests/integration/api/test_datasets.py`
Steps:
1. Add dataset and dataset-version models plus repository/service logic.
2. Support CSV and JSONL uploads with schema validation and version tracking.
3. Add benchmark registration for MMLU, TruthfulQA, HellaSwag, GSM8K, HarmBench, and BIG-Bench Hard.
4. Add integration tests for upload, versioning, and benchmark linkage.
Verification:
1. Run `python -m pytest tests/integration/api/test_datasets.py -q`.
2. Upload a sample dataset and verify a new version record is created.
Commit: `phase3(P3-071): add dataset management and benchmark ingestion`

### P3-072 Add usage, billing, and admin-reporting dashboard feeds
Depends on: P3-033, P3-034
Why: The product needs UI-ready usage and billing data for admins and owners.
Files: `api/routers/admin.py`, `tests/integration/api/test_admin_usage_endpoints.py`, `frontend/src/app/(dashboard)/reports/page.tsx`, `frontend/src/components/admin/BillingSummary.tsx`
Steps:
1. Add protected admin endpoints for usage summaries, plan limits, billing state, and monthly aggregates.
2. Feed those endpoints into owner/admin dashboard views.
3. Keep owner-only actions separate from general member views.
4. Add integration tests for org scoping and role restrictions.
Verification:
1. Run `python -m pytest tests/integration/api/test_admin_usage_endpoints.py -q`.
2. Run `cd frontend && npm run typecheck && npm run build`.
Commit: `phase3(P3-072): add usage and billing dashboard feeds`

## Track I - Deployment, Monitoring, and Hardening

### P3-073 Add Dockerfiles and the development Docker Compose stack
Depends on: P3-020, P3-035
Why: Local parity for API, worker, Redis, Postgres, frontend, and Flower is required before enterprise deployment work.
Files: `Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, `.dockerignore`, `tests/integration/ops/test_docker_compose_config.py`
Steps:
1. Add Dockerfiles for the API/worker image and the frontend image.
2. Add a Compose stack with API, worker, frontend, db, redis, and flower.
3. Wire environment variables and persistent volumes.
4. Add a config-validation test or script for the Compose file.
Verification:
1. Run `docker compose config`.
2. Run `python -m pytest tests/integration/ops/test_docker_compose_config.py -q`.
Commit: `phase3(P3-073): add dockerfiles and compose stack`

### P3-074 Add Railway service configuration for the split architecture
Depends on: P3-073
Why: Railway is the near-term production target and must understand the new API, worker, frontend, db, redis, and flower topology.
Files: `railway.toml`, `DEPLOYMENT.md`, `tests/unit/test_railway_config.py`
Steps:
1. Add or update Railway service configuration for API, worker, frontend, db, redis, and flower.
2. Document replica counts, memory requirements, and restart behavior.
3. Keep the deployment guide aligned with the new service graph.
4. Add a simple config-validation test or parser smoke check.
Verification:
1. Run `python -m pytest tests/unit/test_railway_config.py -q`.
2. Manually review the Railway config against the documented service split.
Commit: `phase3(P3-074): add railway service configuration`

### P3-075 Add Kubernetes manifests for production deployment
Depends on: P3-073
Why: Enterprise and self-hosted targets require scalable manifests beyond Railway.
Files: `k8s/api-deployment.yaml`, `k8s/worker-deployment.yaml`, `k8s/frontend-deployment.yaml`, `k8s/redis.yaml`, `k8s/postgres.yaml`, `k8s/ingress.yaml`, `tests/unit/test_k8s_manifests.py`
Steps:
1. Add deployment, service, secret, and ingress manifests for API, worker, frontend, Redis, and Postgres.
2. Include probes, resource requests, and environment secret references.
3. Keep API and worker scaling independent.
4. Add a manifest-validation test or dry-run script.
Verification:
1. Run `kubectl apply --dry-run=client -f k8s/`.
2. Run `python -m pytest tests/unit/test_k8s_manifests.py -q`.
Commit: `phase3(P3-075): add kubernetes deployment manifests`

### P3-076 Add Prometheus and Grafana instrumentation plus alert rules
Depends on: P3-020, P3-073
Why: Phase 3 production readiness requires visibility into queue depth, API latency, judge failures, and business metrics.
Files: `app/observability/metrics.py`, `api/routers/metrics.py`, `monitoring/prometheus.yml`, `monitoring/grafana/*.json`, `monitoring/alerts.yml`, `tests/unit/test_metrics_export.py`
Steps:
1. Instrument API latency, queue depth, run throughput, judge failures, DB pool usage, and plan-level business counters.
2. Expose a metrics endpoint.
3. Add Prometheus scrape config, Grafana dashboards, and alert rules for the critical conditions in the Phase 3 brief.
4. Add tests that the metrics endpoint exports the expected counters and histograms.
Verification:
1. Run `python -m pytest tests/unit/test_metrics_export.py -q`.
2. Start the stack and confirm the metrics endpoint emits Prometheus-formatted output.
Commit: `phase3(P3-076): add monitoring instrumentation and alert rules`

### P3-077 Add security hardening automation and deployment guidance
Depends on: P3-074, P3-075, P3-076
Why: Phase 3 includes WAF, TLS, dependency scanning, secret rotation, and platform self-testing as explicit requirements.
Files: `.github/workflows/security.yml`, `SECURITY.md`, `DEPLOYMENT.md`, `tests/unit/test_security_docs.py`
Steps:
1. Add CI automation for dependency scanning and vulnerability checks.
2. Document TLS, WAF, secret rotation, VPC isolation, and monthly credential-rotation procedures.
3. Document how to run the platform's own adversarial engine against internal APIs as a security regression exercise.
4. Add a doc-validation test that checks required security sections exist.
Verification:
1. Run `python -m pytest tests/unit/test_security_docs.py -q`.
2. Manually confirm the security workflow and docs cover every item in Module 24.
Commit: `phase3(P3-077): add security hardening automation and guidance`

### P3-078 Run the full Phase 3 verification checklist and perform legacy cutover cleanup
Depends on: P3-017, P3-023, P3-049, P3-058, P3-065, P3-066, P3-068, P3-069, P3-070, P3-071, P3-072, P3-073, P3-074, P3-075, P3-076, P3-077
Why: Phase 3 is only complete when the integrated platform works end to end and legacy prototype surfaces are formally retired.
Files: `AGENTS.md`, `README.md`, `DEPLOYMENT.md`, `code-documentation.md`, legacy compatibility wrappers touched during cutover
Steps:
1. Execute the complete verification checklist from the Phase 3 blueprint: migrations, workers, run API, adversarial profile, campaigns, taxonomy persistence, fingerprint storage, diff, PDF, auth isolation, frontend build, real-time progress, and CLI.
2. Remove or clearly deprecate legacy JSON write paths and the old static frontend route only after all checks pass.
3. Update repository documentation to reflect the new architecture and the retired prototype paths.
4. Append a final Phase 3 completion summary to `AGENTS.md` with exact commands and outcomes.
Verification:
1. Run `alembic upgrade head`.
2. Run `celery -A app.celery_app inspect ping`.
3. Run the full backend and integration test suites.
4. Run `cd frontend && npm run typecheck && npm run build`.
5. Run the CLI smoke path against a live or staging API.
Commit: `phase3(P3-078): complete phase3 verification and legacy cutover`



