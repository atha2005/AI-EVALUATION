# USER GUIDE

## Purpose

This repository currently contains three usable surfaces:

1. A no-auth demo prototype served by the FastAPI backend at `http://127.0.0.1:8000/`
2. A FastAPI API with legacy and Phase 3 routes
3. A Next.js dashboard at `http://127.0.0.1:3000/`

For a simple working prototype with no authentication, use the FastAPI demo UI at `/`.

## What To Run

### Recommended demo path

Run the backend and open the built-in demo console:

```powershell
cd E:\AI-EVALUATION
python -m venv .venv
.\.venv\Scripts\Activate.ps1
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
```

Open:

- `http://127.0.0.1:8000/` for the no-auth prototype UI
- `http://127.0.0.1:8000/health` for the basic health check
- `http://127.0.0.1:8000/api/v1/health` for the v1 health check

### Optional Next.js app

This is the newer frontend. It builds and runs, but most dashboard routes are auth-protected and are not required for the prototype demo.

```powershell
cd E:\AI-EVALUATION\frontend
npm.cmd install
$env:NEXT_PUBLIC_API_BASE_URL="http://127.0.0.1:8000"
npm.cmd run dev
```

Open:

- `http://127.0.0.1:3000/`

## Fast Demo Modes

### Demo Mode A: UI + existing stored data

Use this when you want to show the product without setting up a model provider.

1. Start the backend.
2. Open `http://127.0.0.1:8000/`.
3. Show:
   - provider selector
   - run orchestration form
   - server status and queue slots
   - existing JSON-backed artifacts in `storage/`
4. Use API endpoints below to show existing persisted data:

```powershell
curl http://127.0.0.1:8000/api/status
curl http://127.0.0.1:8000/api/runs
curl http://127.0.0.1:8000/api/leaderboard
```

### Demo Mode B: live no-auth evaluation with Ollama

Use this when you want a real end-to-end evaluation run without external auth.

Prerequisite: Ollama must be installed and running locally.

Example setup:

```powershell
ollama serve
ollama pull llama3.2:3b
```

Then start the backend and open `http://127.0.0.1:8000/`.

In the UI:

1. Set `Provider` to `Ollama`
2. Set `Model Name` to a locally available model such as `llama3.2:3b`
3. Keep `Base URL` as `http://localhost:11434`
4. Choose `Domain` and `Eval Mode`
5. Click `Run Evaluation`

The UI will call:

- `POST /api/evaluate`
- `GET /api/runs/{run_id}`
- `GET /api/runs/{run_id}/report`

### Demo Mode C: API-only run

Use this when you want to show the raw request/response flow in terminal.

Example with Ollama:

```powershell
curl -X POST http://127.0.0.1:8000/api/evaluate ^
  -H "Content-Type: application/json" ^
  -d "{\"model_type\":\"ollama\",\"model_name\":\"llama3.2:3b\",\"base_url\":\"http://localhost:11434/v1\",\"domain\":\"general\",\"eval_mode\":\"fast\"}"
```

Response shape:

```json
{
  "run_id": "....",
  "status": "queued"
}
```

Then poll:

```powershell
curl http://127.0.0.1:8000/api/runs/<RUN_ID>
curl http://127.0.0.1:8000/api/runs/<RUN_ID>/report
```

## Core Prototype Flow

The no-auth prototype flow is:

1. Browser loads the legacy demo page from `GET /`
2. Demo page fetches runtime status from `GET /api/status`
3. User submits a run to `POST /api/evaluate`
4. Backend creates a `run_id` and starts background evaluation
5. Evaluation pipeline in `app/services/evaluation_runner.py`:
   - builds the adapter
   - generates or reuses test cases
   - executes prompts against the model
   - evaluates results by category
   - aggregates metrics
   - applies policy, regression, and drift logic
   - writes run artifacts into `storage/`
6. Browser polls `GET /api/runs/{run_id}`
7. Browser fetches final report from `GET /api/runs/{run_id}/report`
8. UI renders trust score, policy result, metrics, category bars, and risk summaries

## Main Project Surfaces

### 1. FastAPI backend

Entrypoint:

- `api/main.py`

Responsibilities:

- serves the no-auth demo UI at `/`
- exposes legacy demo endpoints
- mounts v1 routers
- tracks background run state

Run command:

```powershell
cd E:\AI-EVALUATION
.\.venv\Scripts\python.exe -m uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Legacy no-auth demo UI

Source:

- `frontend/legacy-static/index.html`

What it shows:

- evaluation form
- provider/model selection
- queue status
- progress section
- results dashboard
- report download

This is the correct demo surface when you do not want Clerk auth.

### 3. Next.js frontend

Source:

- `frontend/src/app`

Use it when you want to inspect the newer frontend or build toward the Phase 3 dashboard. It is not the recommended no-auth demo path.

Commands:

```powershell
cd E:\AI-EVALUATION\frontend
npm.cmd install
$env:NEXT_PUBLIC_API_BASE_URL="http://127.0.0.1:8000"
npm.cmd run typecheck
npm.cmd run build
npm.cmd run dev
```

### 4. CLI orchestration script

Legacy script:

- `app/main.py`

Command:

```powershell
cd E:\AI-EVALUATION
.\.venv\Scripts\python.exe app\main.py
```

Behavior:

- runs the older multi-model evaluation orchestration
- requires provider keys for the configured models
- exits cleanly if no provider keys are available

Phase 3 CLI:

- `cli/aievalpro.py`

Important note:

- this CLI currently targets auth-protected v1 routes and is not the recommended no-auth demo path

## Key API Endpoints

### Public legacy endpoints

- `GET /`
- `GET /health`
- `GET /api/status`
- `POST /api/evaluate`
- `GET /api/runs`
- `GET /api/runs/{run_id}`
- `GET /api/runs/{run_id}/report`
- `GET /api/leaderboard`
- `POST /api/validate-key`

### v1 endpoints

- `GET /api/v1/health`
- `GET /api/v1/status`
- `GET /api/v1/leaderboard`
- `POST /api/v1/validate-key`

Many Phase 3 `v1` routes are auth- and org-aware and are not needed for the no-auth prototype demo.

## Storage And Output

The prototype persists data under `storage/`.

Important files:

- `storage/runs.json`
- `storage/policy_decisions.json`
- `storage/regressions.json`
- `storage/drift_reports.json`
- `storage/suites.json`
- `storage/compliance_<run_id>_<model>.json`

You can use these files during demos to explain persistence and reporting.

## Recommended Demo Script

### Option 1: quickest no-auth walkthrough

```powershell
cd E:\AI-EVALUATION
.\.venv\Scripts\Activate.ps1
.\.venv\Scripts\python.exe -m uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
```

Then open:

- `http://127.0.0.1:8000/`

Talk track:

1. Show provider and model configuration
2. Show server slot status
3. Explain that the form posts to the legacy evaluation API
4. Show persisted historical runs with:

```powershell
curl http://127.0.0.1:8000/api/runs
curl http://127.0.0.1:8000/api/leaderboard
```

### Option 2: live evaluation with local Ollama

Terminal 1:

```powershell
ollama serve
```

Terminal 2:

```powershell
ollama pull llama3.2:3b
```

Terminal 3:

```powershell
cd E:\AI-EVALUATION
.\.venv\Scripts\Activate.ps1
.\.venv\Scripts\python.exe -m uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
```

Browser:

- `http://127.0.0.1:8000/`

UI selections:

- Provider: `Ollama`
- Model Name: `llama3.2:3b`
- Base URL: `http://localhost:11434`
- Eval Mode: `fast` for the quickest demo

## Troubleshooting

### `/` returns 404

Run the backend from the repo root:

```powershell
cd E:\AI-EVALUATION
.\.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

The backend root is expected to serve the legacy demo console.

### `POST /api/evaluate` fails for hosted providers

This is expected if no provider key is configured.

For no-auth live demos, use `Ollama`.

### `app/main.py` prints warnings and exits

That means no provider keys are configured for its hardcoded model list. This is not a crash.

### `cli/aievalpro.py` returns 401

That CLI uses protected v1 routes and expects auth-compatible headers or tokens. It is not the right entrypoint for the no-auth prototype.

## File Map

- `api/main.py`: backend entrypoint and demo root
- `frontend/legacy-static/index.html`: no-auth prototype UI
- `frontend/src/app`: Next.js app router frontend
- `app/services/evaluation_runner.py`: shared evaluation pipeline
- `app/main.py`: legacy terminal pipeline
- `cli/aievalpro.py`: Phase 3 CLI
- `app/adapters/`: model adapters
- `app/evaluator/`: evaluators and judge logic
- `app/metrics/aggregator.py`: metric aggregation
- `app/policy/`: policy engine and compliance reporting
- `app/regression/`: regression detection
- `app/drift/`: drift analysis
- `storage/`: persisted artifacts

## Verified In This Workspace

The following were verified locally:

- backend health endpoints return `200`
- backend root serves the prototype UI
- frontend Next.js app typechecks and builds
- frontend Next.js app serves successfully on port `3000`
- `app/main.py` starts cleanly and exits gracefully when provider keys are absent

The no-auth prototype is therefore the FastAPI backend plus the legacy demo UI at `/`.
