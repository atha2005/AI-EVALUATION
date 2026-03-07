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
