# AI Eval Framework

Prototype framework for evaluating AI models: generate tests, execute them against one or more models, score outputs, persist runs, apply policy/regression checks, and render a dashboard.

## Quickstart

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Run an evaluation (writes JSON into storage/)
python app/main.py

# Build the dashboard from the latest stored run
python dashboard.py
```

Open `storage/dashboard.html`.

## Where to look

- `code-documentation.md` - full technical handoff (architecture + file-by-file).
- `app/main.py` - main evaluation pipeline (multi-model loop).
- `app/testgen/` - test generation (currently mostly `adaptive_generator.py`).
- `app/adapters/` + `app/executor/` - model adapter(s) + async execution.
- `app/evaluator/` - scoring logic per category.
- `app/policy/` + `app/regression/` - governance gates + regression checks.
- `storage/` - persisted runs (`runs.json`), decisions, risk reports, dashboard output.

## Status / limitations

- Uses a mock adapter (`app/adapters/openai_adapter.py`) that returns a fixed response (no real model calls yet).
- Several modules are placeholders/legacy; expect schema cleanup and wiring work as development continues.

