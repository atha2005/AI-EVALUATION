# Deployment Checklist

## Required Environment Variables (Railway Dashboard -> Variables)
GROQ_API_KEY=          # Platform judge key - REQUIRED
GEMINI_API_KEY=        # Platform judge + embedding key - REQUIRED
OPENAI_API_KEY=        # Optional - enables OpenAI model testing
HUGGINGFACE_API_KEY=   # Optional - platform HF key

## Optional Tuning Variables
MAX_CONCURRENT_RUNS=3      # Max simultaneous evaluations
EVAL_BATCH_SIZE=5          # Model calls per batch
EVAL_BATCH_DELAY_SECONDS=2 # Delay between batches
MODEL_CALL_CONCURRENCY=4   # Max parallel calls within batch

## Pre-deployment Checklist
- [ ] GROQ_API_KEY set in Railway
- [ ] GEMINI_API_KEY set in Railway
- [ ] Procfile exists: web: uvicorn api.main:app --host 0.0.0.0 --port $PORT
- [ ] .gitignore has .env, .venv/, storage/*.json
- [ ] storage/.gitkeep committed (empty file to preserve directory)
- [ ] requirements.txt has fastapi, uvicorn, groq, google-genai
- [ ] frontend/index.html exists
- [ ] api/main.py exists

## Known Limitations (Prototype)
- Ollama only works in local mode, not on Railway
- Free tier Groq: 30 RPM, sufficient for 1 concurrent evaluation
- Free tier Gemini: 15 RPM, sufficient for embeddings only
- Storage resets on Railway redeploy (use paid tier for persistence)

## Monitoring
- GET /health -> platform health
- GET /api/status -> active runs, available slots
- Railway Logs -> real-time error monitoring
