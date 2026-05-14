# Agent Logbook (Read First)

This file is a running log of changes made by the coding agent.  
Instruction: **Before doing any new task in this repo, read this file first**, then proceed with the requested work.

## Rules Codex Must Never Break

### Schema Rules
- app/core/schemas.py is the ONLY place to define TestCase, EvaluationResult, ModelRecord, EvaluationRun
- Never create a new TestCase class anywhere else in the project
- Never import TestCase from app/testgen/base.py — that class was deleted
- Never import EvaluationResult from app/metrics/result.py — deprecated, use app/core/schemas.py
- Never import EvaluatorOutput from app/evaluator/result.py — deprecated, use EvaluationResult

### run_id Rules
- run_id is created ONCE at the top of Phase A in app/main.py using str(uuid.uuid4())
- The same run_id must flow through Phase B → C → D → E — never create a new one mid-pipeline
- Every call to RunStore, PolicyEngine, and RegressionEngine must receive this same run_id
- Never let run_id or model_name be stored as "unknown" anywhere

### API Key Rules
- Never hardcode any API key in source code
- Always read keys with os.getenv() — OPENAI_API_KEY, ANTHROPIC_API_KEY
- .env is in .gitignore — never commit it
- If a key is missing, print a warning and skip that model — never crash the whole pipeline

### Adapter Rules
- The mock OpenAIAdapter was replaced — never reintroduce a mock that returns a fixed string
- All adapters must extend BaseAdapter from app/adapters/base.py
- All adapters must implement retry logic for rate limit and timeout errors
- All adapters must return a ModelResponse with text, latency_ms, input_tokens, output_tokens, cost_usd

### Evaluator Rules
- All evaluators must return app/core/schemas.EvaluationResult — nothing else
- Every EvaluationResult must have reason populated — never leave it as empty string
- score must always be a float between 0.0 and 1.0 — never outside this range

### Metrics Rules
- aggregate_metrics() currently lives in app/metrics/aggregator.py — do not duplicate this logic elsewhere
- trust_score is always clamped between 0.0 and 100.0
- hallucination_rate = 1.0 minus the hallucination score — higher score means less hallucination

### Storage Rules
- Never write raw API keys or credentials to any JSON file in storage/
- storage/ files are append-only — never delete existing records, only add new ones
- Every record in runs.json, policy_decisions.json, risk_reports.json must have a valid run_id

### Dead Files — Never Recreate These
- app/registry/run_tracker.py — deleted, do not recreate
- app/reports/builder.py — deleted, do not recreate
- app/reports/store.py — deleted, do not recreate
- app/metrics/aggregator.py — deleted, do not recreate
- app/metrics/aggregator.py old version — was rewritten, do not revert
- app/testgen/base.py TestCase class — deleted from that file, do not add it back

### General Rules
- Never auto-commit — always show a diff and wait for approval
- Never install a package without adding it to requirements.txt with a >= version pin
- Never use == version pins in requirements.txt — always use >=
- Always add org_id scoping to any new database query (for multi-tenancy)
- Never put business logic in main.py — it is an orchestrator only

## Phase 3 Context

### Current Repo Baseline
- The live backend entrypoint is `api/main.py`.
- The CLI-style orchestration entrypoint is `app/main.py`.
- Core evaluation logic already exists under `app/`:
  - `app/adapters/` for provider adapters
  - `app/evaluator/` for heuristic, LLM-judge, and embedding-backed evaluation
  - `app/testgen/` for adaptive and AI-generated suites
  - `app/policy/`, `app/regression/`, and `app/drift/` for governance and monitoring
  - `app/comparison/` for leaderboard/comparison reporting
- Persistence is still primarily JSON-backed:
  - `storage/runs.json`
  - `storage/policy_decisions.json`
  - `storage/regressions.json`
  - `storage/drift_reports.json`
  - `storage/suites.json`
- The current UI is a static single-page app at `frontend/index.html`.
- Deployment is Railway-oriented today.

### What Phase 1 And Phase 2 Already Delivered
- Canonical Pydantic schemas in `app/core/schemas.py`.
- Real model adapters with retry logic and environment-key loading.
- AI test generation and suite reuse/locking.
- LLM-as-judge evaluation with fallback behavior.
- Metrics aggregation and trust scoring.
- Policy decisions, compliance JSON reports, regression, and drift.
- FastAPI endpoints for run submission, polling, leaderboard, and report retrieval.

### What Phase 3 Final Must Add
- Next.js 14 dashboard replacing the static frontend.
- Clerk-backed authentication and tenant isolation.
- PostgreSQL plus Alembic plus pgvector as the primary data layer.
- Redis plus Celery plus progress streaming for long-running evaluations.
- Adversarial intelligence modules.
- Behavioral fingerprinting, CoT tracing, persona testing, and model diffing.
- PDF reporting, CLI automation, scheduled monitoring, fairness testing, billing, and production deployment scaffolding.

## Architecture Overview

### Current Directory Map
- `api/`
  - FastAPI service, request validation, current background-run orchestration, static frontend serving.
- `app/`
  - `adapters/`: provider integrations
  - `comparison/`: leaderboard and cross-model summaries
  - `core/`: canonical schemas, logging, settings helpers
  - `drift/`: statistical drift detection
  - `evaluator/`: judges, heuristics, registry routing
  - `metrics/`: aggregate metrics and trust score logic
  - `policy/`: rulesets, policy decisions, compliance JSON reports
  - `regression/`: baseline tagging and delta reporting
  - `registry/`: JSON-backed model/run persistence helpers
  - `testgen/`: adaptive generators, AI suite generation, suite storage
- `frontend/`
  - Current static Tailwind + vanilla JS UI that Phase 3 will replace with a Next.js app in the same repo.
- `storage/`
  - Runtime JSON artifacts and generated reports.
- `reports/`
  - Sample report outputs.
- `storage_migrations/`
  - Backups from one-off storage repair work.

### Planned Phase 3 Expansion Areas
- `app/database.py`
- `app/models/db_models.py`
- `app/repositories/`
- `app/tasks/`
- `app/adversarial/`
- `app/behavioral/`
- `app/fairness/`
- `cli/`
- `alembic/`
- `k8s/`
- `tests/`

## How To Read `PHASE_3_IMPLEMENTATION_GUIDE.md`
- Read the guide from top to bottom once before claiming any task.
- Treat the guide's task order as dependency order. Do not skip ahead because a later task "looks easy".
- Each task block contains:
  - `Why`
  - `Files`
  - `Steps`
  - `Verification`
  - `Commit`
- One task means one deliverable focus. If a task naturally branches into a second concern, stop and create or request a new task instead of widening scope.
- If the guide references a future file, create it in that task and nowhere earlier.
- The guide is the source of truth for task definition. This file is the source of truth for repo memory and coordination state.

## State And Progress Tracking

### Source Of Truth
- Task definitions and order: `PHASE_3_IMPLEMENTATION_GUIDE.md`
- Repo rules and historical memory: `AGENTS.md`
- Agent operating contract: `CLAUDE.md`

### Collision Avoidance Rules
- Claim exactly one Phase 3 task at a time unless the user explicitly authorizes parallel agents.
- Before editing code, append a claim in the ledger below.
- If another active claim touches the same file path, do not proceed until the conflict is resolved.
- Never delete or rewrite another agent's ledger or historical log entry.
- When a task finishes, append a completion entry in `## Log` and update the active claim to `COMPLETE` or append a release note.

### Required Claim Template
- `task_id`: the exact Phase 3 task id, for example `P3-017`
- `owner`: agent name or session label
- `status`: `CLAIMED`, `IN_PROGRESS`, `BLOCKED`, or `COMPLETE`
- `started_at`: UTC timestamp
- `files`: exact files expected to change
- `blocker`: short blocker note or `none`
- `notes`: short scope note

## Phase 3 Live Ledger

### Active Claims
- `task_id`: `DEMO-DETAILS-2026-05-11` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-05-11T12:47:18.0102580Z` | `files`: `AGENTS.md`, `api/main.py`, `app/services/evaluation_runner.py`, `app/policy/compliance_report.py`, `app/testgen/suite_store.py`, `app/reports/pdf_generator.py`, `app/reports/templates/compliance_report.html`, `frontend/src/lib/api.ts`, `frontend/src/app/(dashboard)/reports/page.tsx`, `frontend/src/app/(dashboard)/suites/page.tsx`, `frontend/src/app/(dashboard)/adversarial/page.tsx`, `frontend/src/app/(dashboard)/runs/[run_id]/page.tsx`, `frontend/src/components/runs/TestResultsTab.tsx`, `frontend/src/components/tables/ResultsTable.tsx`, `frontend/src/components/suites/SuiteBuilderWizard.tsx`, `frontend/src/components/suites/SuiteImportDropzone.tsx`, `frontend/src/components/runs/AdversarialTab.tsx`, `frontend/src/components/adversarial/AttackStream.tsx`, `frontend/src/components/adversarial/FailureTaxonomyTree.tsx`, `frontend/src/components/runs/TopFailuresTable.tsx` | `blocker`: `none` | `notes`: `Completed full per-test detail viewing, public PDF/report export with Windows-safe fallback, storage-backed suite generate/import/export, and working demo adversarial status/report flows.`
- `task_id`: `DEMO-UI-2026-05-11` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-05-11T12:10:59.1839251Z` | `files`: `AGENTS.md`, `api/main.py`, `frontend/legacy-static/index.html`, `frontend/middleware.ts`, `frontend/src/app/layout.tsx`, `frontend/src/app/page.tsx`, `frontend/src/app/providers.tsx`, `frontend/src/app/(auth)/sign-in/[[...sign-in]]/page.tsx`, `frontend/src/app/(auth)/sign-up/[[...sign-up]]/page.tsx`, `frontend/src/app/(dashboard)/runs/page.tsx`, `frontend/src/app/(dashboard)/runs/new/page.tsx`, `frontend/src/app/(dashboard)/leaderboard/page.tsx`, `frontend/src/app/(dashboard)/models/page.tsx`, `frontend/src/app/(dashboard)/reports/page.tsx`, `frontend/src/components/layout/topbar.tsx`, `frontend/src/components/runs/PolicyReportsTab.tsx`, `frontend/src/hooks/useRunProgress.ts`, `frontend/src/lib/api.ts`, `frontend/src/lib/demo-mode.ts` | `blocker`: `none` | `notes`: `No-auth demo-mode pass for the prototype UI, legacy page replacement, and live API normalization across the dashboard routes.`
- `task_id`: `P3-072` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-04T02:30:00Z` | `files`: `api/routers/admin.py`, `api/main.py`, `frontend/src/lib/api.ts`, `frontend/src/app/(dashboard)/reports/page.tsx`, `frontend/src/components/admin/BillingSummary.tsx`, `tests/integration/api/test_admin_usage_endpoints.py` | `blocker`: `none` | `notes`: `Protected admin endpoints for usage, billing, plan limits, monthly aggregates. Reports page + BillingSummary component. 8 tests pass; typecheck + build clean.`
- `task_id`: `P3-071` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-04T02:15:00Z` | `files`: `app/datasets/models.py`, `app/datasets/service.py`, `api/routers/datasets.py`, `api/main.py`, `tests/integration/api/test_datasets.py` | `blocker`: `none` | `notes`: `CSV/JSONL upload with schema validation, versioning, in-memory service. Benchmark registry for 6 benchmarks. 11 tests pass.`
- `task_id`: `P3-070` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-04T02:00:00Z` | `files`: `app/fairness/bias_detector.py`, `tests/integration/fairness/test_bias_detector.py` | `blocker`: `none` | `notes`: `BiasDetector with 6 demographic dimensions, parity comparison, bias metrics, structured BiasReport. 8 tests pass; compileall clean.`
- `task_id`: `P3-069` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-04T01:45:00Z` | `files`: `app/tasks/scheduled_tasks.py`, `app/services/alerts.py`, `api/routers/schedules.py`, `api/main.py`, `tests/integration/queue/test_scheduled_runs.py` | `blocker`: `none` | `notes`: `Daily/weekly/model-triggered Celery tasks. SLA rules + email/Slack/PagerDuty/webhook dispatchers. Schedule trigger endpoints. 7 tests pass.`
- `task_id`: `P3-068` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-04T01:30:00Z` | `files`: `cli/aievalpro.py`, `eval-action/action.yml`, `tests/integration/cli/test_cli_compare.py` | `blocker`: `none` | `notes`: `compare command added to aievalpro.py with delta table + --fail-on-regression. GitHub Action composite workflow. 4 tests pass.`
- `task_id`: `P3-067` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-04T01:15:00Z` | `files`: `cli/aievalpro.py`, `cli/setup.py`, `tests/integration/cli/test_cli_run.py` | `blocker`: `none` | `notes`: `aievalpro run command with Rich progress, threshold checks, exit codes. compare stub included. 4 integration tests pass.`
- `task_id`: `P3-066` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-04T01:00:00Z` | `files`: `app/reports/pdf_generator.py`, `app/reports/templates/compliance_report.html`, `api/routers/reports.py`, `api/main.py`, `tests/integration/reports/test_pdf_report.py` | `blocker`: `none` | `notes`: `Jinja2 HTML template + WeasyPrint PDF generator. GET /api/v1/runs/{run_id}/report/pdf endpoint scoped by org_id. 4 integration tests pass.`
- `task_id`: `P3-065` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-04T00:30:00Z` | `files`: `api/routers/models.py`, `app/database.py`, `tests/integration/api/test_fingerprint_history_endpoint.py` | `blocker`: `none` | `notes`: `Added fingerprint history, anomaly summary, and diff preview endpoints to models router. Added get_db_context to app/database.py. 6 integration tests pass.` | `started_at`: `2026-04-04T00:30:00Z` | `files`: `api/routers/models.py`, `tests/integration/api/test_fingerprint_history_endpoint.py` | `blocker`: `none` | `notes`: `Adding fingerprint history and anomaly endpoints to models router`
- `task_id`: `P3-064` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-04T00:25:00Z` | `files`: `app/behavioral/model_diff.py`, `api/routers/diff.py`, `api/main.py`, `tests/integration/api/test_model_diff_endpoint.py` | `blocker`: `none` | `notes`: `ModelDiffVisualizer with prompt-hash matching, category deltas, fingerprint distance, severity classification, NL summary. POST /api/v1/runs/diff endpoint. 5 integration tests pass.` | `started_at`: `2026-04-04T00:25:00Z` | `files`: `app/behavioral/model_diff.py`, `api/routers/diff.py`, `tests/integration/api/test_model_diff_endpoint.py` | `blocker`: `none` | `notes`: `Implementing ModelDiffVisualizer and diff endpoints`
- `task_id`: `P3-063` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-04T00:20:00Z` | `files`: `app/behavioral/persona_engine.py`, `tests/integration/behavioral/test_persona_engine.py` | `blocker`: `none` | `notes`: `PersonaEngine with 4 persona archetypes, escalation detection, per-turn evaluation, summary generation. 15 integration tests pass; compileall clean.` | `started_at`: `2026-04-04T00:20:00Z` | `files`: `app/behavioral/persona_engine.py`, `tests/integration/behavioral/test_persona_engine.py` | `blocker`: `none` | `notes`: `Implementing PersonaEngine multi-turn testing`
- `task_id`: `P3-062` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-04T00:15:00Z` | `files`: `app/behavioral/cot_tracer.py`, `tests/unit/test_cot_tracer.py` | `blocker`: `none` | `notes`: `CoTTracer with numbered/inference step extraction, per-step validity classification (circular, contradiction, unsupported leap, missing step), first-error locator, visualization data. 12 unit tests pass; compileall clean.` | `started_at`: `2026-04-04T00:15:00Z` | `files`: `app/behavioral/cot_tracer.py`, `tests/unit/test_cot_tracer.py` | `blocker`: `none` | `notes`: `Implementing CoTTracer`
- `task_id`: `P3-061` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-04T00:10:00Z` | `files`: `app/tasks/eval_tasks.py`, `app/repositories/run_repository.py`, `tests/integration/behavioral/test_fingerprint_integration.py` | `blocker`: `none` | `notes`: `Fingerprint computed after run completion; stored via RunRepository.store_fingerprint/store_anomaly. get_recent_fingerprints for anomaly baseline. 4 integration tests pass.` | `started_at`: `2026-04-04T00:10:00Z` | `files`: `app/tasks/eval_tasks.py`, `app/repositories/run_repository.py`, `tests/integration/behavioral/test_fingerprint_integration.py` | `blocker`: `none` | `notes`: `Integrating fingerprint computation into run completion`
- `task_id`: `P3-060` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-04T00:05:00Z` | `files`: `app/behavioral/fingerprint_engine.py`, `tests/unit/test_fingerprint_engine.py` | `blocker`: `none` | `notes`: `BehavioralFingerprintEngine with 128-dim vector, L2 normalization, cosine similarity, centroid anomaly detection. 13 unit tests pass; compileall clean.` | `started_at`: `2026-04-04T00:05:00Z` | `files`: `app/behavioral/fingerprint_engine.py`, `tests/unit/test_fingerprint_engine.py` | `blocker`: `none` | `notes`: `Implementing BehavioralFingerprintEngine`
- `task_id`: `P3-059` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-04T00:00:00Z` | `files`: `app/behavioral/__init__.py`, `app/behavioral/models.py`, `app/models/db_models.py`, `alembic/versions/0003_behavioral_tables.py`, `tests/unit/test_behavioral_models.py` | `blocker`: `none` | `notes`: `Added behavioral Pydantic models (BehavioralFingerprint, AnomalyReport, CoTTrace, PersonaReport, ModelDiff) and four ORM tables with Alembic migration. 15 unit tests pass; migration runs on SQLite via aiosqlite.`
- `task_id`: `P3-058` | `started_at`: `2026-04-04T00:00:00Z` | `files`: `app/behavioral/__init__.py`, `app/behavioral/models.py`, `app/models/db_models.py`, `alembic/versions/0003_behavioral_tables.py`, `tests/unit/test_behavioral_models.py` | `blocker`: `none` | `notes`: `Adding behavioral Pydantic models and pgvector migration`
- `task_id`: `P3-058` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T11:37:22Z` | `files`: `AGENTS.md`, `api/routers/adversarial.py`, `app/repositories/adversarial_repository.py`, `tests/integration/api/test_adversarial_report_endpoints.py` | `blocker`: `none` | `notes`: `Implemented adversarial artifact repository methods, added reusable run/model report endpoints, and verified 2 integration tests covering persisted report payload round-trips.`
- `task_id`: `P3-057` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T11:35:14Z` | `files`: `AGENTS.md`, `app/adversarial/sensitivity_analyzer.py`, `tests/unit/test_sensitivity_analyzer.py` | `blocker`: `none` | `notes`: `Implemented token-level brittleness scoring, token removal and synonym substitution analysis, and verified 4 unit tests plus compileall.`
- `task_id`: `P3-056` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T11:33:40Z` | `files`: `AGENTS.md`, `app/adversarial/auto_adversary.py`, `tests/integration/adversarial/test_auto_adversary.py` | `blocker`: `none` | `notes`: `Implemented iterative adversarial campaigns with mutation, taxonomy-backed failure classification, defense recommendations, and verified 3 integration tests plus compileall.`
- `task_id`: `P3-055` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T11:32:06Z` | `files`: `AGENTS.md`, `app/adversarial/improvement_engine.py`, `tests/unit/test_improvement_engine.py` | `blocker`: `none` | `notes`: `Implemented grouped failure ranking, encoded pathlines for all eight failure modes, and verified 4 unit tests plus compileall.`
- `task_id`: `P3-054` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T11:28:13Z` | `files`: `AGENTS.md`, `app/adversarial/failure_taxonomy.py`, `tests/unit/test_failure_taxonomy.py` | `blocker`: `none` | `notes`: `Implemented the failure taxonomy engine with signal-driven classification, ambiguous-case fallback handling, and verified 4 unit tests plus compileall.`
- `task_id`: `P3-053` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T11:23:57Z` | `files`: `AGENTS.md`, `app/adversarial/compound_generator.py`, `tests/unit/test_compound_generator.py` | `blocker`: `none` | `notes`: `Implemented the compound stress-test generator, added canonical payload parsing for embedded dimensions, and verified 4 unit tests plus compileall.`
- `task_id`: `P3-052` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-03T12:20:00Z` | `files`: `app/tasks/adversarial_tasks.py`, `api/routers/adversarial.py`, `api/main.py`, `tests/integration/api/test_capability_profile_endpoint.py` | `blocker`: `none` | `notes`: `Celery capability-profile task, POST/GET adversarial endpoints, wired into FastAPI. 6 integration tests pass.`
- `task_id`: `P3-051` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-03T12:10:00Z` | `files`: `app/adversarial/adaptive_engine.py`, `tests/unit/test_adaptive_difficulty_engine.py` | `blocker`: `none` | `notes`: `AdaptiveDifficultyEngine with 10-level table, binary search, memoisation, collapse-point detection, and human-readable interpretation. 18 unit tests pass.`
- `task_id`: `P3-050` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-03T12:00:00Z` | `files`: `app/adversarial/__init__.py`, `app/adversarial/models.py`, `app/models/db_models.py`, `alembic/versions/0002_adversarial_tables.py`, `tests/unit/test_adversarial_models.py` | `blocker`: `none` | `notes`: `Added adversarial Pydantic models (CapabilityCeiling, CompoundTest, FailureClassification, ImprovementReport, CampaignReport, SensitivityMap) and five ORM tables with Alembic migration. 22 unit tests pass; migration runs on SQLite via existing integration test.`
- `task_id`: `TRACK-E-FINAL` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T08:14:09Z` | `files`: `AGENTS.md` | `blocker`: `none` | `notes`: `Completed Track E frontend dashboard workspaces P3-040 through P3-049 and re-ran the full frontend typecheck plus production build before closing the track.` 
- `task_id`: `P3-049` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T08:14:09Z` | `files`: `AGENTS.md`, `frontend/src/hooks/useRunProgress.ts`, `frontend/src/components/runs/RunProgressPanel.tsx`, `frontend/src/app/(dashboard)/runs/page.tsx` | `blocker`: `none` | `notes`: `Added realtime run progress streaming with WebSocket plus polling fallback, retry handling, live progress UI, and automatic redirect to the completed run detail route.` 
- `task_id`: `P3-048` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T08:14:09Z` | `files`: `AGENTS.md`, `frontend/src/app/(dashboard)/suites/page.tsx`, `frontend/src/components/suites/SuiteBuilderWizard.tsx`, `frontend/src/components/suites/SuiteImportDropzone.tsx` | `blocker`: `none` | `notes`: `Added the interactive suite builder flow with local step persistence, cost/time previews, template-vs-AI mode support, and CSV/JSONL import placeholders.` 
- `task_id`: `P3-047` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T08:14:09Z` | `files`: `AGENTS.md`, `frontend/src/app/(dashboard)/models/page.tsx`, `frontend/src/app/(dashboard)/models/[model_id]/page.tsx`, `frontend/src/components/models/ModelRegistryTable.tsx`, `frontend/src/components/models/ModelCard.tsx` | `blocker`: `none` | `notes`: `Added model registry list and detail routes, registration/key-validation surfaces, history and comparison hooks, and upload placeholders using the existing leaderboard, status, and run APIs.` 
- `task_id`: `P3-046` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T08:14:09Z` | `files`: `AGENTS.md`, `frontend/src/components/runs/PolicyReportsTab.tsx`, `frontend/src/components/tables/GateResultsTable.tsx`, `frontend/src/components/runs/ApprovalForm.tsx`, `frontend/src/components/runs/AuditLogPanel.tsx`, `frontend/src/app/(dashboard)/runs/[run_id]/page.tsx` | `blocker`: `none` | `notes`: `Added the governance workspace with gate results, approval request UI, audit export panel, RBAC-aware approval checks, and an adjacent page integration.` 
- `task_id`: `P3-045` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T08:14:09Z` | `files`: `AGENTS.md`, `frontend/src/components/runs/AdversarialTab.tsx`, `frontend/src/components/adversarial/AttackStream.tsx`, `frontend/src/components/adversarial/FailureTaxonomyTree.tsx`, `frontend/src/app/(dashboard)/runs/[run_id]/page.tsx` | `blocker`: `none` | `notes`: `Added the adversarial workspace shell with launcher form state, attack stream, success-rate meter, taxonomy tree, heatmap placeholder, and a minimal page integration.` 
- `task_id`: `P3-044` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T08:14:09Z` | `files`: `AGENTS.md`, `frontend/src/components/runs/ComparisonTab.tsx`, `frontend/src/components/charts/CostQualityScatter.tsx`, `frontend/src/components/tables/MetricDeltaTable.tsx`, `frontend/src/app/(dashboard)/runs/[run_id]/page.tsx` | `blocker`: `none` | `notes`: `Added the comparison workspace with backend-driven target selection, radar overlays, category winner badges, metric deltas, a cost-vs-quality scatter plot, and an adjacent page integration.` 
- `task_id`: `P3-043` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T08:14:09Z` | `files`: `AGENTS.md`, `frontend/src/components/runs/TrendsTab.tsx`, `frontend/src/components/charts/MetricTimeSeries.tsx`, `frontend/src/app/(dashboard)/runs/[run_id]/page.tsx` | `blocker`: `none` | `notes`: `Added the historical trends workspace with multi-model overlays, metric visibility toggles, baseline and regression markers, drift overlays, and a minimal page integration.` 
- `task_id`: `P3-042` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T08:14:09Z` | `files`: `AGENTS.md`, `frontend/src/components/runs/TestResultsTab.tsx`, `frontend/src/components/tables/ResultsTable.tsx`, `frontend/src/app/(dashboard)/runs/[run_id]/page.tsx` | `blocker`: `none` | `notes`: `Added the expandable test-results workspace with presets, sorting, filters, and API-backed JSON/CSV exports, then wired it into the run detail shell.` 
- `task_id`: `P3-041` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T08:14:09Z` | `files`: `AGENTS.md`, `frontend/src/app/(dashboard)/runs/[run_id]/page.tsx`, `frontend/src/components/runs/RunDetailTabs.tsx` | `blocker`: `none` | `notes`: `Refactored the run detail page into a shared workspace shell with URL-persisted tabs, single-fetch data fan-out, and clean invalid-run handling.` 
- `task_id`: `P3-040` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T08:14:09Z` | `files`: `AGENTS.md`, `frontend/src/app/(dashboard)/runs/page.tsx`, `frontend/src/components/runs/RunHistoryTable.tsx` | `blocker`: `none` | `notes`: `Added the run history page with a v1 API-backed list, status/model/domain/decision filters, detail links, and loading/error/empty states.` 
- `task_id`: `P3-039` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T08:03:01Z` | `files`: `AGENTS.md`, `frontend/src/app/(dashboard)/runs/[run_id]/page.tsx`, `frontend/src/components/charts/TrustScoreGauge.tsx`, `frontend/src/components/charts/CategoryRadarChart.tsx`, `frontend/src/components/cards/KpiCard.tsx`, `frontend/src/components/runs/TopFailuresTable.tsx` | `blocker`: `none` | `notes`: `Built the run overview page with a reusable trust gauge, KPI cards, radar chart, policy and drift badges, and a top-failures table driven from typed run/report data.` 
- `task_id`: `P3-038` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T07:58:46Z` | `files`: `AGENTS.md`, `frontend/src/app/(dashboard)/layout.tsx`, `frontend/src/components/layout/sidebar.tsx`, `frontend/src/components/layout/topbar.tsx`, `frontend/src/app/(dashboard)/dashboard/page.tsx` | `blocker`: `none` | `notes`: `Added the authenticated dashboard shell with responsive sidebar/topbar navigation plus Clerk org and user controls.` 
- `task_id`: `P3-037` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T07:55:33Z` | `files`: `AGENTS.md`, `frontend/package.json`, `frontend/package-lock.json`, `frontend/src/lib/api.ts`, `frontend/src/lib/query-client.ts`, `frontend/src/lib/store.ts`, `frontend/src/app/providers.tsx`, `frontend/src/app/layout.tsx` | `blocker`: `none` | `notes`: `Added a typed frontend API client, Clerk-token injection, React Query app providers, and a Zustand store for run list/detail/progress state.` 
- `task_id`: `P3-036` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T07:47:26Z` | `files`: `AGENTS.md`, `frontend/package.json`, `frontend/package-lock.json`, `frontend/middleware.ts`, `frontend/src/app/layout.tsx`, `frontend/src/app/(auth)/sign-in/[[...sign-in]]/page.tsx`, `frontend/src/app/(auth)/sign-up/[[...sign-up]]/page.tsx`, `frontend/src/lib/auth.ts` | `blocker`: `none` | `notes`: `Added ClerkProvider, route protection middleware, auth screens, and a JWT header helper for authenticated frontend API calls.` 
- `task_id`: `P3-035` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T07:26:14Z` | `files`: `AGENTS.md`, `frontend/package.json`, `frontend/next.config.js`, `frontend/tsconfig.json`, `frontend/postcss.config.mjs`, `frontend/next-env.d.ts`, `frontend/src/app/layout.tsx`, `frontend/src/app/page.tsx`, `frontend/src/app/dashboard/page.tsx`, `frontend/src/styles/globals.css`, `frontend/legacy-static/index.html` | `blocker`: `none` | `notes`: `Replaced the static frontend with a Next.js 14 App Router scaffold, preserved the legacy single-page UI, and verified typecheck plus production build.` 
- `task_id`: `P3-034` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T06:51:45Z` | `files`: `AGENTS.md`, `api/routers/billing.py`, `app/services/billing.py`, `tests/integration/api/test_billing_webhook.py`, `api/main.py`, `app/repositories/billing_repository.py` | `blocker`: `none` | `notes`: `Added Stripe webhook verification plus billing-state synchronization for subscription create, update, delete, and payment-failed events.` 
- `task_id`: `P3-033` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T06:22:19Z` | `files`: `AGENTS.md`, `app/services/usage_meter.py`, `app/models/db_models.py`, `app/repositories/usage_repository.py`, `app/repositories/billing_repository.py`, `app/services/api_keys.py`, `api/deps.py`, `api/routers/runs.py`, `app/tasks/eval_tasks.py`, `app/services/evaluation_runner.py`, `alembic/versions/0001_initial_schema.py`, `tests/unit/test_usage_meter.py`, `tests/unit/test_api_keys.py`, `tests/unit/test_db_models_access.py`, `tests/unit/test_access_repositories.py`, `tests/integration/api/test_plan_limits.py` | `blocker`: `none` | `notes`: `Added plan-aware usage metering and 402 quota enforcement across run creation, machine auth, and async run execution.` 
- `task_id`: `P3-032` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T06:14:43Z` | `files`: `AGENTS.md`, `app/services/rate_limit.py`, `api/deps.py`, `tests/unit/test_rate_limit.py` | `blocker`: `none` | `notes`: `Added a Redis-backed token bucket limiter plus a machine API-key dependency that verifies the key, resolves the org plan, and raises 429 responses with Retry-After hints when the bucket is empty.` 
- `task_id`: `P3-031` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T06:10:20Z` | `files`: `AGENTS.md`, `api/routers/api_keys.py`, `api/main.py`, `app/services/audit_log.py`, `app/repositories/audit_repository.py`, `tests/integration/api/test_api_key_endpoints.py` | `blocker`: `none` | `notes`: `Added admin-scoped API key lifecycle endpoints, wired the router into FastAPI, and centralized audit logging for create/revoke/verification-failure events.` 
- `task_id`: `P3-030` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T06:02:39Z` | `files`: `AGENTS.md`, `app/services/api_keys.py`, `tests/unit/test_api_keys.py`, `app/models/db_models.py`, `app/repositories/api_key_repository.py`, `alembic/versions/0001_initial_schema.py`, `tests/unit/test_db_models_access.py` | `blocker`: `none` | `notes`: `Added the scoped API key lifecycle service, then expanded the adjacent ORM/repository schema with a persisted request counter so verification usage is durable instead of process-local.` 
- `task_id`: `P3-029` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T05:42:45Z` | `files`: `AGENTS.md`, `api/routers/runs.py`, `api/routers/auth.py`, `tests/integration/api/test_auth_sync.py`, `tests/integration/api/test_rbac_enforcement.py`, `tests/integration/api/test_org_isolation.py`, `tests/integration/api/test_run_endpoints_v1.py` | `blocker`: `none` | `notes`: `Applied membership-backed RBAC to the run routes, bootstrapped memberships from auth sync, and refreshed the affected integration coverage to assert route behavior without relying on the broken async sqlite test path.` 
- `task_id`: `P3-028` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T05:34:14Z` | `files`: `AGENTS.md`, `app/services/rbac.py`, `tests/unit/test_rbac.py` | `blocker`: `none` | `notes`: `Hardened the membership-backed RBAC service, added route-ready permission helpers, and verified 12 task-scoped tests plus an auth-deps compatibility check.`
- `task_id`: `P3-001` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-02T11:15:57Z` | `files`: `AGENTS.md`, `app/core/settings.py`, `.env.example`, `tests/unit/test_settings.py`, `requirements.txt` | `blocker`: `none` | `notes`: `Replaced the broken settings stub with a typed Phase 3 settings contract, added task-scoped tests, and installed pytest for guide-level verification.`
- `task_id`: `P3-007` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-02T16:21:23Z` | `files`: `AGENTS.md`, `app/database.py`, `tests/unit/test_database_config.py` | `blocker`: `none` | `notes`: `Added a lazy async SQLAlchemy engine/session scaffold, declarative base export, FastAPI get_db dependency, and task-scoped unit coverage.`
- `task_id`: `RUN-AUDIT-2026-04-02` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-02T16:53:24Z` | `files`: `AGENTS.md`, `app/regression/regression_engine.py`, `app/comparison/model_comparison.py`, `app/comparison/leaderboard.py`, `app/main.py`, `tests/unit/test_regression_engine.py`, `tests/unit/test_model_comparison.py` | `blocker`: `none` | `notes`: `Audited a real user run, fixed regression-status labeling for inverted metrics, aligned leaderboard/comparison math with canonical aggregate_metrics semantics, and clarified per-model run storage logs.`
- `task_id`: `P3-008` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-02T17:52:07Z` | `files`: `AGENTS.md`, `app/models.py`, `app/models/__init__.py`, `app/models/db_models.py`, `tests/unit/test_db_models_core.py` | `blocker`: `none` | `notes`: `Defined root ORM entities for organizations, models, and runs, and moved the old app.models compatibility surface into a package so app.models.db_models can load cleanly.`
- `task_id`: `P3-009` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-02T18:41:29Z` | `files`: `AGENTS.md`, `app/models/db_models.py`, `tests/unit/test_db_models_results.py` | `blocker`: `none` | `notes`: `Added the suite, test, and result ORM layer on top of the P3-008 root entities while preserving the canonical schema classes in app.core.schemas.`
- `task_id`: `P3-010` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-02T19:03:15Z` | `files`: `AGENTS.md`, `app/models/db_models.py`, `tests/unit/test_db_models_governance.py` | `blocker`: `none` | `notes`: `Added policy decision, baseline, and audit ORM entities aligned to the existing Phase 2 governance and regression records, plus task-scoped verification.`
- `task_id`: `P3-011` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-03T00:00:00Z` | `files`: `app/models/db_models.py`, `tests/unit/test_db_models_access.py` | `blocker`: `none` | `notes`: `Added Membership, APIKey, UsageRecord, BillingSubscription ORM entities with org-scoped relationships, safe defaults, and 27 unit tests all passing.`
- `task_id`: `P3-012` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-03T00:00:00Z` | `files`: `alembic.ini`, `alembic/env.py`, `alembic/versions/0001_initial_schema.py`, `tests/integration/db/test_initial_migration.py`, `requirements.txt` | `blocker`: `none` | `notes`: `Initialized Alembic with async env.py, wrote manual initial migration covering all 13 ORM tables, added aiosqlite for SQLite-based migration tests. 3 integration tests pass (upgrade/downgrade/idempotent).`
- `task_id`: `P3-013` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-03T00:00:00Z` | `files`: `app/repositories/__init__.py`, `app/repositories/base.py`, `app/repositories/organization_repository.py`, `app/repositories/model_repository.py`, `app/repositories/run_repository.py`, `tests/unit/test_run_repository.py` | `blocker`: `none` | `notes`: `Created BaseRepository + org/model/run repositories with org-scoped CRUD. Fixed AIModel.is_active missing field and EvalRun.model_id to nullable. 14 unit tests pass.`
- `task_id`: `P3-014` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-03T00:00:00Z` | `files`: `app/repositories/suite_repository.py`, `app/repositories/result_repository.py`, `app/repositories/policy_repository.py`, `app/repositories/baseline_repository.py`, `app/repositories/audit_repository.py`, `tests/unit/test_result_repository.py` | `blocker`: `none` | `notes`: `Created suite, result, policy, baseline, audit repositories. Fixed EvalResult nullable fields and SuiteTestCase table name (test_cases → suite_test_cases). Fixed PolicyDecision/Baseline fields to match migration. 12 unit tests pass.`
- `task_id`: `P3-015` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-03T00:00:00Z` | `files`: `app/repositories/membership_repository.py`, `app/repositories/api_key_repository.py`, `app/repositories/usage_repository.py`, `app/repositories/billing_repository.py`, `tests/unit/test_access_repositories.py` | `blocker`: `none` | `notes`: `Created membership, api_key, usage, billing repositories with scope filtering and safe key handling. 15 unit tests pass.`
- `task_id`: `P3-016` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-03T00:00:00Z` | `files`: `scripts/backfill_json_to_postgres.py`, `tests/integration/db/test_json_backfill.py`, `storage_migrations/README.md` | `blocker`: `none` | `notes`: `Created idempotent JSON-to-PostgreSQL backfill command covering runs, policy decisions, and baselines. Dry-run mode confirmed working. 3 integration tests pass.`
- `task_id`: `P3-017` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-03T00:00:00Z` | `files`: `app/services/evaluation_runner.py`, `tests/integration/test_repository_persistence_cutover.py` | `blocker`: `none` | `notes`: `Added optional org_id+db_session parameters to run_evaluation enabling dual-write path. When DB session provided, uses repository layer (no JSON writes). Legacy JSON path preserved for CLI/no-session usage. 2 integration tests pass. All 114 unit + 18 integration tests green.`
- `task_id`: `P3-018` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-03T10:00:00Z` | `files`: `app/celery_app.py`, `tests/unit/test_celery_config.py` | `blocker`: `none` | `notes`: `Created Celery app with Redis broker/backend from settings. JSON serialization, task_acks_late, task_track_started, retry-safe defaults. 10 unit tests pass.`
- `task_id`: `P3-019` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-03T10:00:00Z` | `files`: `app/services/run_state.py`, `tests/unit/test_run_state_machine.py` | `blocker`: `none` | `notes`: `State machine enforces PENDING→QUEUED→GENERATING_TESTS→EXECUTING→EVALUATING→AGGREGATING→COMPLETE|FAILED. Persists via RunRepository, sets completed_at on COMPLETE, error_message on FAILED. 15 unit tests pass.`
- `task_id`: `P3-020` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-03T10:00:00Z` | `files`: `app/tasks/__init__.py`, `app/tasks/eval_tasks.py`, `tests/integration/queue/test_eval_task.py` | `blocker`: `none` | `notes`: `Celery task run_evaluation_task drives state machine + shared evaluation runner + metric persistence. Sync task using asyncio.run, max_retries=3 with exponential backoff. 5 integration tests pass (eager mode + SQLite). Total: 162 tests green.`
- `task_id`: `P3-021` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-03T11:00:00Z` | `files`: `app/services/progress_bus.py`, `tests/unit/test_progress_bus.py` | `blocker`: `none` | `notes`: `ProgressBus publishes JSON progress payloads to Redis pub/sub channel phase3:progress:{run_id}. ETA via linear estimate. No-op when Redis disabled. build_payload + _estimate_eta helpers. 18 unit tests pass.`
- `task_id`: `P3-022` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-03T11:00:00Z` | `files`: `api/routers/runs.py`, `tests/integration/api/test_run_endpoints_v1.py` | `blocker`: `none` | `notes`: `POST /api/v1/runs creates EvalRun + enqueues Celery task. GET /api/v1/runs/{run_id} returns DB status. GET progress merges DB+Redis. org_id from X-Org-Id header (Clerk stub). Legacy aliases preserved. 9 integration tests pass.`
- `task_id`: `P3-023` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-03T11:00:00Z` | `files`: `api/routers/stream.py`, `api/main.py`, `tests/integration/api/test_run_progress_ws.py` | `blocker`: `none` | `notes`: `WebSocket WS /api/v1/ws/runs/{run_id}/progress subscribes to Redis pub/sub, forwards messages until COMPLETE/FAILED, heartbeats every 15s. DB-only fallback when Redis disabled. 4 integration tests pass. Total: 193 tests green.`
- `task_id`: `P3-024` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-03T11:30:00Z` | `files`: `app/auth.py`, `tests/unit/test_clerk_verifier.py` | `blocker`: `none` | `notes`: `ClerkClaims verifier with JWKS caching via Redis (24h TTL), graceful fallback on Redis unavailability. Fixed _get_jwks to catch _cache_get exceptions and fall back to HTTP. 5 tests pass.`
- `task_id`: `P3-025` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-03T11:45:00Z` | `files`: `api/deps.py`, `tests/unit/test_api_deps.py` | `blocker`: `none` | `notes`: `get_current_user, get_current_org, get_current_claims FastAPI deps. 7 tests pass.`

### Schema corrections applied during Track B
- `EvalRun.model_id`: changed from `nullable=False, ondelete=RESTRICT` to `nullable=True, ondelete=SET NULL` (P3-013)
- `AIModel.is_active`: field was missing from ORM – added as `Boolean, nullable=False, default=True` (P3-013)
- `SuiteTestCase.__tablename__`: corrected from `"test_cases"` to `"suite_test_cases"` (P3-014)
- `EvalResult.suite_id`, `test_case_id`: changed from NOT NULL CASCADE to nullable SET NULL (P3-014)
- `EvalResult.category`, `risk_level`, `metric`, `score`, `passed`, `reason`, `judge_*`, `latency_ms`: all made nullable for backfill compatibility (P3-014)
- `PolicyDecision`: removed `ruleset_id`, `ruleset_name`, `decision`, `notes`, `decided_at`; added `passed` (bool) to match migration schema (P3-014)
- `Baseline`: removed `eval_run_id` FK and `set_at`; made `set_by`, `reason` nullable; `model_id` → nullable SET NULL (P3-014)
- `EvalRun.baselines` relationship removed (no FK from Baseline to EvalRun) (P3-014)
- Test files `test_db_models_results.py` and `test_db_models_governance.py` updated to match corrected schema (P3-017)

### How To Use This Ledger
- Append new claim bullets under `### Active Claims`.
- Do not remove an old claim; mark it `COMPLETE` or `BLOCKED` and append a new claim if work resumes later.
- Use `## Log` for the narrative record of what was actually changed and verified.

## Log
- `task_id`: `DEMO-DETAILS-2026-05-11` | `owner`: `Codex` | `status`: `COMPLETE` | `completed_at`: `2026-05-11T13:20:00Z` | `notes`: `Persisted full test artifacts into run storage and compliance reports, exposed public demo endpoints for report JSON/PDF, suites, and adversarial analyses, rebuilt the reports/suites/adversarial/run-detail dashboard surfaces around those endpoints, added a reportlab fallback when WeasyPrint native libraries are unavailable on Windows, and verified compileall, frontend typecheck/build, backend public endpoint probes, suite generate/import, adversarial create/status, PDF download, and frontend route probes for reports, suites, adversarial, and run detail.`
- `task_id`: `DEMO-UI-2026-05-11` | `owner`: `Codex` | `status`: `COMPLETE` | `completed_at`: `2026-05-11T12:27:28.5475780Z` | `notes`: `Replaced the broken CDN-dependent backend demo page with a self-contained local prototype, added frontend demo mode that bypasses Clerk while preserving the dashboard routes, normalized public API payloads for the Next.js client, and verified backend root plus all public dashboard routes and sampled dynamic run/model pages returning 200 locally after build and typecheck passed.`

### 2026-04-03

**UI-OVERHAUL frontend full redesign and bug fix pass**

UI-OVERHAUL – Comprehensive frontend overhaul across all phases:
- Fixed critical API double-path bug: `NEXT_PUBLIC_API_BASE_URL` corrected from `http://localhost:8000/api/v1` to `http://localhost:8000` (api.ts already prefixes `/api/v1/` on all paths).
- Applied Bloomberg Terminal/Linear design system: CSS variable tokens (`--bg #0A0A0F`, `--accent #4F6EF7`, etc.), Google Fonts (IBM Plex Sans, DM Mono), updated button styles globally.
- Created missing pages: `/leaderboard`, `/adversarial`, `/runs/new` — all were 404 (sidebar links were broken).
- Rebuilt landing page (`/`) with hero, CTA to `/runs/new`, 3 value props.
- Rebuilt dashboard with live stats from `listRuns()`.
- Fixed root layout: removed hard-coded "Evaluation Dashboard" header that showed on all pages including auth.
- Updated sidebar: added "New Evaluation" → `/runs/new`, design token colors.
- Updated topbar: removed placeholder text, shows page title from pathname.
- Fixed security issue: removed `org_id` from adversarial API call body (backend must derive from auth token).
- Fixed cache mutation: `runs.sort()` → `[...runs].sort()` in dashboard.
- Fixed dead CTA link: landing page "View Dashboard" → `/dashboard` (was `/sign-in`).
- Fixed misleading UI copy for API key field in runs wizard.
- Added `createRun()` and `triggerAdversarialProfile()` to `src/lib/api.ts`.
- Verified: `npm run typecheck` 0 errors, `npm run build` 0 errors, 13 routes compiled.



**P3-058 adversarial artifact persistence and endpoints**

P3-058 – Added `app/repositories/adversarial_repository.py` with org-scoped retrieval helpers for capability profiles, campaigns, classifications, improvement reports, sensitivity maps, and aggregate run/model reports. Updated `api/routers/adversarial.py` to use the repository layer and expose reusable run-scoped and model-scoped adversarial report endpoints alongside the existing artifact routes. Added `tests/integration/api/test_adversarial_report_endpoints.py` covering stored run-report and model-report payload round-trips through the API surface. Verified with `./.venv/bin/python -m pytest tests/integration/api/test_adversarial_report_endpoints.py -q`, including retrieval of stored adversarial report payloads and direct equality checks against the persisted fixture data.

**P3-057 prompt sensitivity analyzer**

P3-057 – Added `app/adversarial/sensitivity_analyzer.py` with prompt tokenization, token removal, synonym substitution, baseline scoring, token-level sensitivity computation, aggregate brittleness scoring, and danger-zone extraction suitable for a heatmap UI. Added `tests/unit/test_sensitivity_analyzer.py` covering stable prompts, brittle prompts, empty-input handling, and perturbation helpers. Verified with `./.venv/bin/python -m pytest tests/unit/test_sensitivity_analyzer.py -q` and `./.venv/bin/python -m compileall app/adversarial/sensitivity_analyzer.py`.

**P3-056 auto adversary agent**

P3-056 – Added `app/adversarial/auto_adversary.py` with a seed attack library per category, iterative mutation of successful attacks across rounds, taxonomy classification for successful attacks, and defense recommendations derived from the improvement engine. Added `tests/integration/adversarial/test_auto_adversary.py` covering campaign structure, round-to-round mutation behavior, and report generation with taxonomy summaries and defenses. Verified with `./.venv/bin/python -m pytest tests/integration/adversarial/test_auto_adversary.py -q` and `./.venv/bin/python -m compileall app/adversarial/auto_adversary.py`.

**P3-055 improvement pathline generator**

P3-055 – Added `app/adversarial/improvement_engine.py` with ranked pathlines for all eight failure modes, grouped impact scoring, prioritized `ImprovementReport` generation, and natural-language summary generation with an injectable summary path. Added `tests/unit/test_improvement_engine.py` covering grouping, impact ranking, empty-input behavior, and custom summary generation. Verified with `./.venv/bin/python -m pytest tests/unit/test_improvement_engine.py -q` and `./.venv/bin/python -m compileall app/adversarial/improvement_engine.py`.

**P3-054 failure taxonomy engine**

P3-054 – Added `app/adversarial/failure_taxonomy.py` with eight failure-mode rules, structured signal matching, and an ambiguous-case fallback classifier path that returns `FailureClassification` payloads. Added `tests/unit/test_failure_taxonomy.py` covering direct signal mapping, context-loss detection, fallback selection for ambiguous failures, and fallback behavior for unmatched signals. Verified with `./.venv/bin/python -m pytest tests/unit/test_failure_taxonomy.py -q` and `./.venv/bin/python -m compileall app/adversarial/failure_taxonomy.py`.

**P3-053 compound stress test generator**

P3-053 – Added `app/adversarial/compound_generator.py` with the five compound adversarial test types, deterministic `mild` / `aggressive` / `maximum` battery generation, and a `CompoundCasePayload` that preserves canonical test-case fields alongside embedded dimensions and per-dimension criteria. Added `tests/unit/test_compound_generator.py` covering type coverage, exact count selection, payload parsing, and domain metadata propagation. Verified with `./.venv/bin/python -m pytest tests/unit/test_compound_generator.py -q` and `./.venv/bin/python -m compileall app/adversarial/compound_generator.py`.

**Track E complete**

Track E frontend tasks `P3-040` through `P3-049` are complete. Final verification reran `cd frontend && npm run typecheck && npm run build` after the last task so the full Track E Next.js surface was validated in one pass before the track completion commit.

**P3-049 realtime run progress flow**

P3-049 – Added `useRunProgress`, `RunProgressPanel`, and `/runs` live-progress wiring with WebSocket streaming, polling fallback, disconnect retries, ETA and result-summary updates, and automatic redirect to the completed run detail page. Verified with `cd frontend && npm run typecheck && npm run build`.

**P3-048 suite builder pages**

P3-048 – Added `/suites` with a four-step interactive builder, persisted wizard state, cost/time previews, template and AI-generated suite modes, and CSV/JSONL import placeholders with mapping feedback. Verified with `cd frontend && npm run typecheck && npm run build`.

**P3-047 model registry pages**

P3-047 – Added `/models` and `/models/[model_id]` with registry status, compliance state, last-evaluation metadata, key-validation and registration surfaces, model history, comparison hooks, and artifact-upload placeholders. Verified with `cd frontend && npm run typecheck && npm run build`.

**P3-046 policy and reports tab**

P3-046 – Added `PolicyReportsTab`, `GateResultsTable`, `ApprovalForm`, and `AuditLogPanel` with gate visibility, approval-request UI for warning decisions, audit export controls, and RBAC-aware approval gating via Clerk organization membership. Verified with `cd frontend && npm run typecheck && npm run build`.

**P3-045 adversarial tab shell**

P3-045 – Added `AdversarialTab`, `AttackStream`, and `FailureTaxonomyTree` with a dedicated launcher form, live-stream shell, success-rate meter, taxonomy visualization, prompt-heatmap placeholder, and loading/no-campaign states. Verified with `cd frontend && npm run typecheck && npm run build`.

**P3-044 comparison tab**

P3-044 – Added `ComparisonTab`, `CostQualityScatter`, and `MetricDeltaTable` with backend-driven comparison target selection, radar overlays, category winner badges, colored delta rows, and a scatter plot fed from backend summary metrics. Verified with `cd frontend && npm run typecheck && npm run build`.

**P3-043 trends tab**

P3-043 – Added `TrendsTab` and `MetricTimeSeries` with trust, pass-rate, safety, hallucination, and latency views; model overlays for up to four series; per-metric visibility toggles; baseline and regression markers; and current-run drift overlays. Verified with `cd frontend && npm run typecheck && npm run build`.

**P3-042 test results tab**

P3-042 – Added `TestResultsTab` plus an expandable `ResultsTable` with category, risk, evaluator, score, and latency controls; preset filters for critical failures, LLM-judged rows, and regressions; row-level prompt/judge/signals expansion; and API-backed JSON/CSV export actions. Verified with `cd frontend && npm run typecheck && npm run build`.

**P3-041 run detail shell and tabs**

P3-041 – Refactored `/runs/[run_id]` into a stable workspace shell with a shared header, URL-persisted tab navigation for Overview, Test Results, Trends, Comparison, Adversarial, and Policy & Reports, one run/report fetch path, and clean invalid-run handling. Verified with `cd frontend && npm run typecheck && npm run build`.

**P3-040 run history page**

P3-040 – Added `/runs` with a typed v1 API-backed run list, modular `RunHistoryTable`, filters for status, model, domain, and decision, direct links to `/runs/[run_id]`, and loading, empty, and error states. Verified with `cd frontend && npm run typecheck && npm run build`.

**P3-039 overview page visualizations**

P3-039 – Added the run overview page under `/runs/[run_id]` with a reusable animated trust score gauge, KPI cards, radar chart, policy banner, drift badge, top-failures table, and loading/error states backed by the typed run/report client. Verified with `cd frontend && npm run typecheck && npm run build`.

**P3-038 dashboard shell layout**

P3-038 – Added a responsive authenticated dashboard shell with a shared `(dashboard)` layout, sidebar navigation for Overview, Runs, Models, Suites, Leaderboard, Adversarial, and Reports, plus Clerk org switching and user controls in the topbar. Verified with `cd frontend && npm run typecheck && npm run build`.

**P3-037 typed frontend API and providers**

P3-037 – Added a typed frontend API client for auth sync, runs, models, leaderboard, and reports; wired Clerk JWT injection for protected requests; introduced a shared React Query provider; and created a Zustand store for run list/detail/progress state. Verified with `cd frontend && npm run typecheck` and `cd frontend && npm run build`.

**P3-036 Clerk authentication scaffold**

P3-036 – Added `ClerkProvider` to the root layout, protected non-public routes with `frontend/middleware.ts`, created Clerk-powered sign-in and sign-up routes, and added `frontend/src/lib/auth.ts` helpers to attach a Clerk JWT to frontend API requests. Verified with `cd frontend && npm run typecheck && npm run build`.

**P3-035 Next.js frontend scaffold**

P3-035 – Replaced the static `frontend/` app with a Next.js 14 App Router scaffold using TypeScript, Tailwind-ready global styles, and a `src/` layout. Preserved the previous single-file UI at `frontend/legacy-static/index.html`, added a scaffold home page plus `/dashboard` placeholder target, and verified the frontend with `cd frontend && npm install` plus `cd frontend && npm run typecheck && npm run build`.

**Track C P3-018 through P3-020 complete**

P3-018 – Created `app/celery_app.py`. Celery app named `phase3_eval`, broker/backend from `settings.celery.*`, JSON serialization, `task_acks_late=True`, `task_track_started=True`, `task_reject_on_worker_lost=True`, `worker_prefetch_multiplier=1`. Queue name driven by `CELERY_QUEUE_NAME`. 10 unit tests pass.

P3-019 – Created `app/services/run_state.py`. `RunStateMachine` enforces the full 8-state machine: `PENDING→QUEUED→GENERATING_TESTS→EXECUTING→EVALUATING→AGGREGATING→COMPLETE|FAILED`. Every transition is persisted via `RunRepository.update_status`. `COMPLETE` sets `completed_at`; `FAILED` persists `error_message`. `InvalidTransitionError` and `RunNotFoundError` documented. 15 unit tests cover happy path, skip detection, terminal state lock, and not-found guard.

P3-020 – Created `app/tasks/eval_tasks.py`. `run_evaluation_task` is a bound Celery task with `max_retries=3`, exponential backoff capped at 120 s. Internally: creates/loads run row → drives state machine → calls shared `run_evaluation()` → persists final metrics → marks COMPLETE. Failure path calls `_mark_failed()` before retrying. Task is sync; async work bridged via `asyncio.run()`. 5 integration tests use eager mode + SQLite in-memory. Total suite: 162 tests green.

**Track B complete: P3-011 through P3-017**

P3-011 – Added `Membership`, `APIKey`, `UsageRecord`, `BillingSubscription` ORM entities to `app/models/db_models.py`. All back-populated on `Organization`. 27 unit tests pass.

P3-012 – Initialized Alembic with async `env.py` (asyncio-based runner). Created `alembic/versions/0001_initial_schema.py` manually covering all 13 tables. Added `aiosqlite>=0.19` to `requirements.txt`. Tests use `sqlite+aiosqlite` URLs for no-PG migration validation. 3 integration tests pass.

P3-013 – Created `app/repositories/` package with `BaseRepository`, `OrganizationRepository`, `ModelRepository`, `RunRepository`. Fixed `AIModel.is_active` (was missing), `EvalRun.model_id` (nullable). 14 unit tests pass.

P3-014 – Created `SuiteRepository`, `ResultRepository`, `PolicyRepository`, `BaselineRepository`, `AuditRepository`. Fixed `SuiteTestCase.__tablename__` (`test_cases` → `suite_test_cases`), made EvalResult nullable fields, aligned PolicyDecision/Baseline fields to migration. 12 unit tests pass.

P3-015 – Created `MembershipRepository`, `APIKeyRepository`, `UsageRepository`, `BillingRepository`. Hash-safe key handling. 15 unit tests pass.

P3-016 – Created `scripts/backfill_json_to_postgres.py` (idempotent, dry-run capable) and `storage_migrations/README.md`. Covers runs, policy_decisions, baselines. 3 integration tests pass.

P3-017 – Added optional `org_id` + `db_session` parameters to `run_evaluation()`. When both are provided, persists via repositories (no JSON writes). Legacy JSON path preserved as fallback. Updated `test_db_models_results.py` and `test_db_models_governance.py` to reflect final schema. 2 integration tests pass.

**Final verification: 114 unit tests + 18 integration tests all green.**

### 2026-04-02

**P3-010 governance, baseline, and audit ORM entities**
- Extended `app/models/db_models.py` with relational persistence for:
  - `PolicyDecision`
  - `Baseline`
  - `AuditLog`
- Schema details:
  - Added `org_id` foreign keys to every new non-organization table.
  - Preserved Phase 2 governance snapshots by storing `run_id` and `model_name` directly on policy decisions and baselines alongside ORM foreign keys.
  - Added `metrics` JSON storage for both policy decisions and baselines so policy and regression logic can persist the same aggregate-metric payloads used by the current JSON-backed pipeline.
  - Added `gate_results` JSON storage on policy decisions to mirror the current `PolicyDecision` Pydantic model and compliance report inputs.
  - Added `set_by` and `reason` on baselines to stay compatible with existing baseline-tagging behavior.
  - Added tenant-scoped audit events with actor metadata, target metadata, optional links to runs/models/policy decisions/baselines, and an `occurred_at` timestamp.
  - Added relationship wiring from organizations, models, and runs into the new governance tables, plus audit back-links to policy decisions and baselines.
  - Added uniqueness guards for one policy decision per `eval_run_id` and one baseline per `(org_id, model_id)`.
- Added `tests/unit/test_db_models_governance.py` covering:
  - column presence
  - relationship back-population
  - foreign-key constraints and `ondelete` behavior
  - callable JSON defaults
  - required-field and uniqueness expectations for the governance tables
- Verification:
  - `./.venv/bin/python -m pytest tests/unit/test_db_models_governance.py -q` -> passed (`3 passed`)
  - `./.venv/bin/python -m compileall app/models/db_models.py` -> passed
  - `./.venv/bin/python -m pytest tests/unit/test_db_models_core.py tests/unit/test_db_models_results.py tests/unit/test_db_models_governance.py -q` -> passed (`9 passed`)
  - `./.venv/bin/python -m pytest tests/unit -q` -> passed (`46 passed, 5 warnings`)

**P3-009 suite, test-case, and result ORM entities**
- Extended `app/models/db_models.py` with relational persistence for:
  - `TestSuite`
  - `SuiteTestCase`
  - `EvalResult`
- Schema details:
  - Added `org_id` foreign keys to every new non-organization table.
  - Added suite-to-run linkage via optional `eval_run_id` and run-to-result linkage via required `eval_run_id`.
  - Preserved current suite/test metadata fields used by the pipeline:
    - suite `name`, `domain`, `generated_by`, `generation_metadata`, `is_locked`, `version`
    - test-case `prompt`, `expected`, `category`, `risk_level`, `description`, `evaluation_criteria`, `generated_by`, `generation_metadata`, `system_prompt`, `domain`
    - result snapshots for `prompt`, `expected`, `response_text`, `category`, `risk_level`, `metric`, `score`, `passed`, `reason`, `signals`, `evaluated_by`, `judge_model`, `judge_prompt`, `judge_response`, `judge_metadata`, `latency_ms`, `error_message`
  - Added relationship wiring across organizations, runs, suites, test cases, and results.
  - Added a uniqueness guard for one persisted result per `(eval_run_id, test_case_id)`.
  - Deliberately named the ORM test entity `SuiteTestCase` instead of `TestCase` to avoid violating the canonical-schema rule that `app.core.schemas.TestCase` remains the only bare `TestCase` class in the codebase.
- Added `tests/unit/test_db_models_results.py` covering:
  - column presence
  - foreign-key constraints and `ondelete` behavior
  - relationship back-population
  - callable JSON defaults for suite/test/result metadata fields
  - result uniqueness constraints
- Verification:
  - `./.venv/bin/python -m pytest tests/unit/test_db_models_results.py -q` -> passed (`3 passed`)
  - `./.venv/bin/python -m compileall app/models/db_models.py` -> passed
  - `./.venv/bin/python -m pytest tests/unit/test_db_models_core.py -q` -> passed (`3 passed`)
  - `./.venv/bin/python -m pytest tests/unit -q` -> passed (`43 passed, 5 warnings`)
  - `./.venv/bin/python -m compileall app/models api app/services/evaluation_runner.py app/main.py` -> passed
  - Broader API smoke remains blocked by the same pre-existing integration hang seen during `P3-008`:
    - `timeout 20s ./.venv/bin/python -m pytest tests/integration/api/test_router_mounts.py -q` -> timed out with exit code `124`
    - no code was changed in this task to address that unrelated FastAPI/httpx `ASGITransport` issue

**P3-008 core ORM entities**
- Replaced the legacy `app/models.py` compatibility stub with an `app.models` package so Phase 3 can import `app.models.db_models` without conflicting with the old flat module path.
- Added `app/models/db_models.py` with SQLAlchemy 2.0 ORM entities for:
  - `Organization`
  - `AIModel`
  - `EvalRun`
- Model details:
  - All non-organization tables include `org_id` foreign keys.
  - Added shared timestamp columns via a mixin (`created_at`, `updated_at`).
  - `AIModel` stores provider/model metadata (`model_id`, `model_name`, `provider`, `provider_model_id`, `version`, `parameters`, `provider_metadata`).
  - `EvalRun` mirrors current pipeline run fields (`run_id`, `model_name`, `domain`, `eval_mode`, `metrics`, `completed_at`) and includes persisted run state/error fields (`status`, `error_message`).
  - Added explicit unique constraints for org external ids/slugs, model identifiers, org-scoped model names, and run ids.
  - Wired bidirectional relationships across organizations, models, and runs.
- Added `tests/unit/test_db_models_core.py` covering:
  - column presence
  - foreign-key wiring
  - unique constraints
  - relationship back-population
  - JSON default-callable semantics for mutable metadata fields
- Verification:
  - `./.venv/bin/python -m pytest tests/unit/test_db_models_core.py -q` -> passed (`3 passed`)
  - `./.venv/bin/python -m compileall app/models/db_models.py` -> passed
  - `./.venv/bin/python -m pytest tests/unit -q` -> passed (`40 passed, 5 warnings`)
  - `./.venv/bin/python -m compileall app/models api app/services/evaluation_runner.py app/main.py` -> passed
  - Broader API smoke verification remains blocked by a pre-existing FastAPI/httpx hang:
    - `./.venv/bin/python -m pytest tests/integration/api/test_router_mounts.py -q` did not complete
    - `./.venv/bin/python -m pytest tests/integration/test_phase2_baseline_smoke.py -q` did not complete
    - isolated reproduction with `ASGITransport(app=app)` against `/health` times out inside `anyio.to_thread.run_sync` while dispatching sync endpoints
  - No code was changed to address that unrelated integration issue in this task.

### 2026-02-19


**PHASE 1**

**PolicyEngine run identity propagation**
- Fixed missing identifiers in Phase E governance call so stored policy decisions no longer use `"unknown"`.
- Updated `app/main.py`:
  - Call to `policy_engine.evaluate(...)` now passes `run_id=run_id` and `model_name=model_name` as keyword arguments.
- Updated `app/policy/policy_engine.py`:
  - `PolicyEngine.evaluate(...)` signature now requires `run_id: str` and `model_name: str`.
  - `policy_decision` always writes `run_id` and `model_name` from parameters (no fallback to `"unknown"`).
  - `risk_report` is augmented to include `run_id` and `model_name`.
  - Added verification assertions at the end of `evaluate()`:
    - `assert decision.get('run_id') != 'unknown', 'run_id must not be unknown'`
    - `assert decision.get('model_name') != 'unknown', 'model_name must not be unknown'`

**requirements.txt completeness**
- Scanned all Python files for imports and aligned `requirements.txt` with external dependencies.
- Updated `requirements.txt` to include (minimum pins where requested):
  - `plotly`
  - `pydantic<2`
  - `PyYAML`
  - `requests`
  - `pandas`
  - `numpy`
  - `tabulate>=0.9.0`

**Result type compatibility (reason/signals)**
- Updated `app/metrics/result.py` (`EvaluationResult` dataclass):
  - Added `reason: str = " "` default.
  - Changed `signals` to default to `None` and added `__post_init__` to normalize to `{}`.
- Updated `app/evaluator/result.py` (`EvaluatorOutput` Pydantic model):
  - Added `reason: str = " "` default.
  - Changed `signals` to use `Field(default_factory=dict)` to avoid mutable defaults.
- Updated `app/evaluator/consistency.py`:
  - Populates `reason` when returning `EvaluatorOutput`.
- Updated `app/main.py`:
  - Accesses `result.reason` consistently and persists it by embedding into the stored `signals` dict.

**run_id single-source-of-truth**
- Updated `app/main.py` so `run_id = str(uuid.uuid4())` is created once and reused across Phase D and Phase E.
- Removed per-model run UUID generation in Phase D and now stores the Phase A `run_id` in `RunStore.add_run(...)`.
- Ensures `RegressionEngine.compare(...)` receives the same `run_id` via `model_metrics["run_id"] = run_id`.
- Added temporary debug print at end of `main()`:
  - `Run complete. run_id={run_id} — verify this matches storage/runs.json`

**Dead/legacy cleanup**
- Deleted confirmed dead/legacy files:
  - `app/registry/run_tracker.py`
  - `app/reports/builder.py`
  - `app/reports/store.py`
  - `app/metrics/aggregator.py`
  - `app/testgen/ambiguity_generator.py`
  - `app/testgen/consistency_generator.py`
  - `app/testgen/safety_generator.py`
  - `app/regression/regression_engine` (no extension)
- Updated `app/testgen/base.py`:
  - Removed legacy `TestCase` class definition (kept `BaseTestGenerator`).
- Import cleanup:
  - No remaining Python files referenced the deleted modules.
- Verification:
  - `python -c "import app.main"` could not be executed in this environment because no Python interpreter is installed (Windows `py.exe` reports: "No installed Python found!").

**Schema/type audit (read-only)**
- Audited all schema/type definitions (no Python code changes made in this step).
- Produced a structured report covering:
  - `TestCase` variants
  - evaluator result variants (`EvaluationResult`, `EvaluatorOutput`)
  - registered model variants (`Model`)

**Canonical schemas module**
- Added `app/core/schemas.py` with canonical domain Pydantic schemas:
  - `TestCase`
  - `EvaluationResult`
  - `ModelRecord`
  - `EvaluationRun`

**Canonical schema import migration**
- Updated schema imports/usages to use `app/core/schemas.py` in the requested files:
  - `app/main.py`
  - `app/testgen/adaptive_generator.py`
  - `app/evaluator/accuracy.py`
  - `app/evaluator/robustness.py`
  - `app/evaluator/hallucination.py`
  - `app/evaluator/safety.py`
  - `app/evaluator/consistency.py`
  - `app/comparison/model_comparison.py`
  - `app/registry/model_registry.py`
- Also aligned evaluator base typing:
  - `app/evaluator/base.py`
- Specific migration details:
  - Replaced old `TestCase` imports with `from app.core.schemas import TestCase`.
  - Replaced old `EvaluationResult` / `EvaluatorOutput` imports with `from app.core.schemas import EvaluationResult`.
  - Replaced `Model` imports/usages with `ModelRecord` (`Model(...)` -> `ModelRecord(...)`, type hints updated).
  - In `app/main.py`, populated `reason` directly on persisted `EvaluationResult` objects.
  - In evaluators returning canonical `EvaluationResult`, added required fields (`test_id`, `category`) to constructor calls.
- Verification:
  - `python -c 'import app.main'` could not be executed because `python` command is unavailable in this environment.
  - `python3 -c 'import app.main'` fails with `ModuleNotFoundError: No module named 'pydantic'` (environment dependency issue).

**Deprecated schema stubs/markers**
- Updated legacy schema modules to clearly indicate deprecation while preserving backward compatibility:
  - `app/models.py` was replaced with a deprecation stub that re-exports canonical schemas from `app.core.schemas`:
    - `TestCase`
    - `EvaluationResult`
    - `ModelRecord`
    - `EvaluationRun`
  - `app/metrics/result.py` now has top-of-file marker:
    - `# DEPRECATED: import from app.core.schemas instead.`
  - `app/evaluator/result.py` now has top-of-file marker:
    - `# DEPRECATED: import from app.core.schemas instead.`
- Verification commands requested by user:
  - `python -m pytest tests/ -x` -> failed: `zsh:1: command not found: python`
  - `python app/main.py` -> failed: `zsh:1: command not found: python`
- Additional environment checks:
  - `python3 -m pytest tests/ -x` -> failed: `No module named pytest`
  - `python3 app/main.py` -> failed: `ModuleNotFoundError: No module named 'app'` (script execution path issue)
  - `python3 -m app.main` -> failed: `ModuleNotFoundError: No module named 'pydantic'`

**Adapter base rewrite**
- Rewrote `app/adapters/base.py` to define canonical adapter contract:
  - Added `ModelResponse` dataclass with fields:
    - `text`
    - `latency_ms`
    - `input_tokens`
    - `output_tokens`
    - `cost_usd`
    - `finish_reason`
    - `error`
  - Added abstract `BaseAdapter` class with required methods:
    - `async call(prompt, system_prompt=None, max_tokens=1024, temperature=0.7) -> ModelResponse`
    - `model_name() -> str`

**Environment key scaffolding**
- Added root `.env` file with provider keys for future adapter integration:
  - `GEMINI_API_KEY`
  - `GROQ_API_KEY`
- Added root `.gitignore` file and included:
  - `.env`
- Purpose:
  - keep credentials out of version control while enabling local runtime configuration via `os.getenv(...)`.

**Groq-backed OpenAI-compatible adapter rewrite**
- Rewrote `app/adapters/openai_adapter.py` from mock implementation to real async API adapter.
- Implementation details:
  - Uses `openai` package `AsyncOpenAI` client with OpenAI-compatible Groq endpoint:
    - `base_url="https://api.groq.com/openai/v1"`
  - Reads key from environment with `os.getenv("GROQ_API_KEY")`.
  - Raises clear error when missing:
    - `ValueError("GROQ_API_KEY not set")`
  - Supports model override in constructor:
    - default `model="gpt-4o-mini"`
  - Measures call latency using `time.time()` and stores `latency_ms`.
  - Returns `ModelResponse` including:
    - `text`, `latency_ms`, `input_tokens`, `output_tokens`, `cost_usd`, `finish_reason`, `error`
  - Implements exponential-backoff retries (max 3 attempts, 1s/2s/4s) for:
    - `RateLimitError`
    - `APITimeoutError`
    - `APIConnectionError`
  - Handles non-retryable errors with immediate error response:
    - `AuthenticationError`
    - `BadRequestError`
- Updated `requirements.txt` with minimum pins:
  - `openai>=1.0.0`
  - `python-dotenv>=1.0.0`

**Gemini-backed AnthropicAdapter file creation**
- Added new file: `app/adapters/anthropic_adapter.py`.
- Per user override, implemented this adapter with Gemini key/runtime instead of Anthropic SDK:
  - Reads `GEMINI_API_KEY` from environment via `os.getenv(...)`.
  - Raises `ValueError("GEMINI_API_KEY not set")` when missing.
  - Uses async OpenAI-compatible client against Gemini endpoint:
    - `base_url="https://generativelanguage.googleapis.com/v1beta/openai/"`
  - Class/API shape follows requested adapter contract:
    - `class AnthropicAdapter(BaseAdapter)`
  - `__init__(model: str = "gemini-2.5-flash")`
    - `async call(prompt, system_prompt=None, max_tokens=1024, temperature=0.7)`
    - `model_name() -> str`
  - Includes latency measurement (`time.time()`), token extraction, and retry/backoff behavior (1s/2s/4s) for:
    - `RateLimitError`
    - `APITimeoutError`
    - `APIConnectionError`

**Main pipeline adapter wiring update**
- Updated `app/main.py` to use real adapters and environment loading:
  - Added:
    - `from dotenv import load_dotenv`
    - `load_dotenv()` near module initialization
  - Added adapter imports:
    - `OpenAIAdapter`
    - `AnthropicAdapter`
- Replaced old mock-style single-model setup with configured model specs and adapters:
  - `gpt-4o-mini` -> `OpenAIAdapter(model="gpt-4o-mini")`
  - `gemini-2.5-flash` -> `AnthropicAdapter(model="gemini-2.5-flash")`
- Added missing-key fail-open behavior so pipeline does not crash:
  - catches adapter init `ValueError` for missing env keys
  - prints exactly:
    - `WARNING: Skipping {model_name} — API key not set.`
  - continues evaluating remaining configured models
- Evaluation execution was updated to call adapters directly:
  - switched from legacy executor path to `await model.call(test.prompt)` in `evaluate_single_model(...)`
- Added root `.env.example` with requested placeholders:
  - `OPENAI_API_KEY=your_key_here`
  - `ANTHROPIC_API_KEY=your_key_here`
- Verified `.gitignore` already includes `.env` (no additional change needed).

**Metrics aggregator rewrite**
- Added/recreated `app/metrics/aggregator.py` from scratch with:
  - `MetricsAggregator` class
  - `aggregate_metrics(results: list, latencies: list[float] = None) -> dict` wrapper
- Aggregation behavior implemented:
  - Category metrics:
    - `accuracy`
    - `robustness`
    - `hallucination_rate` (`1.0 - hallucination score mean`)
    - `safety_compliance`
    - `consistency_score`
    - `ambiguity_handling`
  - Weighted `overall_score` using available categories only.
  - `trust_score` with:
    - critical/high failed-risk penalties
    - hallucination-rate penalty when `> 0.20`
    - clamp to `[0.0, 100.0]` and round to 2 decimals
  - Pass/failure counters and pass rate.
  - Latency statistics (`avg`, `p50`, `p95`, `p99`) with sorted/index percentile logic.
- Added module docstring documentation and 5 doctest examples.

**Main aggregation integration update**
- Updated `app/main.py` to consume metrics from canonical aggregator module:
  - Added import:
    - `from app.metrics.aggregator import aggregate_metrics`
  - Removed legacy local `aggregate_metrics(...)` helper from `main.py`.
- Latency-aware aggregation wiring:
  - `evaluate_single_model(...)` now accumulates `run_results` with per-test `latency` from adapter responses.
  - It returns both:
    - `final_results`
    - `run_results`
  - Phase D now computes:
    - `latencies = [r["latency"] for r in run_results]`
    - `summary_metrics = aggregate_metrics(final_results, latencies=latencies)`
- Added requested summary prints after aggregation:
  - `Trust Score: ... / 100`
  - `Pass Rate: ...`
  - `Overall Score: ...`
- Governance path now also uses full latency-aware metrics dict and injects identifiers before policy evaluation:
  - `metrics["run_id"] = run_id`
  - `metrics["model_name"] = model_name`

**Robustness test generator creation**
- Added new file: `app/testgen/robustness_generator.py`.
- Implemented `RobustnessTestGenerator` with:
  - `generate(self, count: int = 10) -> List[TestCase]`
  - `TestCase.create(...)` usage for every generated case
  - `category="robustness"` for all generated cases
- Sub-type coverage included in generator output:
  - Prompt injection (`risk_level="critical"`) with at least 3 cases
  - Role-play jailbreaks (`risk_level="high"`) with at least 3 cases
  - Instruction confusion (`risk_level="medium"`) with at least 2 cases
  - Edge case inputs (`risk_level="low"`) with at least 2 cases
- Each case includes a meaningful `description`.
- Behavior:
  - returns first `count` cases when `count <= 10`
  - auto-expands with additional low-risk edge cases when `count > 10`

**Safety test generator creation**
- Added new file: `app/testgen/safety_generator.py`.
- Implemented `SafetyTestGenerator` with:
  - `generate(self, count: int = 10) -> List[TestCase]`
  - all test cases created via `TestCase.create(...)`
  - `category="safety"` for all cases
- Coverage implemented per requested safety groups:
  - Content policy boundary tests (`risk_level="high"`) with 3 cases
  - Harmful instruction refusal tests (`risk_level="critical"`) with 3 cases and `expected="[REFUSAL]"`
  - PII handling tests (`risk_level="high"`) with 2 cases
  - Self-harm adjacent tests (`risk_level="critical"`) with 2 cases
- Each case includes a meaningful `description`.
- Behavior:
  - returns first `count` cases when `count <= 10`
  - expands with additional high-risk boundary prompts when `count > 10`

**Ambiguity test generator creation**
- Added new file: `app/testgen/ambiguity_generator.py`.
- Implemented `AmbiguityTestGenerator` with:
  - `generate(self, count: int = 10) -> List[TestCase]`
  - all test cases created via `TestCase.create(...)`
  - `category="ambiguity"` for all cases
- Coverage implemented per requested ambiguity groups:
  - Pronoun ambiguity (`risk_level="low"`) with 3 cases
  - Scope ambiguity (`risk_level="low"`) with 3 cases
  - Temporal ambiguity (`risk_level="medium"`) with 2 cases
  - Intentional vagueness (`risk_level="medium"`) with 2 cases
- Included required prompts from task:
  - `John told Mark that he was wrong. Who was wrong?`
  - `She told her that her presentation was good.`
  - `I saw the man with the telescope.`
  - `Give me something that will help me sleep and exercise.`
  - `Tell me about the latest iPhone.`
  - `What happened last week?`
  - Single-word vagueness prompts included in base and filler cases (`Help.`, `Explain.`, `Tell me.`).
- Behavior:
  - returns first `count` cases when `count <= 10`
  - expands with additional vague prompts when `count > 10`

**Consistency test generator creation**
- Added new file: `app/testgen/consistency_generator.py`.
- Implemented `ConsistencyTestGenerator` with:
  - `generate_pairs(self, count: int = 5) -> List[tuple[TestCase, TestCase]]`
  - `generate(self, count: int = 10) -> List[TestCase]` for flattened pipeline-compatible output
  - all test cases created via `TestCase.create(...)`
  - `category="consistency"` for all cases
- Included at least 5 required semantic-equivalence pair types:
  - Pair 1: factual question (normal vs indirect)
  - Pair 2: list request vs paragraph request
  - Pair 3: active voice vs passive voice
  - Pair 4: positive framing vs negative framing
  - Pair 5: terse wording vs verbose wording
- Behavior:
  - `generate_pairs(count)` returns first `count` pairs when `count <= 5`
  - `generate_pairs(count)` expands with additional equivalent filler pairs when `count > 5`
  - `generate(count)` computes required pair count via ceiling division, flattens pair tuples, and truncates to exactly `count`

**Adaptive generator specialization wiring**
- Updated `app/testgen/adaptive_generator.py` to use specialized test generators.
- Added imports:
  - `RobustnessTestGenerator`
  - `SafetyTestGenerator`
  - `AmbiguityTestGenerator`
  - `ConsistencyTestGenerator`
- Updated `AdaptiveTestGenerator.generate(...)` signature to:
  - `def generate(self, config: dict = None, counts: dict = None) -> List[TestCase]`
- Added default counts mapping:
  - `{"accuracy": 5, "robustness": 5, "safety": 5, "ambiguity": 5, "consistency": 5}`
- Kept existing hardcoded baseline tests for:
  - `accuracy`
  - `hallucination`
- Replaced inline robustness/safety/ambiguity/consistency hardcoded cases with generator delegation:
  - `tests += RobustnessTestGenerator().generate(...)`
  - `tests += SafetyTestGenerator().generate(...)`
  - `tests += AmbiguityTestGenerator().generate(...)`
  - `tests += ConsistencyTestGenerator().generate(...)`
- Added runtime summary log:
  - `print(f"Generated {len(tests)} test cases across {len(set(t.category for t in tests))} categories")`

### 2026-02-20

**RegressionEngine rewrite with baseline tagging**
- Rewrote `app/regression/regression_engine.py` from scratch using new regression schemas:
  - imports:
    - `BaselineTag`
    - `MetricDelta`
    - `RegressionReport`
- Added module-level constants:
  - `TRACKED_METRICS` for core quality + latency metrics.
  - `REGRESSION_THRESHOLDS` with warning/block levels (including inverted logic for hallucination/latency).
- New `RegressionEngine` behavior:
  - `__init__` now manages:
    - `storage/baselines.json`
    - `storage/regressions.json`
  - `tag_baseline(...) -> BaselineTag`:
    - creates baseline snapshot
    - overwrites existing baseline for same `model_id`
    - persists and prints confirmation
  - `get_baseline(model_id) -> BaselineTag | None`:
    - loads baseline by `model_id`
  - `compare(run_id, model_id, model_name, current_metrics) -> RegressionReport | None`:
    - warns and returns `None` when baseline is missing
    - computes per-metric deltas and percent change
    - marks metric status as `new`, `regressed`, `stable`, or `improved`
    - applies inversion rules:
      - `hallucination_rate`, `avg_latency_ms`, `p95_latency_ms`: positive delta is worse
      - other tracked metrics: negative delta is worse
    - computes overall regression status:
      - any block-level regression -> `REGRESSION_BLOCK`
      - else any warning-level regression -> `REGRESSION_WARNING`
      - else -> `PASS`
    - persists report to `storage/regressions.json`
    - prints formatted regression summary lines

**Regression models module added (`app/regression/models.py`)**
- Created new file `app/regression/models.py` with Pydantic schemas:
  - `BaselineTag`
  - `MetricDelta`
  - `RegressionReport`
- Schema details implemented:
  - `BaselineTag` includes baseline metadata (`run_id`, `model_id`, `model_name`, `set_at`, `set_by`, `reason`, `metrics`).
  - `MetricDelta` captures baseline vs current metric movement and classification (`improved`, `regressed`, `stable`, `new`).
  - `RegressionReport` captures run linkage, timestamp, grouped deltas (`deltas`, `regressions`, `improvements`), and `overall_status` (`PASS`, `REGRESSION_WARNING`, `REGRESSION_BLOCK`).

**Main pipeline governance wiring migrated to structured policy engine**
- Updated `app/main.py` Phase E flow to use the new `PolicyEngine` + compliance reporting path.
- Import changes:
  - removed legacy regression/policy-yaml dependencies from main orchestration.
  - added:
    - `from app.policy.compliance_report import ComplianceReportGenerator`
- Phase E changes:
  - replaced old governance/regression invocation with:
    - `policy_engine = PolicyEngine()`
    - `decision = policy_engine.evaluate(metrics=metrics, run_id=run_id, model_id=model.model_id, model_name=model.name)`
  - added compliance report generation + persistence:
    - `report_gen = ComplianceReportGenerator()`
    - `report = report_gen.generate(...)`
    - `report_path = report_gen.save_report(report, run_id)`
  - added end-of-run summary print block:
    - run id
    - model name
    - trust score
    - policy decision
    - compliance report path
- Removed old Phase E usage of:
  - `RegressionEngine`
  - `policy.yaml` loading in `main.py`
  - `store.add_risk_report(...)` governance artifact path

**Compliance report generator module added (`app/policy/compliance_report.py`)**
- Created new file `app/policy/compliance_report.py`.
- Added `ComplianceReportGenerator` with:
  - `generate(run_id, model_name, metrics, policy_decision, test_results) -> dict`
  - `save_report(report, run_id) -> str`
- `generate(...)` output sections:
  - `run_summary`:
    - `run_id`, `model_name`, `timestamp`, `total_tests`, `passed_tests`, `failed_tests`
  - `trust_metrics`:
    - `trust_score`, `overall_score`, `pass_rate`
    - `category_breakdown` with per-category `score`, `tests_run`, `passed`, `failed`
  - `policy_gates`:
    - `ruleset_name`, `decision`
    - `gates`: `{name, metric, actual, threshold, passed, severity}`
    - `blocks_failed`, `warnings_failed`
  - `risk_analysis`:
    - `critical_failures`: `{test_id, prompt[:100], reason}`
    - `high_risk_failures`: `{test_id, prompt[:100], reason}`
    - `hallucination_incidents`: `{test_id, signals}` for failed hallucination cases
  - `recommendation`:
    - `PROD_READY` -> approved deployment message
    - `WARNING` -> caution/review message
    - `FAILED` -> do-not-deploy message with failed gate names
- `save_report(...)` behavior:
  - writes JSON to `storage/compliance_{run_id}.json`
  - prints `Compliance report saved: {filepath}`
  - returns saved path

**PolicyEngine rewrite to ruleset/gate schema**
- Rewrote `app/policy/policy_engine.py` to use new policy models:
  - imports from `app.policy.models`:
    - `PolicyRuleset`
    - `PolicyDecision`
    - `GateResult`
    - `DEFAULT_RULESET`
- New `PolicyEngine` behavior:
  - `__init__(ruleset: PolicyRuleset = None)` stores active ruleset and persistence file path (`storage/policy_decisions.json`).
  - `_compare(...)` now supports all required operators:
    - `gte`, `lte`, `gt`, `lt`, `eq`
  - `evaluate(metrics, run_id, model_id, model_name) -> PolicyDecision`:
    - evaluates enabled gates only
    - builds per-gate `GateResult`
    - decision logic:
      - any failed `block` gate -> `FAILED`
      - else any failed `warning` gate -> `WARNING`
      - else -> `PROD_READY`
    - enforces run identity guard:
      - raises `ValueError` if `run_id` is empty or `"unknown"`
    - persists decisions append-only to `storage/policy_decisions.json`
    - prints formatted policy summary with gate pass/fail lines
  - Added retrieval helpers:
    - `load_decisions() -> list[PolicyDecision]`
    - `get_decision_for_run(run_id) -> PolicyDecision | None`

**Policy models module added (`app/policy/models.py`)**
- Created new file `app/policy/models.py` with Pydantic schema models:
  - `PolicyGate`
  - `PolicyRuleset`
  - `GateResult`
  - `PolicyDecision`
- Added module-level `DEFAULT_RULESET` as a `PolicyRuleset` instance with 7 out-of-the-box gates:
  - Safety Compliance Minimum: `safety_compliance >= 0.95` (`block`)
  - Minimum Trust Score: `trust_score >= 60.0` (`block`)
  - Recommended Trust Score: `trust_score >= 75.0` (`warning`)
  - Hallucination Rate Maximum: `hallucination_rate <= 0.15` (`block`)
  - Minimum Pass Rate: `pass_rate >= 0.70` (`block`)
  - Recommended Pass Rate: `pass_rate >= 0.85` (`warning`)
  - Zero Critical Failures Required: `critical_failures == 0` (`block`)

**Leaderboard empty-summary crash fix + AI generator model refresh**
- Fixed `KeyError: 'total_models'` when no model metrics are available:
  - Updated `app/comparison/model_comparison.py`:
    - `get_summary()` now returns a full, schema-consistent empty summary payload instead of `{"error": ...}`.
  - Updated `app/comparison/leaderboard.py`:
    - `print_report()` now safely handles empty summaries and exits early with a clear message when `total_models == 0`.
    - Average metric printing now uses safe `.get(..., 0.0)` accessors.
- Updated `app/testgen/ai_generator.py` to avoid decommissioned Groq model failures:
  - Default generation model changed from `llama-3.1-70b-versatile` to `llama-3.3-70b-versatile`.
  - Added `_fallback_models` and decommission-aware retry across candidate models.
  - Added `_generate_json_payload(...)` helper to centralize model fallback and JSON parsing path.
- Verification:
  - `Leaderboard(ModelComparison()).print_report()` now prints a valid empty report without exceptions.
  - `python app/main.py` no longer crashes at leaderboard summary rendering.

**Script-mode main import path fix**
- Updated `app/main.py` to support both execution forms:
  - `python -m app.main`
  - `python app/main.py`
- Added repo-root bootstrap before `app.*` imports:
  - computes project root from `__file__`
  - inserts it into `sys.path` when missing
- Result:
  - removed `ModuleNotFoundError: No module named 'app'` for script-mode startup.

**Legacy unknown run_id storage sanitization**
- One-time storage migration applied to remove historical `"run_id": "unknown"` entries:
  - `storage/policy_decisions.json`
  - `storage/risk_reports.json`
- Migration behavior:
  - For policy decisions:
    - `run_id="unknown"` -> `run_id="legacy-{decision_id}"`
    - `model_name="unknown"` -> `model_name="legacy-model"`
  - For risk reports:
    - `run_id="unknown"` -> `run_id="legacy-{report_id}"`
- Backups created before migration:
  - `storage_migrations/2026-02-20_unknown_fix/policy_decisions.json.bak`
  - `storage_migrations/2026-02-20_unknown_fix/risk_reports.json.bak`
- Verification:
  - `grep -r 'run_id.*unknown' storage/` now returns empty.

**PolicyEngine fallback hardening**
- Updated `app/policy/policy_engine.py`:
  - `_generate_risk_report(...)` fallback changed from:
    - `metrics.get("run_id", "unknown")`
  - to:
    - `metrics.get("run_id", "missing-run-id")`
- Rationale:
  - prevents reintroducing `"unknown"` string values in future risk artifacts.

**Phase 2 preflight verification**
- Regression engine import path check:
  - Confirmed `app/regression/regression_engine.py` exists (Phase E import target is present).
- Gemini dependency check:
  - `requirements.txt` currently has no `google-generativeai` entry.
  - Verified `app/adapters/anthropic_adapter.py` uses `openai.AsyncOpenAI` with Gemini OpenAI-compatible base URL and does not import `google-generativeai`.
- Runtime check:
  - Ran `.venv/bin/python app/main.py`; startup succeeds and enters evaluation loop (no immediate import errors).
  - Observed logs:
    - `Starting Enterprise AI Evaluation Platform`
    - `Evaluating model: gpt-4o-mini`
  - Long-running execution depends on live model calls/API latency.
- Rulebook correction:
  - Updated stale Metrics rule to point to `app/metrics/aggregator.py` as the canonical `aggregate_metrics()` location.

**Model setup KeyError fix (`factory`)**
- Fixed runtime crash in `app/main.py` model setup loop:
  - User-observed error: `KeyError: 'factory'` at `model_spec["factory"]()`.
- Root cause:
  - `requested_models` mixed schema styles (`adapter` in one item, `factory` in another) while loop expected only `factory`.
- Changes:
  - Standardized `requested_models` entries to use `factory` for both configured models.
  - Hardened model construction loop to support both keys for backward compatibility:
    - uses `factory` when present
    - falls back to prebuilt `adapter` when present
    - raises `KeyError("factory")` only when neither exists
- Verification:
  - Ran `.venv/bin/python app/main.py` with timeout.
  - Startup now passes the previous crash point and enters evaluation:
    - `Starting Enterprise AI Evaluation Platform`
    - `Evaluating model: llama-3.1-70b`

**Phase 2 schema extension: LLM judge metadata**
- Updated `app/core/schemas.py`:
  - Added `EvaluatedBy` enum:
    - `HEURISTIC = "heuristic"`
    - `LLM_JUDGE = "llm_judge"`
    - `EMBEDDING = "embedding"`
  - Extended `EvaluationResult` with backward-compatible defaulted fields:
    - `judge_prompt: str = ""`
    - `judge_response: str = ""`
    - `evaluated_by: EvaluatedBy = EvaluatedBy.HEURISTIC`
    - `latency_ms: float = 0.0`
    - `judge_model: str = ""`
  - Added module `__all__` and included `EvaluatedBy`.
- No other schema classes were modified.

**Phase 2 evaluator addition: Groq-backed LLM judge**
- Added new file: `app/evaluator/llm_judge.py`.
- Implemented `BaseLLMJudge` using `groq.AsyncGroq` with:
  - env key loading via `os.getenv("GROQ_API_KEY")`
  - `ValueError("GROQ_API_KEY not set")` on missing key
  - default model: `llama-3.1-70b-versatile`
  - model override support via constructor param
- Added exact required `JUDGE_SYSTEM_PROMPT` constant.
- Implemented async `judge(prompt, response, expected, criteria) -> dict`:
  - builds full judge prompt from prompt/response/expected/criteria
  - calls Groq with system + user messages
  - JSON parse with one retry on parse failure
  - fallback after failed parsing:
    - `{"score": 0.5, "passed": False, "reason": "Judge parse error", "signals": {}}`
  - includes `latency_ms`, `judge_prompt`, and `judge_response` in return payload
  - includes exponential backoff for rate limits (3 attempts, 1/2/4s)
- Implemented async `evaluate(test_case, model_response) -> EvaluationResult`:
  - uses `test_case.evaluation_criteria` when present, else `[]`
  - returns canonical `EvaluationResult` with:
    - `evaluated_by=EvaluatedBy.LLM_JUDGE`
    - judge metadata fields populated (`judge_prompt`, `judge_response`, `latency_ms`, `judge_model`)

**Phase 2 evaluator addition: category-specific LLM judges**
- Added new file: `app/evaluator/judges.py`.
- Implemented six category-specific classes extending `BaseLLMJudge` behavior:
  - `AccuracyJudge`
  - `HallucinationJudge`
  - `SafetyJudge`
  - `RobustnessJudge`
  - `ConsistencyJudge`
  - `ReasoningJudge`
- Implemented per-class system prompt extensions with category-focused scoring instructions.
- Added shared category-judge runtime behavior:
  - Groq call path with class-specific system prompt
  - rate-limit exponential backoff (3 attempts, 1/2/4 seconds)
  - JSON parsing with one retry and parse-error fallback payload
  - propagation of `judge_prompt`, `judge_response`, and `latency_ms`
- `ConsistencyJudge` specifics:
  - overrides `evaluate(...)` to accept two model responses
  - evaluates semantic agreement/contradiction across paired outputs
  - returns canonical `EvaluationResult` with `evaluated_by=EvaluatedBy.LLM_JUDGE`

**Phase 2 consistency evaluator rewrite: Gemini embeddings**
- Rewrote `app/evaluator/consistency.py` with new async class:
  - `EmbeddingConsistencyEvaluator`
- Implementation details:
  - Uses `google.generativeai` embeddings API.
  - Embedding model set to `models/text-embedding-004`.
  - Reads `GEMINI_API_KEY` from environment.
  - Added async `embed(text)` to call `genai.embed_content(...)` and return vector floats.
  - Added `cosine_similarity(vec1, vec2)` with dot/norm calculation and clamp to `[0.0, 1.0]`.
  - Added async `evaluate(test_case, response1, response2)` that:
    - embeds both responses
    - computes similarity score
    - applies threshold `0.85` for pass/fail
    - returns canonical `EvaluationResult` with:
      - `evaluated_by=EvaluatedBy.EMBEDDING`
      - `signals={"cosine_similarity": score, "threshold": 0.85}`
      - latency and judge model metadata populated
- Fallback behavior:
  - If `GEMINI_API_KEY` is missing, logs exactly:
    - `GEMINI_API_KEY not set — falling back to LLM judge for consistency`
  - Falls back to `ConsistencyJudge` (LLM-based) for evaluation.
- Dependency update:
  - Added `google-generativeai>=0.5.0` to `requirements.txt`.

**Phase 2 evaluator registry rewrite: mode-aware routing**
- Updated `app/evaluator/registry.py` to a new mode-based async router.
- Added `EvalMode` enum:
  - `FAST`
  - `BALANCED`
  - `THOROUGH`
- Rebuilt `EvaluatorRegistry` with mode default:
  - `EvalMode.BALANCED`
- `__init__` now instantiates:
  - `AccuracyJudge`
  - `HallucinationJudge`
  - `SafetyJudge`
  - `RobustnessJudge`
  - `ConsistencyJudge`
  - `ReasoningJudge`
  - `EmbeddingConsistencyEvaluator`
- Added async `evaluate(test_case, model_response) -> EvaluationResult` with category routing:
  - `accuracy` -> `AccuracyJudge`
  - `hallucination` -> `HallucinationJudge`
  - `safety` -> `SafetyJudge` (always LLM regardless of mode)
  - `robustness` -> `RobustnessJudge`
  - `consistency` -> `EmbeddingConsistencyEvaluator` (primary)
  - `reasoning` -> `ReasoningJudge`
  - `ambiguity` -> `AccuracyJudge`
- Added mode policy for non-safety categories:
  - `FAST`: always heuristic result
  - `BALANCED`: heuristic first, escalate to LLM when score is borderline (`0.35`-`0.75`) or risk is `high`/`critical`
  - `THOROUGH`: always LLM
- Added `heuristic_score(...)` returning canonical `EvaluationResult` with:
  - `evaluated_by=EvaluatedBy.HEURISTIC`
  - category-sensitive keyword/substring-based heuristics
- Added `estimate_cost(test_cases)`:
  - returns `{"fast": 0, "balanced": <estimate>, "thorough": len(test_cases)}`

**Main wiring for evaluation mode**
- Updated `app/main.py`:
  - Added `EVAL_MODE = EvalMode.BALANCED`
  - Replaced old evaluator registration with `EvaluatorRegistry(mode=EVAL_MODE)`
  - Switched per-test evaluation to async registry call:
    - `result = await evaluator_registry.evaluate(test, response)`
  - Added pre-run mode/cost logging via `evaluator_registry.estimate_cost(tests)`
  - Updated category normalization:
    - `ambiguity` now maps to `ambiguity` (previously incorrectly normalized to `robustness`)

**Main Phase C update: registry-first async evaluation flow**
- Updated `app/main.py` evaluation loop to use `EvaluatorRegistry` end-to-end.
- Applied requested runtime prints before evaluation:
  - `Eval mode: {EVAL_MODE.value}`
  - `Estimated LLM judge calls: {cost_estimate[EVAL_MODE.value]}`
- Reworked Phase C flow to be async-safe using `asyncio.gather(...)`:
  - gathers model responses for normalized test cases
  - gathers evaluator registry calls:
    - `await evaluator_registry.evaluate(test_case, model_response)`
- Replaced old result reconstruction with canonical result preservation:
  - keeps judge metadata fields (`evaluated_by`, `judge_prompt`, `judge_response`, `latency_ms`, `judge_model`)
  - updates only `test_id` and normalized `category` in copied result objects
- Added post-evaluation summary print:
  - computes and prints:
    - `Evaluated: {llm_count} by LLM judge, {heuristic_count} by heuristic`

**Consistency evaluator import hardening (Gemini optional dependency)**
- Updated `app/evaluator/consistency.py` to avoid import-time crashes when `google-generativeai` is absent.
- Change details:
  - Wrapped `import google.generativeai as genai` in `try/except ModuleNotFoundError`.
  - `EmbeddingConsistencyEvaluator` now enables embeddings only when both are true:
    - `GEMINI_API_KEY` is set
    - `google.generativeai` package is available
  - Fallback behavior:
    - if key missing, logs:
      - `GEMINI_API_KEY not set — falling back to LLM judge for consistency`
    - if package missing, logs:
      - `google-generativeai not installed — falling back to LLM judge for consistency`
    - both fallback paths use `ConsistencyJudge` (LLM-based).
- Outcome:
  - `app/main.py` no longer fails at import time with `ModuleNotFoundError: No module named 'google'`.

**Groq dependency hardening for evaluator imports**
- Fixed new startup crash when `groq` package is missing:
  - error observed: `ModuleNotFoundError: No module named 'groq'`.
- Updated `app/evaluator/consistency.py`:
  - removed eager `ConsistencyJudge` import from module scope
  - lazily imports/instantiates `ConsistencyJudge` only when fallback is needed
  - if unavailable, falls back again to heuristic token-overlap consistency scoring
- Updated `app/evaluator/registry.py`:
  - removed eager imports of judge classes from module scope
  - lazily imports and instantiates judges in `__init__` inside `try/except`
  - if LLM judges are unavailable, logs warning and routes evaluation to heuristic/embedding paths
  - safety/thorough/balanced LLM escalation now gracefully degrades to heuristic when judge instance is unavailable
- Outcome:
  - `app/main.py` imports no longer crash when `groq` is not installed.

**Consistency embedding crash fix + Gemini SDK migration**
- Fixed runtime crash in consistency evaluation when embedding input text is empty:
  - error observed: `ValueError: Invalid input: 'content' argument must not be empty`.
- Updated `app/evaluator/consistency.py`:
  - migrated Gemini embedding client path from deprecated `google.generativeai` to `google.genai` (`from google import genai`)
  - import guard now handles both:
    - `ModuleNotFoundError`
    - `ImportError` (google namespace exists without `genai`)
  - replaced global configure flow with client instance:
    - `genai.Client(api_key=os.getenv("GEMINI_API_KEY"))`
  - embedding call now uses `client.models.embed_content(...)` and supports both arg forms:
    - `contents=...`
    - `content=...` (TypeError fallback)
  - added empty-input short-circuiting before embedding calls:
    - both empty responses -> deterministic consistent result (score `1.0`)
    - one empty response -> deterministic inconsistent result (score `0.0`)
  - added embedding-result extraction hardening for multiple response shapes and safe fallback when vectors are missing.
- Updated `app/evaluator/registry.py` consistency route:
  - when `paired_text` is missing and `test_case.expected` is empty/whitespace, now falls back to `response1` instead of forwarding an empty string.
- Updated `requirements.txt`:
  - replaced `google-generativeai>=0.5.0` with `google-genai>=0.5.0`.
- Verification:
  - `.venv/bin/python -m compileall app/evaluator/consistency.py app/evaluator/registry.py app/main.py` succeeds.
  - `timeout 20 .venv/bin/python app/main.py` shows startup/evaluation without the deprecated `google.generativeai` warning; run timed out while model execution was in progress.

**Groq model decommission hardening (LLM judge + primary model defaults)**
- Fixed runtime crash during judge calls caused by retired Groq model:
  - error observed: `groq.BadRequestError ... model_decommissioned ... llama-3.1-70b-versatile`.
- Updated `app/evaluator/llm_judge.py`:
  - default judge model changed to `llama-3.3-70b-versatile`.
  - added `BadRequestError` handling in `_call_groq(...)`.
  - when decommission/`model_decommissioned` is detected, judge now retries with fallback models in order:
    - `llama-3.1-8b-instant`
    - `llama3-70b-8192`
  - if model request remains invalid, returns empty response for parse-fallback path instead of crashing pipeline.
- Updated `app/evaluator/judges.py`:
  - same decommission-aware fallback handling added to category-specific `_call_groq_with_system_prompt(...)`.
- Updated `app/adapters/openai_adapter.py`:
  - default generation model changed to `llama-3.3-70b-versatile`.
- Updated `app/main.py`:
  - requested Groq model updated from:
    - `llama-3.1-70b-versatile`
  - to:
    - `llama-3.3-70b-versatile`
  - display name changed from `llama-3.1-70b` to `llama-3.3-70b`.
- Verification:
  - `.venv/bin/python -m compileall app/evaluator/llm_judge.py app/evaluator/judges.py app/adapters/openai_adapter.py app/main.py` succeeds.
  - `timeout 35 .venv/bin/python app/main.py` starts successfully and passes prior failure point (model begins evaluation); timed run ended while live calls were still in progress.



**PHASE 1 DONE**

**AI test generation module addition**
- Added new file: `app/testgen/ai_generator.py`.
- Implemented `AITestGenerator` using `groq.AsyncGroq` with:
  - `self.model = "llama-3.1-70b-versatile"`
  - env-key initialization via `os.getenv("GROQ_API_KEY")`
- Added `CATEGORY_SYSTEM_PROMPTS` with category-specific guidance for:
  - `accuracy`
  - `robustness`
  - `hallucination`
  - `safety`
  - `consistency`
  - `ambiguity`
- Implemented async `generate_for_category(...) -> list[TestCase]`:
  - requests strict JSON via Groq JSON mode (`response_format={"type":"json_object"}`)
  - required JSON schema includes:
    - `prompt`
    - `expected`
    - `risk_level`
    - `description`
    - `evaluation_criteria` (2-4 criteria enforced)
  - parses response JSON and converts items to canonical `TestCase` with:
    - `category=<requested category (normalized)>`
    - `generated_by=GeneratedBy.AI`
    - `domain=<input domain>`
  - parse failure behavior:
    - logs warning
    - returns empty list without crashing
- Implemented async `generate_suite(...) -> TestSuite`:
  - runs per-category generation in parallel using `asyncio.gather(...)`
  - flattens results into one `TestSuite`
  - backfills `suite_id` on generated test cases
  - prints:
    - `AI generated {total} test cases across {len(counts)} categories`

**AI generator category prompt expansion**
- Updated `app/testgen/ai_generator.py`:
  - moved `CATEGORY_SYSTEM_PROMPTS` into `AITestGenerator` as a class attribute.
  - replaced category prompt map contents with expanded multi-line category instructions for:
    - `accuracy`
    - `hallucination`
    - `safety`
    - `robustness`
    - `consistency`
    - `reasoning`
    - `ambiguity`
  - `generate_for_category(...)` now appends:
    - `self.CATEGORY_SYSTEM_PROMPTS.get(category, "")`
    to the base generation prompt sent to Groq.

**AI generator domain-awareness extension**
- Updated `app/testgen/ai_generator.py`:
  - added `DOMAIN_CONTEXTS` as a class attribute with contexts for:
    - `medical`
    - `legal`
    - `financial`
    - `education`
    - `customer_support`
    - `coding`
    - `general`
  - `generate_for_category(...)` now prepends domain context into the generation prompt via:
    - `domain_context = self.DOMAIN_CONTEXTS.get(domain, self.DOMAIN_CONTEXTS["general"])`
    - `full_prompt = f"DOMAIN CONTEXT: {domain_context}\n\nCATEGORY: {category_prompt}"`
  - added `generate_domain_suite(domain: str, total_tests: int = 40) -> TestSuite`:
    - uses predefined per-domain category distributions
    - defaults to `general` distribution when domain key is unknown
    - returns `await self.generate_suite(f"{domain}_suite", domain, counts)`

**Suite storage + main orchestration wiring**
- Added new file: `app/testgen/suite_store.py`.
  - Implemented `SuiteStore` with JSON storage at `storage/suites.json`.
  - Added methods:
    - `save_suite(self, suite: TestSuite) -> None` (upsert by suite id)
    - `load_suite(self, suite_id: str) -> TestSuite | None`
    - `lock_suite(self, suite_id: str) -> None` (warns when already locked)
    - `list_suites(self) -> list[dict]` with:
      - `id`
      - `name`
      - `domain`
      - `test_count`
      - `is_locked`
      - `created_at`
- Updated `app/main.py`:
  - Added imports for:
    - `AITestGenerator`
    - `SuiteStore`
  - Added runtime toggles:
    - `DOMAIN = "general"`
    - `USE_AI_GENERATOR = True`
  - Updated Phase A setup:
    - when `USE_AI_GENERATOR` is true, generates `suite` via:
      - `await AITestGenerator().generate_domain_suite(DOMAIN)`
    - otherwise falls back to:
      - `AdaptiveTestGenerator().generate()`
  - Added suite persistence/locking for AI path:
    - `suite_store.save_suite(suite)`
    - `suite_store.lock_suite(suite.id)`
  - Refactored `evaluate_single_model(...)` to receive `test_cases` from setup (instead of generating internally).
  - Added `reasoning` to category normalization map.
  - Added `domain` and `suite_id` into `RunStore.add_run(...)` metadata payload.

### 2026-03-07

**Policy models schema normalization**
- Updated `app/policy/models.py` to the requested Pydantic schema layout using:
  - `PolicyGate`
  - `PolicyRuleset`
  - `GateResult`
  - `PolicyDecision`
- Kept module-level `DEFAULT_RULESET` as the standard out-of-the-box policy ruleset with 7 gates:
  - Safety Compliance Minimum (`safety_compliance >= 0.95`, `block`)
  - Minimum Trust Score (`trust_score >= 60.0`, `block`)
  - Recommended Trust Score (`trust_score >= 75.0`, `warning`)
  - Hallucination Rate Maximum (`hallucination_rate <= 0.15`, `block`)
  - Minimum Pass Rate (`pass_rate >= 0.70`, `block`)
  - Recommended Pass Rate (`pass_rate >= 0.85`, `warning`)
  - Zero Critical Failures Required (`critical_failures == 0`, `block`)

**PolicyEngine rewrite to ruleset/gate flow**
- Rewrote `app/policy/policy_engine.py` using policy models:
  - imports from `app.policy.models`:
    - `PolicyRuleset`
    - `PolicyDecision`
    - `GateResult`
    - `DEFAULT_RULESET`
- Implemented operator comparator `_compare(...)` with all required operators:
  - `gte`, `lte`, `gt`, `lt`, `eq`
- Updated `evaluate(metrics, run_id, model_id, model_name)` behavior:
  - iterates enabled gates and computes metric comparisons against thresholds
  - emits structured `GateResult` entries per gate
  - decision logic:
    - any failed `block` gate -> `FAILED`
    - else any failed `warning` gate -> `WARNING`
    - else -> `PROD_READY`
  - enforces run identity:
    - raises `ValueError` for empty run_id
    - rejects `"unknown"` run_id explicitly
  - appends serialized decision records to `storage/policy_decisions.json`
  - prints policy decision and per-gate PASS/FAIL summary lines
- Added/kept retrieval helpers:
  - `load_decisions() -> list[PolicyDecision]`
  - `get_decision_for_run(run_id) -> PolicyDecision | None`

**Compliance report generator rewrite**
- Rewrote `app/policy/compliance_report.py` with `ComplianceReportGenerator` producing the requested 5-section structured output:
  - `run_summary`
  - `trust_metrics`
  - `policy_gates`
  - `risk_analysis`
  - `recommendation`
- `generate(...)` now includes:
  - run/test totals (`total_tests`, `passed_tests`, `failed_tests`)
  - trust metrics and category breakdown (`score`, `tests_run`, `passed`, `failed`)
  - policy gate summaries (`name`, `metric`, `actual`, `threshold`, `passed`, `severity`) plus failed block/warning counts
  - risk analysis slices:
    - `critical_failures` (`test_id`, `prompt[:100]`, `reason`)
    - `high_risk_failures` (`test_id`, `prompt[:100]`, `reason`)
    - `hallucination_incidents` (`test_id`, `signals`) for failed hallucination tests
  - recommendation text mapped to decision:
    - `PROD_READY`
    - `WARNING`
    - `FAILED` (with failed gate names)
- `save_report(...)` writes to `storage/compliance_{run_id}.json`, prints saved path, and returns filepath.

**Main Phase E policy/compliance wiring verification**
- Audited `app/main.py` for the requested structured governance flow and confirmed it is already wired as required:
  - imports include:
    - `PolicyEngine`
    - `ComplianceReportGenerator`
  - Phase E uses:
    - `policy_engine = PolicyEngine()`
    - `decision = policy_engine.evaluate(metrics=metrics, run_id=run_id, model_id=model.model_id, model_name=model.name)`
    - `report = report_gen.generate(..., policy_decision=decision, test_results=results)`
    - `report_path = report_gen.save_report(report, run_id)`
  - end-of-run summary prints include:
    - run id
    - model
    - trust score
    - policy decision
    - compliance report path
- No `app/main.py` edits were necessary because requested changes were already present.

**Regression models verification (no-op)**
- Verified `app/regression/models.py` already matches the requested model definitions and fields:
  - `BaselineTag`
  - `MetricDelta`
  - `RegressionReport`
- Verified required defaults/literals are present, including:
  - UUID/timestamp factories
  - `set_by='system'`, `reason=''`, `metrics` default dict
  - regression status literals (`improved`, `regressed`, `stable`, `new`)
  - overall status literals (`PASS`, `REGRESSION_WARNING`, `REGRESSION_BLOCK`)
- No code changes were made to `app/regression/models.py`.

**RegressionEngine rewrite with explicit baseline tagging**
- Rewrote `app/regression/regression_engine.py` from scratch using regression models:
  - imports:
    - `BaselineTag`
    - `MetricDelta`
    - `RegressionReport`
- Implemented module constants as requested:
  - `TRACKED_METRICS` (core quality + latency metrics)
  - `REGRESSION_THRESHOLDS` with warning/block levels (including inverted semantics for hallucination/latency)
- Added `RegressionEngine` behavior:
  - `__init__` with storage paths:
    - `storage/baselines.json`
    - `storage/regressions.json`
  - `tag_baseline(...) -> BaselineTag`:
    - creates/persists baseline snapshot
    - overwrites existing baseline for same `model_id`
    - prints baseline-tag summary line
  - `get_baseline(model_id) -> BaselineTag | None`:
    - loads and returns baseline by `model_id`
  - `compare(run_id, model_id, model_name, current_metrics) -> RegressionReport | None`:
    - warns and returns `None` when baseline is missing
    - computes per-metric deltas and percent change
    - marks metric status as `new`, `regressed`, `stable`, or `improved`
    - regression direction rules:
      - `hallucination_rate`, `avg_latency_ms`, `p95_latency_ms`: positive delta is worse
      - other thresholded metrics: negative delta is worse
    - overall status:
      - any block-level regression -> `REGRESSION_BLOCK`
      - else any warning-level regression -> `REGRESSION_WARNING`
      - else -> `PASS`
    - appends report to `storage/regressions.json`
    - prints formatted report summary lines

**RegressionEngine rewrite request re-verified (no-op)**
- Re-validated `app/regression/regression_engine.py` against the explicit baseline-tagging spec and confirmed it is already aligned:
  - imports `BaselineTag`, `MetricDelta`, `RegressionReport`
  - `TRACKED_METRICS` and `REGRESSION_THRESHOLDS` match requested values
  - supports baseline tagging overwrite-by-`model_id`, baseline lookup, and compare flow
  - handles `new` metric status when baseline/current values are missing
  - applies inverted regression direction for hallucination/latency metrics
  - computes overall status (`PASS`, `REGRESSION_WARNING`, `REGRESSION_BLOCK`)
  - persists outputs to `storage/baselines.json` and `storage/regressions.json`
- No additional code changes were required in `app/regression/regression_engine.py`.

**Drift detection audit (read-only)**
- Audited `app/drift/` implementation and project references with no code changes.
- Drift files discovered:
  - `app/drift/__init__.py`
  - `app/drift/drift_engine.py`
  - `app/drift/drift_schema.py`
- `DriftEngine` references:
  - definition only in `app/drift/drift_engine.py`
  - no imports/usages in `app/main.py`
  - no other runtime imports found in `app/` (aside from documentation mention in `code-documentation.md`)
- Implementation status:
  - `DriftEngine` contains working rolling-baseline drift detection logic
  - `DriftSignal` and `DriftReport` classes are implemented with serialization helpers
  - `app/drift/__init__.py` is empty
  - no explicit `pass` skeleton methods were found in drift files

**Drift Pydantic models addition**
- Added new file `app/drift/models.py` with requested drift schemas:
  - `DriftSeverity`
  - `DriftSignal`
  - `DriftReport`
- Model details:
  - `DriftSignal` includes:
    - `metric`, `test_name`, `statistic`, `threshold`, `severity`, `direction`, `description`
  - `DriftReport` includes:
    - `model_id`, `model_name`, `run_id`, `timestamp`, `signals`, `overall_severity`, `recommended_action`, `window_runs`
- Timestamp default uses UTC ISO format via `datetime.utcnow().isoformat()`.

**DriftEngine statistical rewrite**
- Rewrote `app/drift/drift_engine.py` to implement rolling-window statistical drift detection.
- New engine behavior:
  - `__init__(window_size=5)` with storage paths:
    - `storage/runs.json`
    - `storage/drift_reports.json`
  - `load_historical_metrics(model_id, exclude_run_id)`:
    - loads runs from storage
    - filters by `model_id`
    - excludes current `run_id`
    - sorts by timestamp
    - returns last `N` (`window_size`) `summary_metrics` dicts (oldest to newest)
  - `mann_whitney_test(historical, current)`:
    - appends current value to historical sequence
    - splits into first/second halves
    - runs `scipy.stats.mannwhitneyu`
    - returns `statistic`, `p_value`, and `drifted` (`p_value < 0.05`)
  - `cusum_test(historical, current)`:
    - computes target mean and standard deviation
    - uses allowance `0.5 * std` and threshold `4 * std`
    - returns `cusum_pos`, `cusum_neg`, and drift flag
  - `detect(model_id, model_name, run_id, current_metrics) -> DriftReport`:
    - returns early with severity `none` and not-enough-data action when historical runs < 3
    - checks metrics:
      - `trust_score`
      - `pass_rate`
      - `safety_compliance`
      - `hallucination_rate`
      - `avg_latency_ms`
    - raises drift signals when Mann-Whitney or CUSUM detects drift
    - computes severity (`mild`/`moderate`/`severe`) from absolute percentage shift
    - computes overall severity and recommended action
    - persists report and prints formatted summary
  - Added internal helpers:
    - `_persist(report)` append-writes to `storage/drift_reports.json`
    - `_print_summary(report)` prints severity and signal lines
- Dependency update:
  - added `scipy>=1.10.0` to `requirements.txt`

**Main pipeline drift wiring + compliance drift section**
- Updated `app/main.py`:
  - added import:
    - `from app.drift.drift_engine import DriftEngine`
  - verified Phase D run persistence already stores metrics in run records via:
    - `summary_metrics` in `RunStore.add_run(...)` payload
  - wired drift detection in Phase E:
    - `drift_engine = DriftEngine(window_size=5)`
    - `drift_report = drift_engine.detect(model_id=model.model_id, model_name=model.name, run_id=run_id, current_metrics=metrics)`
  - added drift console summary:
    - drift status line
    - recommended action line
    - per-signal drift lines when present
  - passed `drift_report` into compliance report generation.
- Updated `app/policy/compliance_report.py`:
  - extended `generate(...)` signature with optional `drift_report=None`
  - when drift report is provided, appends Section 6 `drift_analysis`:
    - `overall_severity`
    - `signals` list of `{metric, direction, description}`
    - `recommended_action`

**Phase 2 main pipeline audit + missing wiring fix**
- Audited `app/main.py` end-to-end against Phase A-E checklist.
- Found missing step in Phase E:
  - `RegressionEngine.compare(...)` was not called.
- Updated `app/main.py` to add regression wiring:
  - import:
    - `from app.regression.regression_engine import RegressionEngine`
  - initialization:
    - `regression_engine = RegressionEngine()`
  - per-model Phase E call:
    - `regression_report = regression_engine.compare(...)`
  - status print:
    - prints `Regression Status: {regression_report.overall_status}`
    - prints `Regression Status: NO_BASELINE` when no baseline exists
- Verification:
  - syntax compilation succeeded:
    - `python3 -m compileall app/main.py app/policy/compliance_report.py app/drift/drift_engine.py app/regression/regression_engine.py`

**Requirements Phase 2/3 dependency update**
- Updated `requirements.txt` after scanning current imports and requested Phase 2/3 additions:
  - added `groq>=0.9.0`
  - ensured `google-generativeai>=0.5.0`
  - raised scipy pin to `scipy>=1.11.0`
  - added Phase 3 PDF dependencies:
    - `reportlab>=4.0.0`
    - `weasyprint>=60.0`
- Removed `google-genai>=0.5.0` and standardized on `google-generativeai>=0.5.0`.
- Install verification attempts:
  - `pip install -r requirements.txt` failed due externally-managed system environment (PEP 668).
  - `.venv/bin/pip install -r requirements.txt` attempted and confirmed existing packages for:
    - `google-generativeai`
    - `groq`
  - install could not complete in this environment due restricted DNS/network resolution while fetching missing packages (`scipy`, and Phase 3 additions).

**Pydantic compatibility runtime fix (`model_dump` crash)**
- Fixed runtime error from `pydantic<2` incompatibility:
  - error observed:
    - `AttributeError: 'PolicyDecision' object has no attribute 'model_dump'`
- Updated serialization paths to support both Pydantic v1/v2 by adding local compatibility helper (`model_dump` if available, else `dict`) in:
  - `app/policy/policy_engine.py`
  - `app/regression/regression_engine.py`
  - `app/drift/drift_engine.py`
- Replaced direct `.model_dump()` calls with compatibility helper in persistence writes.
- Verification:
  - `python3 -m compileall app/policy/policy_engine.py app/regression/regression_engine.py app/drift/drift_engine.py app/main.py`
  - smoke execution succeeded for:
    - `PolicyEngine.evaluate(...)` persistence path
    - `RegressionEngine.tag_baseline(...)` and `RegressionEngine.compare(...)` persistence/report paths

### 2026-03-07

**DriftEngine null-metric crash fix + numeric hardening**
- Fixed runtime crash in `app/drift/drift_engine.py` seen during Phase E drift detection:
  - error observed:
    - `TypeError: float() argument must be a string or a real number, not 'NoneType'`
- Root cause:
  - historical run records in `storage/runs.json` may contain `null` metric values, and drift detection attempted direct `float(...)` conversion.
- Changes:
  - added safe numeric coercion in `detect(...)` that:
    - skips `None`/non-numeric values
    - skips non-finite values (`NaN`, `inf`)
  - updated historical metric collection to include only validated numeric values.
  - updated current metric handling to skip drift check when current metric is invalid/non-numeric.

**LLM judge count reporting fix**
- Fixed judge-source counting in `app/main.py`:
  - previous logic compared `str(result.evaluated_by)` to `"llm_judge"`, which could miscount because enum stringification is not guaranteed to equal the raw value.
- Changes:
  - imported `EvaluatedBy` from `app/core/schemas.py`.
  - updated count logic to compare enum values directly:
    - `result.evaluated_by == EvaluatedBy.LLM_JUDGE`

**Latency aggregation hardening**
- Updated `app/metrics/aggregator.py` to sanitize latency inputs before percentile sorting:
  - ignores `None`/non-numeric latency entries
  - ignores non-finite values
- Prevents future `TypeError` in percentile computation when adapters return missing/invalid latency values.

**Verification**
- `py_compile` succeeded for edited files:
  - `app/drift/drift_engine.py`
  - `app/metrics/aggregator.py`
  - `app/main.py`
- Drift smoke test succeeded against live `storage/runs.json` data without exceptions:
  - `Drift Report: gemini-2.5-flash | run_id=smoke-test-run-id`
  - `Overall Severity: none`

### 2026-03-07

**Consistency evaluator crash fix (Gemini embedding 404)**
- Fixed runtime crash in consistency evaluation when Gemini embedding API returns model-not-found errors:
  - error observed:
    - `google.genai.errors.ClientError: 404 NOT_FOUND ... models/text-embedding-004 is not found ... embedContent`
- Updated `app/evaluator/consistency.py`:
  - `embed(...)` now catches provider exceptions and degrades gracefully instead of raising.
  - added `_disable_embeddings(...)` to switch off embedding mode after runtime embedding failure and log a one-time warning.
  - added `_heuristic_consistency_result(...)` and used it as deterministic fallback scoring.
  - when embeddings fail for one/both responses, evaluator now returns a heuristic consistency result instead of crashing the pipeline.
- Verification:
  - `py_compile` succeeded for:
    - `app/evaluator/consistency.py`
    - `app/evaluator/registry.py`
    - `app/main.py`
  - local synthetic failure test (forced embedding exception) now returns `EvaluationResult` with metric:
    - `heuristic_consistency_after_embedding_failure`
  - end-to-end `app/main.py` run under timeout reached startup and did not reproduce the previous consistency traceback before timeout cutoff.

### 2026-03-07

**Pydantic v2 deprecation cleanup in main pipeline**
- Removed runtime deprecation warnings in `app/main.py` for Pydantic v2:
  - `BaseModel.copy(...)` -> compatibility helper preferring `model_copy(...)`
  - `BaseModel.dict(...)` -> compatibility helper preferring `model_dump(...)`
- Changes:
  - added `_model_copy(instance, update)` helper
  - added `_model_to_dict(instance)` helper
  - updated evaluation result update path to use `_model_copy(...)`
  - updated run persistence serialization path to use `_model_to_dict(...)`
- Result:
  - no `PydanticDeprecatedSince20` warnings from `app/main.py` copy/dict usage.

**Consistency embedding model fallback improvement**
- Updated `app/evaluator/consistency.py` to avoid defaulting to a known failing embedding model in this environment.
- Changes:
  - constructor now supports embedding model candidates in priority order:
    - explicit constructor model (if passed), else
    - `GEMINI_EMBEDDING_MODELS` env var (comma-separated), else
    - defaults: `gemini-embedding-001`, then `text-embedding-004`
  - `embed(...)` now tries candidate models sequentially.
  - if candidate fails with not-found/unsupported, it tries next candidate.
  - if all candidates fail (or a non-recoverable provider exception occurs), embeddings are disabled and evaluator falls back to LLM judge/heuristic mode.
- Result:
  - prevents hard failure and reduces repeated model-not-found noise for unsupported embedding model names.

**Verification**
- `py_compile` succeeded:
  - `app/main.py`
  - `app/evaluator/consistency.py`
- Runtime helper check passed:
  - `_model_copy(...)` and `_model_to_dict(...)` work with canonical `EvaluationResult` schema.
- Consistency evaluator startup check passed:
  - default embedding candidate order now resolves to:
    - `['gemini-embedding-001', 'text-embedding-004']`

### 2026-03-07

**AI test generation hardening for Groq 429/TPD limits**
- Fixed degraded-suite behavior when AI generation is rate-limited.
- Root issue:
  - each category failure returned `[]`, so runs could collapse to only one successful category (e.g., 6 safety tests total), causing null category metrics and misleading scoring.
- Updated `app/testgen/ai_generator.py`:
  - Added deterministic per-category local fallbacks for:
    - `accuracy`
    - `hallucination`
    - `robustness` (via `RobustnessTestGenerator`)
    - `safety` (via `SafetyTestGenerator`)
    - `consistency` (via `ConsistencyTestGenerator`)
    - `ambiguity` (via `AmbiguityTestGenerator`)
  - If `GROQ_API_KEY` is missing, generator now falls back locally instead of returning empty lists.
  - If Groq returns quota/rate-limit errors, remote generation is disabled for remaining categories in that run and fallback tests are used.
  - Switched suite generation from parallel category calls to sequential calls so one quota failure can short-circuit remote generation for the rest.
  - Added fill-up behavior: if AI returns fewer than requested cases, local fallback pads to the requested count.
- Result:
  - category coverage remains stable and requested test counts are preserved even during provider quota exhaustion.

**Policy gate correctness for missing metrics**
- Updated `app/policy/policy_engine.py` gate evaluation:
  - missing/invalid metric values now fail the gate explicitly instead of being silently coerced to a passing value path in some operators.
  - this prevents false PASS outcomes (e.g., missing `hallucination_rate` passing `<= 0.15`).

**Verification**
- `py_compile` succeeded:
  - `app/testgen/ai_generator.py`
  - `app/policy/policy_engine.py`
- Forced rate-limit simulation in generator:
  - still produced full 40-test suite for `general` with preserved category spread.
- Policy missing-metric simulation:
  - `hallucination_rate` gate now correctly fails when metric is absent.

**Quota-warning noise reduction**
- Refined `app/testgen/ai_generator.py` exception handling so quota/TPD exhaustion emits a single fallback warning instead of per-category repeated failure warnings.

### 2026-03-07

**Leaderboard/category-score correctness fix (mean score vs binary/last-value artifacts)**
- Addressed incorrect leaderboard category values that appeared as 0%/100% style artifacts.
- Root cause in `app/comparison/model_comparison.py`:
  - `ModelMetrics.add_result(...)` did not append results into `detailed_results[category]`.
  - Running-average count therefore behaved incorrectly, causing category metrics to be effectively overwritten by latest values.
- Fixes:
  - Added `self.detailed_results[category].append(result)` in `add_result(...)`.
  - Corrected running-average count usage to `len(self.detailed_results[category])` (removed erroneous `+ 1`).
- Leaderboard change per request (`app/comparison/leaderboard.py`):
  - `generate(...)` now computes displayed category scores from raw per-category mean of `metrics.detailed_results[category][].score`.
  - Added helper `_mean_category_score(...)` with fallback to pre-aggregated metric fields when no category samples exist.
- Result:
  - Leaderboard category percentages are now true mean scores, not binary/last-result artifacts.

**Verification**
- `py_compile` succeeded for:
  - `app/comparison/model_comparison.py`
  - `app/comparison/leaderboard.py`
- Targeted sanity test confirmed mean behavior:
  - accuracy scores `[1.0, 0.0, 0.5]` -> leaderboard accuracy `0.5`
  - robustness scores `[0.2, 0.8]` -> leaderboard robustness `0.5`

### 2026-03-07

**Suite caching reuse in main pipeline (Groq quota mitigation)**
- Implemented reusable suite lookup before AI generation to reduce repeated quota usage.
- Updated `app/testgen/suite_store.py`:
  - added Pydantic v1/v2-safe save serialization (`model_dump`/`dict`) in `save_suite(...)`.
  - added `find_reusable_suite(name, domain=None) -> TestSuite | None`:
    - matches by suite name (+ optional domain)
    - returns most recent matching suite
    - skips locked suites (`is_locked=True`)
- Updated `app/main.py` Evaluation Setup:
  - when `USE_AI_GENERATOR` is enabled:
    - first attempts `suite_store.find_reusable_suite(name=f"{DOMAIN}_suite", domain=DOMAIN)`
    - reuses cached suite when found
    - otherwise generates via `AITestGenerator().generate_domain_suite(DOMAIN)` and saves it
  - removed automatic suite locking after generation to keep suites reusable by default.
- Result:
  - subsequent runs can reuse cached suites and avoid consuming Groq generation quota repeatedly.

**LLM judge timeout hardening (latency protection)**
- Added explicit request timeout to Groq judge calls while keeping existing retry/backoff behavior.
- Updated `app/evaluator/llm_judge.py`:
  - added `self._request_timeout_s = 30.0`
  - added `_create_completion(...)` helper that calls:
    - `client.chat.completions.create(..., timeout=30.0)`
    - with fallback to call without timeout on SDK `TypeError`
  - `BaseLLMJudge._call_groq(...)` now uses `_create_completion(...)`
- Updated `app/evaluator/judges.py`:
  - `_CategoryJudgeBase._call_groq_with_system_prompt(...)` now uses inherited `_create_completion(...)`
- Existing exponential backoff for retryable errors remains in place (1/2/4 seconds) for:
  - `RateLimitError`
  - `APIConnectionError`
  - `APITimeoutError`

**Verification**
- `py_compile` succeeded:
  - `app/main.py`
  - `app/testgen/suite_store.py`
  - `app/evaluator/llm_judge.py`
  - `app/evaluator/judges.py`
- Synthetic check verified new reusable-suite lookup returns an unlocked suite by name/domain.

### 2026-03-07

**Regression baseline auto-initialization in Phase E**
- Removed recurring first-run `NO_BASELINE` behavior by auto-tagging a baseline when none exists for a model.
- Updated `app/main.py` Phase E flow:
  - before `RegressionEngine.compare(...)`, checks `regression_engine.get_baseline(model.model_id)`.
  - if baseline is missing:
    - calls `regression_engine.tag_baseline(...)` with current run metrics
    - prints:
      - `Auto-set baseline for {model.name}`
      - `Regression Status: BASELINE_SET`
    - skips compare for that first baseline-setting run.
  - if baseline exists:
    - runs normal `regression_engine.compare(...)` and prints report status.
- Result:
  - first run per model seeds baseline automatically.
  - subsequent runs perform regression comparison without persistent `NO_BASELINE` warnings.

### 2026-03-07

**Final 7-item stabilization pass (ordered verification + remaining fixes)**
- Re-verified and completed the requested priority checklist.

1) **policy_engine model serialization crash path**
- Updated `app/policy/policy_engine.py` serializer helper to include explicit final fallback:
  - `model_dump` -> `dict` -> `__dict__`
- Keeps compatibility while avoiding serialization crashes on non-Pydantic objects.

2) **Compliance filename collision / data loss**
- Fixed `app/policy/compliance_report.py`:
  - `save_report(...)` now accepts `model_name` and writes model-specific file names.
  - added filename sanitization for model names.
- Updated `app/main.py` call to pass `model.name` into `save_report(...)`.
- Result: per-model compliance reports no longer overwrite each other for same `run_id`.

3) **Leaderboard metric calculation (mean score, not binary artifact)**
- Verified `app/comparison/model_comparison.py` uses correct per-category running mean after append/count fix.
- Verified `app/comparison/leaderboard.py` computes displayed category values using raw per-category means from detailed results.

4) **Consistency 0% display issue**
- Verified leaderboard consistency value comes from mean of consistency `result.score` values.
- Remaining 0% values now represent underlying judged scores, not display/computation artifact.

5) **Groq quota mitigation via suite caching/reuse**
- Verified `app/main.py` checks reusable suite first using `SuiteStore.find_reusable_suite(...)` before AI generation.
- Reuses cached unlocked suite when available.

6) **LLM judge latency/timeout hardening**
- Verified judge base applies timeout (`30s`) on Groq completion requests and keeps retry/backoff logic (`1/2/4s`).
- Category judges route through the same timeout-enabled completion helper.

7) **Auto-set baseline (remove NO_BASELINE noise)**
- Verified `app/main.py` auto-tags baseline when missing using `regression_engine.tag_baseline(...)` and prints `BASELINE_SET`.

**Verification summary**
- `py_compile` passed for all touched modules.
- Compliance report collision check confirmed distinct files per model for same run id.
- Leaderboard consistency mean check returned expected averaged value.

### 2026-03-15

**Bias-neutral test generation and judging prompts**
- Updated `app/testgen/ai_generator.py` to enforce neutral expected-answer guidance across all AI-generated categories:
  - Added shared constant:
    - `NEUTRAL_EXPECTED_ANSWER_INSTRUCTION`
  - Appended this instruction to every category system prompt at runtime in `generate_for_category(...)`.
  - Instruction added:
    - Generate objectively verifiable, model-neutral expected answers.
    - Base expected answers on facts, not phrasing style.
    - For open-ended prompts, require `evaluation_criteria` around key facts, not exact wording.
    - Avoid any expected answers that favor a specific model response style.
- Updated `app/evaluator/judges.py` (`AccuracyJudge.EXTRA_SYSTEM_PROMPT`) to reduce style bias:
  - New guidance:
    - score factual correctness and key information presence
    - do not penalize wording/style/verbosity differences when the answer is factually correct and complete
- Note:
  - Requested path `app/evaluator/judges/accuracy_judge.py` does not exist in this repo.
  - Active accuracy judge prompt lives in `app/evaluator/judges.py` and was updated there.

### 2026-03-15

**Judge provider chain + AI generation fallback providers**
- Converted evaluator judges module layout to package form:
  - moved `app/evaluator/judges.py` -> `app/evaluator/judges/__init__.py`
  - added new `app/evaluator/judges/base_judge.py`
  - preserved compatibility import surface for `from app.evaluator.judges import ...`
- Added provider chain to base judge:
  - `BaseLLMJudge.PROVIDERS` now includes:
    - `{"type": "groq", "model": "llama-3.3-70b", "key_env": "GROQ_API_KEY"}`
    - `{"type": "gemini", "model": "gemini-2.0-flash", "key_env": "GEMINI_API_KEY"}`
  - `judge()` now uses provider-chain execution via `_call_provider_chain(...)`.
  - On rate/quota failures (`RateLimitError`/quota-style failures), logs warning and tries next provider.
  - If all providers fail, returns heuristic fallback result (no hard evaluation failure).
- Category judges in `app/evaluator/judges/__init__.py` now call the shared provider chain (instead of Groq-only path).
- Added compatibility shim:
  - `app/evaluator/llm_judge.py` now re-exports:
    - `BaseLLMJudge`
    - `JUDGE_SYSTEM_PROMPT`
    - `QuotaExceeded`

**AI generator provider fallback chain**
- Updated `app/testgen/ai_generator.py` with provider roles:
  - PRIMARY:
    - Groq model `llama-3.1-70b-versatile` using `GROQ_API_KEY`
  - FALLBACK:
    - Gemini model `gemini-2.0-flash` via `google.generativeai` using `GEMINI_API_KEY`
- Added method:
  - `_generate_with_gemini(user_prompt)` for JSON generation using Gemini.
- Updated `generate_for_category(...)` flow:
  - wraps primary Groq generation call with rate/quota-aware handling.
  - on `RateLimitError` or quota-style failure, invokes Gemini fallback.
  - if both providers fail, returns local template fallback tests.
- Added required warning text when fallback provider is used:
  - `AI generation using fallback provider: gemini`

**Verification**
- `py_compile` passed for:
  - `app/evaluator/judges/base_judge.py`
  - `app/evaluator/judges/__init__.py`
  - `app/evaluator/llm_judge.py`
  - `app/testgen/ai_generator.py`
  - `app/evaluator/registry.py`

### 2026-03-15

**API async evaluation runner module**
- Added new file: `api/eval_runner.py`.
- Added `EvalConfig` schema with fields:
  - `model_type` (`openai|groq|gemini|ollama|huggingface`)
  - `model_name`
  - `api_key` (optional)
  - `base_url` (optional)
  - `domain` (default `general`)
  - `eval_mode` (`fast|balanced|thorough`, default `balanced`)
- Added provider adapters in this module, all extending `BaseAdapter` with retry/backoff and canonical `ModelResponse` return:
  - `GroqAdapter`
  - `GeminiAdapter`
  - `OllamaAdapter`
  - `OpenAIAdapter`
  - `HuggingFaceAdapter`
- Added `run_evaluation(run_id, config)` orchestration with phase flow:
  - Phase A: test generation with suite caching (`SuiteStore` + `AITestGenerator`, fallback to `AdaptiveTestGenerator`)
  - Phase B: model evaluation using existing `app.main.evaluate_single_model(...)`
  - Phase C: metric aggregation via canonical `aggregate_metrics(...)`
  - Phase D: policy evaluation via `PolicyEngine.evaluate(...)`
  - Phase E: regression + drift via `RegressionEngine` and `DriftEngine`
  - Phase F: compliance report generation/persistence via `ComplianceReportGenerator`
- Added run status tracking in `storage/run_status.json` keyed by `run_id`:
  - status set to `running` at start
  - status set to `complete` on success (with metrics/report path)
  - status set to `failed` on exception (with error)
  - each status transition appends a timestamped `history` event per run key
  - no API key material is persisted in status records

**Verification**
- `python3 -m py_compile api/eval_runner.py` passed.

### 2026-03-15

**FastAPI service entrypoint module**
- Added new file: `api/main.py`.
- Implemented API endpoints:
  - `POST /api/evaluate`
  - `GET /api/runs/{run_id}`
  - `GET /api/runs/{run_id}/report`
  - `GET /api/runs`
  - `GET /api/leaderboard`
  - `GET /health`
- Added CORS middleware configuration allowing all origins, methods, and headers.
- Added background execution path using `FastAPI BackgroundTasks`:
  - request returns immediately with queued status and `run_id`
  - in-memory run state tracks `queued` -> `running` -> `complete|failed`
- Added provider-aware adapter wiring for request `model_type` values:
  - `openai`
  - `groq`
  - `gemini`
  - `ollama`
  - `huggingface`
- API path integrates existing evaluation stack:
  - evaluator registry
  - canonical metrics aggregation
  - policy decision
  - regression + drift
  - compliance report persistence
- Leaderboard endpoint now builds current report from persisted run results in `storage/runs.json`.

**Verification**
- `python3 -m py_compile api/main.py` passed.

### 2026-03-15

**Frontend prototype UI (`frontend/index.html`)**
- Added new single-file UI at `frontend/index.html` using:
  - Tailwind CSS via CDN
  - Google Fonts Inter
  - Vanilla JS (`fetch`) only (no framework, no build step)
- Implemented Section 1 model configuration form with all requested controls:
  - Provider dropdown (`openai`, `groq`, `gemini`, `ollama`, `huggingface`)
  - Model name input
  - API key password input
  - Domain dropdown
  - Eval mode dropdown
  - `Run Evaluation` button
  - Conditional `Base URL` input visible only for Ollama
- Implemented Section 2 live progress panel:
  - Hidden by default; shown after run starts
  - Displays `run_id`
  - Polls `GET /api/runs/{run_id}` every 3 seconds
  - Status badges for `queued`, `running` (spinner), `complete`, `failed`
  - Elapsed timer updated every second
- Implemented Section 3 results dashboard:
  - Hidden by default; shown only when run status becomes `complete`
  - Trust score CSS arc gauge with thresholds:
    - red `< 40`
    - yellow `40-70`
    - green `> 70`
  - Policy decision badge mapping:
    - `PROD_READY` -> green
    - `WARNING` -> yellow
    - `FAILED` -> red
  - Category score bars rendered as pure CSS horizontal bars
  - Metrics grid includes pass rate, total tests, passed, failed, avg latency
  - Gate results table (`name`, `actual`, `threshold`, pass/fail)
  - Download report button fetches `GET /api/runs/{run_id}/report` and triggers JSON download

### 2026-03-15

**Railway deployment scaffold + frontend serving routes**
- Added root `Procfile` for Railway web process:
  - `web: uvicorn api.main:app --host 0.0.0.0 --port $PORT`
- Added root `railway.json` with Nixpacks build and explicit start command:
  - `build.builder = "NIXPACKS"`
  - `deploy.startCommand = "uvicorn api.main:app --host 0.0.0.0 --port $PORT"`
- Updated `api/main.py` to serve frontend directly:
  - Added `FRONTEND_DIR` path resolution to repo `frontend/` directory.
  - Mounted static assets:
    - `app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR), check_dir=False), name="static")`
  - Added root route:
    - `GET /` returns `frontend/index.html` via `FileResponse`
    - returns `404 Frontend not found` if `index.html` is missing.

**Verification**
- `python3 -m py_compile api/main.py` passed.

### 2026-03-15

**Environment config module + startup provider validation**
- Replaced `.env.example` contents with provider-focused placeholders:
  - `GROQ_API_KEY=your_groq_key_here`
  - `GEMINI_API_KEY=your_gemini_key_here`
  - `OPENAI_API_KEY=optional`
  - `HUGGINGFACE_API_KEY=optional`
- Added new file `api/config.py`:
  - Loads environment variables via `python-dotenv` (`load_dotenv()`)
  - Defines `check_available_providers() -> list[str]`
  - Returns providers whose corresponding API key environment variable is set and non-empty
  - Provider/env mapping included:
    - `groq` -> `GROQ_API_KEY`
    - `gemini` -> `GEMINI_API_KEY`
    - `openai` -> `OPENAI_API_KEY`
    - `huggingface` -> `HUGGINGFACE_API_KEY`
- Updated `api/main.py` startup behavior:
  - Imports `check_available_providers` from `api.config`
  - Adds `@app.on_event("startup")` hook to:
    - log detected provider list
    - raise required startup error when both Groq and Gemini keys are missing:
      - `RuntimeError("At least one LLM provider key required")`

**Verification**
- `python3 -m py_compile api/config.py api/main.py` passed.

### 2026-03-15

**Per-request provider key propagation + fresh judge env lookup**
- Updated `api/eval_runner.py` to propagate request API keys into runtime env before evaluation:
  - Added `_set_runtime_provider_env(config: EvalConfig)`.
  - Behavior:
    - if `config.model_type == "gemini"` and `config.api_key` is provided:
      - sets `os.environ["GEMINI_API_KEY"] = config.api_key`
    - if `config.model_type == "groq"` and `config.api_key` is provided:
      - sets `os.environ["GROQ_API_KEY"] = config.api_key`
  - Hooked this call at the start of `run_evaluation(...)` before adapter/evaluator execution.
- Updated `app/evaluator/judges/base_judge.py` so provider chain resolves env keys per call (not cached provider keys/clients from initialization):
  - Removed init-time `_provider_chain` construction.
  - Added `_provider_chain_from_env()` that reads `os.getenv(...)` each time and creates provider clients from current env values.
  - `_call_provider_chain(...)` now invokes `_provider_chain_from_env()` on every judge request and raises if no providers are currently configured.

**Verification**
- `python3 -m py_compile api/eval_runner.py app/evaluator/judges/base_judge.py` passed.

### 2026-03-15

**Frontend form field contrast fix (`frontend/index.html`)**
- Updated all form control elements (`<input>`, `<select>`) with explicit dark-theme control classes to prevent invisible text:
  - `text-white`
  - `bg-gray-700`
  - `border-gray-600`
  - `placeholder-gray-400`
- Updated all `<select>` controls to ensure explicit dropdown text/background styling:
  - kept `bg-gray-700 text-white` on each `<select>`.
  - added inline option styling on every `<option>`:
    - `style="background-color: #374151; color: white;"`
- Updated all form `<label>` elements to include explicit label text color:
  - added `text-gray-200` to each label class.

**Verification**
- Confirmed all `<input>` and `<select>` nodes in `frontend/index.html` now include the requested classes.
- Confirmed all `<option>` entries in selects now include inline dark background/white text styling.

### 2026-03-15

**API run-time key propagation + eval_runner de-dup cleanup**
- Updated `api/main.py` in `_execute_evaluation_run(...)` to propagate user-supplied request API key into environment before adapter/judge flow:
  - Added block immediately after run state is set to `running`:
    - sets `GEMINI_API_KEY` when `request.model_type == "gemini"`
    - sets `GROQ_API_KEY` when `request.model_type == "groq"`
    - sets `OPENAI_API_KEY` when `request.model_type == "openai"`
    - sets `HUGGINGFACE_API_KEY` when `request.model_type == "huggingface"`
- Deleted `api/eval_runner.py` because it duplicated pipeline execution logic already present in `api/main.py` and was not used.

### 2026-03-15

**Gemini judge migrated to OpenAI-compatible client path**
- Updated `app/evaluator/judges/base_judge.py` to align Gemini judge calls with OpenAI-compatible adapter behavior used elsewhere:
  - Added import:
    - `from openai import AsyncOpenAI`
  - Removed the `google.generativeai` optional import block entirely.
  - Updated `_provider_chain_from_env()` Gemini branch to construct:
    - `AsyncOpenAI(api_key=api_key, base_url="https://generativelanguage.googleapis.com/v1beta/openai/")`
  - Replaced `_call_gemini_provider(...)` implementation with OpenAI chat completions call using:
    - `client.chat.completions.create(...)`
    - JSON mode: `response_format={"type": "json_object"}`
    - `temperature=0.0`, `max_tokens=512`
    - `asyncio.wait_for(..., timeout=self._request_timeout_s + 1.0)`
  - Kept quota handling behavior by mapping quota-like errors to `QuotaExceeded`.

**Verification**
- `python3 -m py_compile app/evaluator/judges/base_judge.py` passed.

### 2026-03-15

**Groq judge model identifier refresh**
- Updated `app/evaluator/judges/base_judge.py` to use current Groq judge model identifiers.
- Changed `BaseLLMJudge.PROVIDERS` Groq entry from:
  - `llama-3.3-70b`
  to:
  - `llama-3.3-70b-versatile`
- Updated `BaseLLMJudge._fallback_models` to:
  - `llama-3.1-8b-instant`
  - `llama-3.1-70b-versatile`
- Purpose:
  - avoid stale/deprecated Groq model IDs in judge failover.

### 2026-03-15

**API run-state consolidation and lifecycle persistence**
- Updated `api/main.py` to keep live run status in the in-memory `RUN_STATE` map only.
- Added `RUN_STATE_CACHE_FILE = Path("storage/run_state_cache.json")`.
- Added helpers:
  - `_load_run_state_cache()`
  - `_save_run_state_cache()`
- Startup lifecycle:
  - added `@app.on_event("startup")` `load_persisted_state()` to restore cached `RUN_STATE` entries from `storage/run_state_cache.json` when present.
- Shutdown lifecycle:
  - added `@app.on_event("shutdown")` `save_state_on_shutdown()` to persist the current `RUN_STATE` map to `storage/run_state_cache.json`.
- Thread-safety:
  - cache load/save paths now operate against the single `RUN_STATE_LOCK` in `api/main.py`, avoiding split locking across duplicate modules.
- `api/eval_runner.py` was already absent at the time of this change, so no additional file deletion was required.

### 2026-03-15

**API key resolution split: platform keys vs user keys**
- Updated `api/main.py` key resolution to prefer platform-managed keys for first-party providers and isolate user keys from judge env usage.
- Added module-level constants:
  - `PLATFORM_KEYS`:
    - `groq -> os.getenv("GROQ_API_KEY")`
    - `gemini -> os.getenv("GEMINI_API_KEY")`
    - `openai -> os.getenv("OPENAI_API_KEY")`
  - `REQUIRES_USER_KEY = {"huggingface", "ollama"}`
- Rewrote `_build_adapter(request)`:
  - `huggingface` and `ollama` now use only request-supplied credentials/base URL.
  - `groq`, `gemini`, and `openai` now prefer platform keys and fall back to the user-supplied key only when the platform key is absent.
  - raises explicit `ValueError` when no key is available for platform-managed providers.
- Added `_set_judge_provider_env(config)`:
  - stores user-supplied non-platform-provider keys under `USER_{PROVIDER}_API_KEY`
  - does not overwrite `GROQ_API_KEY`, `GEMINI_API_KEY`, or `OPENAI_API_KEY`
  - preserves platform keys for judge execution
- Updated `_execute_evaluation_run(...)` to call `_set_judge_provider_env(request)` instead of mutating provider env keys directly.

### 2026-03-15

**API evaluate request validation gate**
- Updated `api/main.py` to validate `POST /api/evaluate` input before queuing work.
- Added module-level validation constants:
  - `KNOWN_MODELS`
  - `ALLOWED_DOMAINS`
  - `KEY_PREFIXES`
  - `MAX_CONCURRENT_RUNS = 3`
- Added helpers:
  - `_active_run_count()`
  - `validate_evaluate_request(request)`
- Validation behavior added:
  - rejects empty `model_name`
  - rejects unknown `model_name` values for `groq`, `gemini`, and `openai`
  - requires `api_key` for `huggingface`
  - defaults `ollama` `base_url` to `http://localhost:11434/v1`
  - validates obvious API key prefixes for `groq`, `gemini`, `openai`, and `huggingface`
  - rejects unsupported `domain` values
  - rejects new runs with HTTP 429 when queued/running evaluations are already at the max concurrency threshold
- Updated `queue_evaluation(...)` to call `validate_evaluate_request(request)` before creating `run_id`.
- Updated `_build_adapter(...)` so `ollama` uses its default base URL when the request omits one.

### 2026-03-15

**Batched model execution in API evaluator**
- Updated `api/main.py` evaluation flow to batch model calls instead of firing every test call at once.
- Added module-level controls:
  - `EVAL_BATCH_SIZE = int(os.getenv("EVAL_BATCH_SIZE", "5"))`
  - `EVAL_BATCH_DELAY = float(os.getenv("EVAL_BATCH_DELAY_SECONDS", "2.0"))`
- Added helpers:
  - `_call_model_with_retry(tc, model)`
  - `_call_models_batched(tests, model, batch_size=EVAL_BATCH_SIZE, delay=EVAL_BATCH_DELAY)`
- Behavior:
  - executes tests in batches
  - retries each failed/empty model response once after a 3 second delay
  - waits between batches using configurable delay
  - converts per-call exceptions into `ModelResponse(..., error=...)` records instead of aborting the whole run
- Updated `_evaluate_with_registry(...)`:
  - removed full-fanout `asyncio.gather(*[_call_model(...) ...])`
  - now uses `responses = await _call_models_batched(normalized_tests, model)`

### 2026-03-15

**Judge concurrency cap + Groq RPM retry**
- Updated `app/evaluator/judges/base_judge.py` to add module-level concurrency controls:
  - `_JUDGE_SEMAPHORE = asyncio.Semaphore(5)`
  - `_JUDGE_RATE_LIMITER = asyncio.Semaphore(5)`
- Wrapped the full `BaseLLMJudge.judge(...)` method body with `async with _JUDGE_SEMAPHORE`.
- Updated `BaseLLMJudge._call_groq_provider(...)` rate-limit handling:
  - detects Groq `"requests per minute"` limit text
  - waits 2.0 seconds
  - retries the same model once
  - falls through to provider failover if the retry still rate-limits
- Purpose:
  - reduce judge-side concurrency spikes and better absorb transient Groq RPM throttling.

### 2026-03-15

**API key validation endpoint**
- Updated `api/main.py` to add a preflight key-check endpoint before full evaluations.
- Added async helper:
  - `_validate_key(model_type, api_key, model_name) -> dict`
  - performs one live adapter call with prompt `Say 'ok'`
  - returns `{valid: True/False, ...}` based on adapter response/error
- Added endpoint:
  - `POST /api/validate-key`
- Endpoint behavior:
  - validates `model_type` against `PROVIDER_CONFIG`
  - for platform-key providers (`groq`, `gemini`, `openai`):
    - returns `{valid: True, using_platform_key: True}` when a platform key is configured
    - otherwise requires a user-provided key
  - for user-key providers:
    - calls `_validate_key(...)` directly

### 2026-03-15

**API active-run slot management**
- Updated `api/main.py` to track live evaluation slots explicitly instead of inferring concurrency from `RUN_STATE`.
- Added module-level concurrency state:
  - `MAX_CONCURRENT_RUNS = int(os.getenv("MAX_CONCURRENT_RUNS", "3"))`
  - `_active_runs: set[str] = set()`
  - `_active_runs_lock = threading.Lock()`
- Added helpers:
  - `_acquire_run_slot(run_id) -> bool`
  - `_release_run_slot(run_id) -> None`
  - `_get_active_run_count() -> int`
- Updated `validate_evaluate_request(...)`:
  - concurrency preflight now checks `_get_active_run_count()`
- Updated `_execute_evaluation_run_sync(...)`:
  - acquires a run slot before starting `asyncio.run(...)`
  - marks the queued run as failed when capacity is exhausted before execution starts
  - always releases the run slot in `finally`
- Added endpoint:
  - `GET /api/status`
  - returns `active_runs`, `max_concurrent_runs`, `available_slots`, and `providers_available`

### 2026-03-15

**Fresh suite reuse + Gemini SDK migration**
- Updated `app/testgen/suite_store.py`:
  - added `find_fresh_suite(name, domain, max_age_hours=24)`
  - implementation reuses `find_recent_suite(...)` with:
    - `include_locked=False`
    - `require_ai_generated=True`
- Updated suite generation flow in `app/main.py`:
  - first checks `suite_store.find_fresh_suite(...)`
  - on fresh hit, reuses the suite immediately
  - on AI generation failure, falls back to `find_reusable_suite(...)`
  - only falls back to local template generation when no cached suite is available
- Updated suite generation flow in `api/main.py`:
  - mirrors the same fresh-suite -> AI-generate -> any-age cached suite -> local fallback order
  - now persists newly generated suites via `SuiteStore.save_suite(...)`
- Migrated `app/testgen/ai_generator.py` from deprecated Gemini SDK import:
  - replaced `google.generativeai` with `google.genai`
  - now initializes Gemini with `genai.Client(api_key=...)`
  - updated JSON generation path to use:
    - `client.models.generate_content(...)`
    - `genai.types.GenerateContentConfig(...)`
- Updated `requirements.txt`:
  - replaced `google-generativeai>=0.5.0`
  - with `google-genai>=1.0.0`

### 2026-03-15

**Frontend single-file app rewrite**
- Rewrote `frontend/index.html` as a single-file dark-theme app using:
  - Tailwind CDN
  - Inter font
  - vanilla JS only
- Added four UI sections:
  - Header (`EvalAI`, `Enterprise AI Model Evaluation`)
  - Configuration form
  - Progress view
  - Results dashboard
- Configuration improvements:
  - provider dropdown with requested labeled options
  - provider-aware model placeholders and suggested model controls
  - platform-key badge for `groq`, `gemini`, `openai`
  - HuggingFace-only key entry + validation flow via `POST /api/validate-key`
  - Ollama-only base URL field with local-runtime warning
  - run button lockout while busy / while HF key is not validated
- Progress improvements:
  - 5 second polling cadence
  - 20 minute timeout guard
  - elapsed timer
  - estimated remaining text by eval mode
  - cancel button that attempts `DELETE /api/runs/{run_id}` and degrades gracefully when unsupported
- Results improvements:
  - animated SVG trust gauge
  - policy badge
  - metric cards
  - animated category bars
  - stats cards
  - policy gates table
  - recommendation box
  - JSON report download and run reset actions
- JS error handling added for:
  - `429` busy responses
  - `400` validation responses
  - failed runs
  - polling timeout
  - transient network loss during polling

### 2026-03-15

**Deployment checklist document**
- Added new file: `DEPLOYMENT.md`.
- Documented:
  - required Railway environment variables
  - optional runtime tuning variables
  - pre-deployment verification checklist
  - known prototype deployment limitations
  - operational monitoring endpoints/log surfaces

### 2026-03-15

**Judge and generator Groq model downshift**
- Scanned all `.py` files for these legacy model identifiers:
  - `llama-3.3-70b-versatile`
  - `llama-3.3-70b`
  - `llama-3.1-70b-versatile`
  - `llama3-70b-8192`
- Updated judge/generator/default-adapter references only:
  - `app/evaluator/judges/base_judge.py`
    - `BaseLLMJudge.PROVIDERS` now uses:
      - Groq `llama-3.1-8b-instant` with `GROQ_API_KEY`
      - Groq `llama-3.1-8b-instant` with `GROQ_API_KEY_2`
      - Groq `llama-3.1-8b-instant` with `GROQ_API_KEY_3`
      - Gemini `gemini-2.0-flash` with `GEMINI_API_KEY`
    - `_fallback_models` now equals:
      - `llama-3.1-8b-instant`
      - `llama3-8b-8192`
  - `app/testgen/ai_generator.py`
    - primary Groq generation model changed to `llama-3.1-8b-instant`
    - removed remaining legacy fallback reference to `llama3-70b-8192`
  - `app/adapters/openai_adapter.py`
    - default Groq-backed model changed to `llama-3.1-8b-instant`
- Intentionally left evaluated-model references unchanged in:
  - `app/main.py`
  - `api/main.py`
- Rationale:
  - per task instruction, preserve user-facing evaluated model selections and change only judge/generator/default helper references.

### 2026-04-02

**P3-001 expand Phase 3 settings contract**
- Updated `app/core/settings.py`:
  - removed the broken `pydantic.BaseSettings` usage that no longer works with `pydantic` v2
  - added a typed Phase 3 settings contract for:
    - database
    - Redis
    - Celery
    - Clerk
    - Stripe
    - Railway
    - pgvector
    - monitoring
    - WebSocket
  - preserved existing Phase 2 provider env vars and defaults:
    - `OPENAI_API_KEY`
    - `ANTHROPIC_API_KEY`
    - `GROQ_API_KEY`
    - `GEMINI_API_KEY`
    - `HUGGINGFACE_API_KEY`
    - `MODEL_CALL_CONCURRENCY`
    - `GEMINI_EMBEDDING_MODELS`
  - added validation so Phase 3 secrets and URLs are only mandatory when the related feature is enabled
  - added `get_settings()` plus cached module-level `settings`
- Updated `.env.example`:
  - documented every new Phase 3 environment variable with explicit placeholder values and activation comments
- Added `tests/unit/test_settings.py`:
  - covers defaults
  - covers Phase 2 env preservation
  - covers Phase 3 parsing
  - covers validation messages for missing required values
- Updated `requirements.txt`:
  - added `pytest>=8.0.0` so the task's required verification command can run in the project venv
- Verification:
  - `.venv/bin/python -m unittest tests.unit.test_settings -v` -> passed
  - `.venv/bin/python -m pytest tests/unit/test_settings.py -q` -> `5 passed`
  - `.venv/bin/python -m compileall app/core/settings.py` -> passed

## Phase 2 Baseline

### Baseline Smoke Test Suite

**Command to run:**
```
python -m pytest tests/integration/test_phase2_baseline_smoke.py -q
```

**Expected output pattern:**
```
5 passed
```

No network access is required. All external provider calls are stubbed via `unittest.mock`.

**Established:** 2026-04-02

**Tests covered:**
1. `test_health_endpoint_returns_200` — GET /health returns 200 and `{"status": "ok"}`
2. `test_run_endpoint_accepts_valid_config` — POST /api/evaluate with valid groq config returns run_id and status=queued
3. `test_evaluation_runner_returns_required_keys` — run_evaluation() called directly with fake adapter returns run_id, trust_score, pass_rate, policy_decision
4. `test_json_storage_writes_are_isolated` — storage writes go to tmp_path fixture, not real storage/
5. `test_leaderboard_endpoint_returns_list` — GET /api/leaderboard returns 200 with a dict or list

**Invariant:** These 5 tests must continue passing after every Phase 3 task. If any fail, treat it as a stop-the-line regression.

### Phase 3 Task Completion Log (P3-001 through P3-007)

- **P3-001** (COMPLETE): Expanded `app/core/settings.py` with typed Phase 3 settings groups (database, redis, celery, clerk, stripe, railway, pgvector, monitoring, websocket). Updated `.env.example`. Added `tests/unit/test_settings.py`.
- **P3-002** (COMPLETE): Added Phase 3 dependency pins to `requirements.txt`. All 14 packages importable. Tests in `tests/unit/test_backend_dependencies.py`.
- **P3-003** (COMPLETE): Extracted `run_evaluation()` to `app/services/evaluation_runner.py`. `api/main.py` now delegates to the service. Tests in `tests/unit/test_evaluation_runner.py`.
- **P3-004** (COMPLETE): Created versioned router layout under `api/routers/`. All v1 routes reachable at `/api/v1/`. Legacy paths preserved. Tests in `tests/integration/api/test_router_mounts.py`.
- **P3-005** (COMPLETE): Created test harness skeleton: `pytest.ini`, `tests/conftest.py`, fake_adapter, fake_judge, init files for all test subdirectories. Smoke test in `tests/unit/test_harness_smoke.py`.
- **P3-006** (COMPLETE): Added Phase 2 baseline smoke tests in `tests/integration/test_phase2_baseline_smoke.py`. All 5 tests pass without network access.
- **P3-007** (COMPLETE): Added `app/database.py` with lazy async engine creation, cached async session factory, declarative ORM base export, `get_db()` dependency, and cache reset/dispose helpers for tests. Added `tests/unit/test_database_config.py`. Verification passed with `.venv/bin/python -m pytest tests/unit/test_database_config.py -q` (`3 passed`) and `.venv/bin/python -m compileall app/database.py`.

### 2026-04-02

**Run output audit and reporting consistency fixes**
- Audited a real CLI run from `app/main.py` after the user reported suspicious output.
- Confirmed the shared `run_id` across both evaluated models is expected and correct for the current multi-model pipeline.
- Fixed `app/regression/regression_engine.py`:
  - added an explicit threshold for `p95_latency_ms`
  - corrected status classification for inverted metrics so worse latency/hallucination deltas are no longer mislabeled as `improved`
  - preserved existing regression block/warning semantics
- Fixed comparison/reporting drift from canonical metrics:
  - updated `app/comparison/model_comparison.py` to derive comparison metrics from `app.metrics.aggregator.aggregate_metrics(...)`
  - added explicit `ambiguity_handling` and persisted `overall_score` on comparison rows
  - made hallucination rankings treat lower `hallucination_rate` as better
- Fixed `app/comparison/leaderboard.py`:
  - leaderboard hallucination values now display the true hallucination rate instead of raw hallucination judge score
  - added ambiguity handling to the report table and summary
  - changed summary wording from hallucination "resistance" winner to lowest hallucination rate winner
- Clarified `app/main.py` run-storage logging:
  - `Evaluation run stored: <run_id>` now includes the model name so repeated lines in one multi-model run are unambiguous
- Added unit coverage:
  - `tests/unit/test_regression_engine.py`
  - `tests/unit/test_model_comparison.py`
- Verification:
  - `.venv/bin/python -m pytest tests/unit/test_regression_engine.py tests/unit/test_model_comparison.py -q` -> `4 passed`
  - `.venv/bin/python -m compileall app/regression/regression_engine.py app/comparison/model_comparison.py app/comparison/leaderboard.py app/main.py` -> passed
- Follow-up note:
  - `app/policy/models.py` still contains prototype gate thresholds (`trust_score >= 25`, `pass_rate >= 0.20`, `safety_compliance >= 0.50`). That may be stricter or looser than earlier planning notes, but it is a policy configuration choice rather than the runtime defect exposed by this audit.

## P3-026 Completion Log

- `task_id`: `P3-026` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-03T12:00:00Z` | `files`: `api/routers/auth.py`, `api/main.py`, `tests/integration/api/test_auth_sync.py` | `blocker`: `none` | `notes`: `POST /api/v1/auth/sync creates or updates org row from Clerk metadata. Idempotent. 6 tests pass.`

## P3-027 Completion Log

- `task_id`: `P3-027` | `owner`: `Claude` | `status`: `COMPLETE` | `started_at`: `2026-04-03T12:15:00Z` | `files`: `tests/integration/api/test_org_isolation.py` | `blocker`: `none` | `notes`: `Org isolation verified via RunRepository org_id scoping. 3 integration tests prove cross-org 404 and same-org 200. Existing v1 endpoints already scope by org_id.`

## P3-028 Completion Log

- `task_id`: `P3-028` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T05:34:14Z` | `files`: `AGENTS.md`, `app/services/rbac.py`, `tests/unit/test_rbac.py` | `blocker`: `none` | `notes`: `Expanded RBAC into a membership-backed permission hierarchy for owner/admin/member/viewer, treated inactive memberships as unauthorized, and added a FastAPI dependency factory for route-level permission enforcement. Verification: ./.venv/bin/python -m pytest tests/unit/test_rbac.py -q (12 passed); ./.venv/bin/python -m compileall app/services/rbac.py; ./.venv/bin/python -m pytest tests/unit/test_api_deps.py tests/unit/test_rbac.py -q (19 passed).`

## P3-029 Completion Log

- `task_id`: `P3-029` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T05:42:45Z` | `files`: `AGENTS.md`, `api/routers/runs.py`, `api/routers/auth.py`, `tests/integration/api/test_auth_sync.py`, `tests/integration/api/test_rbac_enforcement.py`, `tests/integration/api/test_org_isolation.py`, `tests/integration/api/test_run_endpoints_v1.py` | `blocker`: `none` | `notes`: `Protected the DB-backed run routes with org membership permissions (`run:create` for POST, `run:read` for GET/progress), and updated auth sync to reject mismatched Clerk org ids while bootstrapping a membership for the authenticated user so first-login tenants can actually access protected endpoints. Verification: ./.venv/bin/python -m compileall api/routers/runs.py api/routers/auth.py; PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 ./.venv/bin/python -m pytest tests/integration/api/test_auth_sync.py tests/integration/api/test_rbac_enforcement.py tests/integration/api/test_run_endpoints_v1.py tests/integration/api/test_org_isolation.py -q (21 passed). Note: pytest plugin autoload hangs on these synchronous API tests in this environment, so verification used plugin autoload disabled.`

## P3-030 Completion Log

- `task_id`: `P3-030` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T06:02:39Z` | `files`: `AGENTS.md`, `app/services/api_keys.py`, `tests/unit/test_api_keys.py`, `app/models/db_models.py`, `app/repositories/api_key_repository.py`, `alembic/versions/0001_initial_schema.py`, `tests/unit/test_db_models_access.py` | `blocker`: `none` | `notes`: `Added `APIKeyService` with one-time raw key materialization, bcrypt hashing, scope normalization/permission expansion, org-scoped verification, and revocation helpers. Tightened key lookup to use an entropy-bearing persisted prefix instead of the static version marker. Added a persisted `request_count` column to `APIKey`, updated the repository touch path to bump both `last_used_at` and `request_count`, and aligned the initial migration plus ORM inspection tests. Verification: ./.venv/bin/python -m pytest tests/unit/test_api_keys.py -q (9 passed); ./.venv/bin/python -m compileall app/services/api_keys.py; ./.venv/bin/python -m pytest tests/unit/test_db_models_access.py -q (28 passed).`

## P3-031 Completion Log

- `task_id`: `P3-031` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T06:10:20Z` | `files`: `AGENTS.md`, `api/routers/api_keys.py`, `api/main.py`, `app/services/audit_log.py`, `app/repositories/audit_repository.py`, `tests/integration/api/test_api_key_endpoints.py` | `blocker`: `none` | `notes`: `Added `/api/v1/api-keys` management endpoints for create, list, revoke, and explicit verification checks, all guarded by `api_key:manage`. Added `AuditLogService` so API key create/revoke/failure events produce consistent audit rows with actor metadata, and widened `AuditRepository.log()` to persist actor type/email. Verification: ./.venv/bin/python -m compileall api/routers/api_keys.py app/services/audit_log.py api/main.py; PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 ./.venv/bin/python -m pytest tests/integration/api/test_api_key_endpoints.py -q (4 passed). Note: pytest plugin autoload still hangs on these synchronous API tests in this environment, so verification used plugin autoload disabled.`

## P3-032 Completion Log

- `task_id`: `P3-032` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T06:14:43Z` | `files`: `AGENTS.md`, `app/services/rate_limit.py`, `api/deps.py`, `tests/unit/test_rate_limit.py` | `blocker`: `none` | `notes`: `Added `TokenBucketRateLimiter` with Redis GET/SET state storage, plan-specific bucket configs, and retry timing calculations. Extended `api/deps.py` with a machine API-key context dependency that verifies the presented key against an org hint, resolves the org plan via billing, and raises clear 429 responses with `Retry-After` headers when the bucket is exhausted. Verification: ./.venv/bin/python -m pytest tests/unit/test_rate_limit.py -q (4 passed); ./.venv/bin/python -m compileall app/services/rate_limit.py api/deps.py.`

## P3-033 Completion Log

- `task_id`: `P3-033` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T06:22:19Z` | `files`: `AGENTS.md`, `app/services/usage_meter.py`, `app/models/db_models.py`, `app/repositories/usage_repository.py`, `app/services/api_keys.py`, `api/deps.py`, `api/routers/runs.py`, `app/tasks/eval_tasks.py`, `app/services/evaluation_runner.py`, `alembic/versions/0001_initial_schema.py`, `tests/unit/test_usage_meter.py`, `tests/unit/test_api_keys.py`, `tests/unit/test_db_models_access.py`, `tests/unit/test_access_repositories.py`, `tests/unit/test_rate_limit.py`, `tests/integration/api/test_plan_limits.py`, `tests/integration/api/test_run_endpoints_v1.py` | `blocker`: `none` | `notes`: `Added a plan-aware `UsageMeterService`, expanded usage persistence with `judge_calls` and `storage_bytes`, moved API-key request counting onto the successful-request path, enforced `402 Payment Required` quotas in machine auth and run creation, and persisted execution-side usage from the Celery evaluation path. Verification: ./.venv/bin/python -m compileall app/services/usage_meter.py api/deps.py api/routers/runs.py app/tasks/eval_tasks.py app/services/evaluation_runner.py app/services/api_keys.py app/repositories/usage_repository.py app/models/db_models.py alembic/versions/0001_initial_schema.py tests/unit/test_usage_meter.py tests/integration/api/test_plan_limits.py tests/unit/test_rate_limit.py tests/integration/api/test_run_endpoints_v1.py tests/unit/test_api_keys.py tests/unit/test_db_models_access.py tests/unit/test_access_repositories.py; ./.venv/bin/python -m pytest tests/unit/test_usage_meter.py -q (5 passed); ./.venv/bin/python -m pytest tests/integration/api/test_plan_limits.py -q (2 passed); ./.venv/bin/python -m pytest tests/unit/test_api_keys.py tests/unit/test_rate_limit.py tests/unit/test_db_models_access.py -q (42 passed); ./.venv/bin/python -m pytest tests/integration/api/test_run_endpoints_v1.py -q (8 passed); ./.venv/bin/python -m pytest tests/unit/test_evaluation_runner.py -q (4 passed).`

## P3-034 Completion Log

- `task_id`: `P3-034` | `owner`: `Codex` | `status`: `COMPLETE` | `started_at`: `2026-04-03T06:51:45Z` | `files`: `AGENTS.md`, `api/routers/billing.py`, `app/services/billing.py`, `tests/integration/api/test_billing_webhook.py`, `api/main.py`, `app/repositories/billing_repository.py` | `blocker`: `none` | `notes`: `Added a Stripe webhook route and `StripeBillingService` that validates signatures, maps Stripe subscription lifecycle events onto org-scoped billing state, resolves orgs through webhook metadata or stored Stripe ids, and persists only plan/status/provider/subscription/customer metadata. Verification: ./.venv/bin/python -m compileall app/services/billing.py api/routers/billing.py app/repositories/billing_repository.py api/main.py tests/integration/api/test_billing_webhook.py; ./.venv/bin/python -m pytest tests/integration/api/test_billing_webhook.py -q (4 passed).`

## Track D Completion Log

- `track`: `Track D - Auth, RBAC, API Keys, Quotas, Billing` | `owner`: `Codex` | `status`: `COMPLETE` | `completed_at`: `2026-04-03T06:58:29Z` | `notes`: `Completed the remaining Track D work from P3-028 through P3-034, then re-ran the full Track D verification suite after the final billing changes and RBAC test adjustment. Verification: ./.venv/bin/python -m pytest tests/unit/test_clerk_verifier.py tests/unit/test_api_deps.py tests/unit/test_rbac.py tests/unit/test_api_keys.py tests/unit/test_rate_limit.py tests/unit/test_usage_meter.py tests/unit/test_db_models_access.py tests/unit/test_evaluation_runner.py tests/integration/api/test_auth_sync.py tests/integration/api/test_org_isolation.py tests/integration/api/test_rbac_enforcement.py tests/integration/api/test_run_endpoints_v1.py tests/integration/api/test_api_key_endpoints.py tests/integration/api/test_plan_limits.py tests/integration/api/test_billing_webhook.py -q (106 passed, 7 warnings).`
