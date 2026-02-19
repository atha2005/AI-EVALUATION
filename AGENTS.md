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
- aggregate_metrics() currently lives in app/main.py — do not duplicate this logic elsewhere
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

## Log

### 2026-02-19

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
