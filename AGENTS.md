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

## Log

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
    - `__init__(model: str = "gemini-2.0-flash-lite")`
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
  - `gemini-2.0-flash-lite` -> `AnthropicAdapter(model="gemini-2.0-flash-lite")`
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



**PHASE 1 DONE**
