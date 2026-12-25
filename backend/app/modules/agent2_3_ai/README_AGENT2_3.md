# Agents 2 and 3

## Agent 2 - Job Analysis

- Filters invalid job descriptions.
- Generates candidate and job embeddings through Ollama.
- Extracts structured job requirements.
- Calculates semantic, skill-overlap, and rubric scores.
- Updates job status to MATCHED or REJECTED.
- Can request search refinement from Agent 1.

## Agent 3 - Application Preparation

- Creates tailored summaries and experience bullets.
- Generates cover notes and screening answers.
- Generates a local PDF resume.
- Saves an application package with PENDING_APPROVAL.
- Never submits an application or approves it automatically.

## API endpoints

- GET /api/ai/health
- POST /api/ai/analyze
- POST /api/ai/prepare
- POST /api/ai/analyze-and-prepare
- POST /api/ai/answer-field
- GET /api/ai/applications/{job_id}/preview

## Local testing

Run commands from the backend directory.

```bat
.venv\Scripts\activate.bat
pytest tests\test_agent2_3 -m "not live_ollama"
uvicorn tests.test_agent2_3.standalone_app:app --reload --port 8001
```

Open http://127.0.0.1:8001/docs.

The standalone app uses the local SQLite database configured in backend/.env.
Ollama must be running for live analysis and application preparation.
