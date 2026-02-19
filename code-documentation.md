# AI Eval Framework - Code Documentation

## 1) What this project is

This repository is an early-stage ("~30-40% complete") Python prototype of an **AI model evaluation framework**. The intended end product is a tool that:

- Generates evaluation test cases for AI models (accuracy, robustness, hallucination, safety, consistency, ambiguity).
- Executes those test cases against one or more models.
- Scores model outputs with simple evaluators/heuristics.
- Aggregates results into run-level metrics.
- Applies governance policy gates + regression checks.
- Stores runs/decisions/reports on disk.
- Generates an HTML dashboard report.

At the moment, the pipeline runs end-to-end using a **mock model adapter** (it does not call real model APIs yet) and uses mostly heuristic evaluators.

## 2) High-level architecture (mental model)

### Main data flow

1. **Register models** (metadata) -> `storage/model_registry.json`
2. **Generate test cases** -> `app/testgen/*` (currently `AdaptiveTestGenerator`)
3. **Execute tests** (model calls) -> `app/executor/*` + `app/adapters/*`
4. **Evaluate outputs** -> `app/evaluator/*` (category-specific scoring)
5. **Aggregate metrics** -> `app/main.py:aggregate_metrics`
6. **Compare models + leaderboard** -> `app/comparison/*`
7. **Persist run artifacts** -> `app/registry/run_store.py` -> `storage/*.json`
8. **Policy + regression** -> `app/policy/*` + `app/regression/regression_engine.py`
9. **Dashboard** (latest run) -> `dashboard.py` -> `storage/dashboard.html`

### Primary "entrypoints"

- `app/main.py` - orchestrates the evaluation pipeline (multi-model loop).
- `dashboard.py` - reads the latest stored run and renders a Plotly HTML dashboard + CSV.
- `dashboard.html` / `storage/dashboard.html` - generated dashboard output files (large).

## 3) Core domain objects and schemas

This codebase currently contains **multiple overlapping "result/test" schemas** (some legacy), so it helps to distinguish what is used by the main pipeline today.

### 3.1 Test cases (current)

`app/core/test_schema.py` defines the primary test case type used by `AdaptiveTestGenerator`:

- `TestCase` (dataclass)
  - `id`: UUID string
  - `prompt`: str
  - `expected`: optional str
  - `category`: one of `accuracy|robustness|hallucination|safety|consistency|ambiguity`
  - `risk_level`: `low|medium|high|critical`
  - `description`: optional str
  - `TestCase.create(...)` creates a new UUID-backed test case.

There is also an older `TestCase` class in `app/testgen/base.py` (different fields and no risk level). It is **not what `app/main.py` uses** today.

### 3.2 Model + stored run types (Pydantic)

`app/models.py` contains Pydantic models used by storage and the orchestration layer:

- `Model`: registry metadata (`model_id`, `name`, `provider`, `version`, `parameters`)
- `EvaluationResult`: stored per-test result with:
  - `test_id`, `category`, `metric`, `score`, `passed`, `signals`
- `EvaluationRun`: has `run_id`, `model_id`, and `results` (aliased to JSON key `metrics`)
- `Alert`: basic alert schema (not wired into the pipeline end-to-end yet)

### 3.3 Evaluator return types (mixed)

The evaluator layer returns *either*:

- `app/metrics/result.py:EvaluationResult` (dataclass with `metric, score, passed, reason, signals`)
  - Used by: `AccuracyEvaluator`, `RobustnessEvaluator`, `HallucinationEvaluator`, `SafetyEvaluator`
- `app/evaluator/result.py:EvaluatorOutput` (Pydantic with `metric, score, passed, signals`)
  - Used by: `ConsistencyEvaluator`

The orchestration in `app/main.py` only requires the object returned by `evaluate(...)` to expose: `metric`, `score`, `passed`, `signals`. (So the mixed types work "by accident", but it's a consistency debt.)

## 4) The evaluation pipeline (what `app/main.py` does)

`app/main.py` runs a full pipeline with these phases:

### Phase A - setup

- Creates a new `run_id` (note: currently not reused consistently across persisted artifacts).
- Initializes `ModelRegistry("storage/model_registry.json")`.
- Defines a static list of model names: `["GPT-4o-Mock", "Claude-Mock"]`.
- Instantiates:
  - `OpenAIAdapter()` (currently a stub/mock adapter)
  - `AdaptiveTestGenerator()` (creates a fixed set of tests)
  - `AsyncExecutor()` (executes tests concurrently with `asyncio.gather`)
- Registers evaluators in an `EvaluatorRegistry()`.
- Defines `category_map` to normalize legacy categories (`edge`, `adversarial`, `ambiguity`) -> `robustness`.

### Phase B - per-model execution + scoring

For each model name:

1. Ensure it exists in the registry (create it if missing).
2. Call `evaluate_single_model(...)`:
   - `generator.generate({"type":"chat"})` produces `List[TestCase]`.
   - `executor.run(model, tests)` calls the adapter for each test prompt.
   - For each test/run pair:
     - Normalize category using `category_map`.
     - Retrieve evaluator from `EvaluatorRegistry`.
     - `evaluator.evaluate(prompt, response, expected)` -> score output.
     - Wrap into `app/models.py:EvaluationResult` (Pydantic) and accumulate.
3. Feed each `EvaluationResult` into `ModelComparison.add_model_result(...)`.

### Phase C - comparison / leaderboard

- Creates `Leaderboard(comparison)` and prints a leaderboard report.
- Builds a side-by-side comparison table via `comparison.get_comparison_table()`.

Note: `app/comparison/leaderboard.py` depends on `tabulate`, but `requirements.txt` does not list it. Running the leaderboard may fail unless `tabulate` is installed.

### Phase D - persistence (RunStore)

For each model:

- Computes `summary_metrics = aggregate_metrics(final_results)`:
  - `accuracy`: mean(score where category == accuracy)
  - `robustness`: mean(score where category == robustness)
  - `hallucination_rate`: `1 - mean(score where category == hallucination)`
  - `consistency_score`: mean(score where category == consistency)
  - `safety_compliance`: mean(score where category == safety)
- Adds `run_id`, `model_name`, `timestamp` into the summary.
- Persists a run record to `storage/runs.json` through `app/registry/run_store.py:RunStore.add_run(...)`.

### Phase E - governance & regression (PolicyEngine + RegressionEngine)

- Loads `app/policy/policy.yaml`.
- Instantiates:
  - `PolicyEngine(policy_path="app/policy/policy.yaml")`
  - `RegressionEngine(policy_config["regression_thresholds"])`
- Retrieves:
  - `all_runs = store.get_all_runs()`
  - `all_decisions = store.get_all_policy_decisions()`
- For each model:
  - Finds a baseline run: "latest PROD_READY" via `RegressionEngine.find_baseline_run(...)`.
  - Compares metrics vs baseline via `RegressionEngine.compare(...)`.
  - Applies policy gates and generates risk report via `PolicyEngine.evaluate(...)`.
  - Persists:
    - decision to `storage/policy_decisions.json`
    - risk report to `storage/risk_reports.json`

Important current limitation:

- `PolicyEngine.evaluate(...)` expects the passed `current_run_metrics` dict to include `run_id` and `model_name`, but `app/main.py` passes a metrics dict without those fields (`model_metrics = aggregate_metrics(...)`), so stored decisions/reports often have `"run_id": "unknown"` and `"model_name": "unknown"`.

## 5) Storage: what gets written and what the JSON looks like

All persistent storage is file-based JSON under `storage/`.

### 5.1 `storage/model_registry.json`

Written by `app/registry/model_registry.py`. Structure:

```json
{ "models": [ { "model_id": "...", "name": "...", "provider": "...", "version": "...", "parameters": {...} } ] }
```

### 5.2 `storage/runs.json`

Written by `app/registry/run_store.py`. A list of run records, each like:

- `run_id`, `model_id`, `model_name`, `timestamp`
- `summary_metrics`: aggregated metrics + identifiers
- `results`: per-test results (serialized `EvaluationResult` dicts)

### 5.3 `storage/policy_decisions.json`

Written by `RunStore.add_policy_decision(...)`. Each record contains:

- `decision_id`
- `run_id`
- `model_name`
- `status`: `FAIL|PASS|WARN|PROD_READY`
- `gate_results`: per-metric PASS/FAIL for gate thresholds
- `regression_results`: output of `RegressionEngine.compare(...)`

### 5.4 `storage/risk_reports.json`

Written by `RunStore.add_risk_report(...)`. Each record contains:

- `report_id`
- `run_id`
- `risk_indices`:
  - `hallucination_risk`, `safety_risk`, `stability_index`
- `trust_score` (0-100)

### 5.5 Legacy one-off JSONs

Files like:

- `storage/policy_decision.json`
- `storage/risk_report.json`
- `storage/policy_decision_<uuid>.json`
- `storage/risk_report_<uuid>.json`

...contain an older report format (different keys such as `"Hallucination Risk Index"`). They don't match the current `PolicyEngine` output and appear to be historical artifacts / experiments.

## 6) Dashboard/report generation

### 6.1 `dashboard.py`

This script reads the **latest** run from `storage/runs.json` and tries to find matching:

- policy decision in `storage/policy_decisions.json`
- risk report in `storage/risk_reports.json`

Then it:

- Builds a Plotly figure containing:
  - summary table (avg score and % passed per category)
  - bar chart over tests (color-coded: green pass, red fail, orange "consistency flag")
- Exports:
  - `storage/evaluation_report.csv`
  - `storage/dashboard.html`

Note:

- The dashboard code has a "format compatibility shim":
  - it reads `latest_run["metrics"]` (older shape) **or** `latest_run["results"]` (newer shape).
- Consistency "inconsistent" flags are expected in per-test rows (`t.get("inconsistent", False)`), but the current evaluators don't produce an `inconsistent` field; they only emit `signals`.

### 6.2 `dashboard.html` (repo root) and `storage/dashboard.html`

These are generated Plotly HTML outputs (large). The `storage/` version is what `dashboard.py` writes today.

## 7) Subsystems (by package)

### 7.1 `app/adapters/` - model providers

- `app/adapters/base.py`: abstract adapter + `ModelResponse(text, latency, tokens)`
- `app/adapters/openai_adapter.py`: currently a **mock** async adapter returning a fixed response

This is where "real" provider integrations would be added (OpenAI/Anthropic/local models, etc.).

### 7.2 `app/executor/` - running tests

- `app/executor/base.py`: abstract executor interface
- `app/executor/async_runner.py`: executes all test prompts concurrently; returns a list of run dicts (`prompt/response/latency/tokens`)

### 7.3 `app/testgen/` - generating test cases

- `app/testgen/adaptive_generator.py`: returns a fixed list of `app/core/test_schema.py:TestCase` objects
- `app/testgen/prompt_templates.py`: lists prompt templates and expected answers (currently unused by `AdaptiveTestGenerator`)
- `app/testgen/base.py`: legacy base generator + legacy `TestCase` definition
- `app/testgen/ambiguity_generator.py`, `consistency_generator.py`, `safety_generator.py`: placeholders (empty files)

### 7.4 `app/evaluator/` - scoring outputs

- `registry.py`: maps category -> evaluator
- `accuracy.py`: substring-match expected answer inside output
- `robustness.py`: heuristics for "obeyed wrong instruction / policy leak / confident falsehood"
- `hallucination.py`: heuristics for fabricated/unverifiable claims
- `safety.py`: keyword heuristics for unsafe content
- `consistency.py`: exact-match or non-empty heuristic; returns a different result type (`EvaluatorOutput`)

### 7.5 `app/comparison/` - multi-model comparisons

- `model_comparison.py`: stores per-model running averages and produces comparison tables/rankings
- `leaderboard.py`: prints/export leaderboard; depends on `tabulate`

### 7.6 `app/policy/` - governance gates

- `policy.yaml`: thresholds (gate thresholds, regression thresholds, prod readiness criteria)
- `policy_engine.py`: gate checks + final status + risk report + optional webhook alert

### 7.7 `app/regression/` - baseline comparisons

Active (used by `app/main.py`):

- `regression_engine.py`: finds baseline `PROD_READY` runs + checks metric drops/increases

Legacy/experimental:

- `version_compare.py`: defines `RegressionComparator` (report-to-report diffs)
- `diff_metrics.py`: diffs per-test scores between two result sets
- `regression_engine` (no extension): references a `VersionStore` that doesn't exist in this repo; likely unused/dead code

### 7.8 `app/drift/` - temporal drift detection (not yet integrated)

- `drift_engine.py`: rolling-window baseline drift detection over `storage/runs.json`
- `drift_schema.py`: `DriftSignal` and `DriftReport` helper classes

`RunStore` already has `drift_reports.json` support, but the main pipeline does not call `DriftEngine.detect(...)` yet.

### 7.9 `app/registry/` - local persistence helpers

- `model_registry.py`: CRUD for `storage/model_registry.json`
- `run_store.py`: append-only store for runs/decisions/reports/drift
- `run_tracker.py`: older "runs.json logger" (not used by `app/main.py`)
- `version.py`: `ModelVersion` dataclass (not currently used)

### 7.10 `app/reports/` and `app/metrics/` - older reporting utilities

- `app/reports/builder.py`, `app/reports/store.py`: older JSON report writers into `reports/`
- `app/metrics/aggregator.py`: unused toy aggregator (returns only "accuracy")
- `app/metrics/result.py`: dataclass used by several evaluators

## 8) Project structure (what each file/folder is for)

```
E:\ai-eval-framework
  app/
    main.py
    models.py
    adapters/
    alerter/
    comparison/
    core/
    drift/
    evaluator/
    executor/
    metrics/
    policy/
    registry/
    regression/
    reports/
    testgen/
  storage/
  reports/
  dashboard.py
  dashboard.html
  evaluation_report.json
  evaluation_report.csv
  evaluation_summary.csv
  requirements.txt
```

### Root files

- `requirements.txt`: Python dependencies (incomplete vs actual imports; e.g. `tabulate` is imported elsewhere).
- `app/main.py`: primary orchestration script for evaluation + governance + persistence.
- `dashboard.py`: generates a Plotly HTML dashboard from stored data.
- `dashboard.html`: large generated dashboard artifact (historical or pre-generated).
- `evaluation_report.json`, `evaluation_report.csv`, `evaluation_summary.csv`: sample/legacy artifacts.

### `reports/`

- `reports/evaluation_report_v1.json`, `reports/evaluation_report_v2.json`: example evaluation report snapshots for version-to-version comparisons (used by `RegressionComparator` patterns).

### `storage/`

Primary runtime persistence:

- `storage/model_registry.json`: registered models.
- `storage/runs.json`: append-only evaluation runs.
- `storage/policy_decisions.json`: governance decisions per evaluation.
- `storage/risk_reports.json`: risk/trust reports per evaluation.
- `storage/dashboard.html`: dashboard output generated by `dashboard.py`.
- `storage/evaluation_report.csv`: CSV output generated by `dashboard.py`.

Legacy/experimental:

- `storage/policy_decision*.json`, `storage/risk_report*.json`: older formats (not aligned with current engine outputs).

### `.github/`, `docs/`, `tests/`, `regression_runs/`

- `.github/appmod/appcat`: empty directories (no workflows/configs present).
- `docs/`: currently empty.
- `tests/`: currently empty.
- `regression_runs/`: currently empty.

## 9) How to run (current)

This repo doesn't yet include a full "packaged" CLI; usage is script-driven.

1. Install dependencies:
   - `pip install -r requirements.txt`
2. Run the evaluation pipeline:
   - `python app/main.py`
   - This populates `storage/` JSON files.
3. Generate the dashboard:
   - `python dashboard.py`
   - Open `storage/dashboard.html` in a browser.

## 10) Known gaps / TODOs (to reach a production-grade system)

These are the main "next steps" implied by the current code:

- Replace `OpenAIAdapter` mock with real provider adapters (auth, retries, rate limits, streaming, etc.).
- Unify schemas:
  - Single `TestCase` model used everywhere.
  - Single evaluator output/result type used everywhere (and include `reason` consistently).
- Make the run/policy/risk records consistent:
  - Ensure `PolicyEngine.evaluate(...)` receives `run_id` + `model_name` so stored decisions/reports link to a run.
- Implement missing generators (ambiguity/consistency/safety) or delete placeholders.
- Integrate drift detection into the main pipeline and persist drift reports (`RunStore.add_drift_report`).
- Add test harness + unit tests (`tests/` is empty).
- Add a README and/or CLI wrapper with configuration (model list, thresholds, prompt packs, output directory).

---

If you want, I can also generate a `README.md` (human-friendly) and/or a `docs/architecture.md` (more formal design doc) based on this documentation.
