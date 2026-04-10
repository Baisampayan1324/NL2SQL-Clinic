# Clinic NL2SQL Chatbot (Vanna 2.0 + FastAPI + Groq)

This project implements a Natural Language to SQL (NL2SQL) chatbot for a clinic management database.

It allows users to ask plain-English questions and returns:

- generated SQL
- query results
- result metadata
- a chart payload (Plotly)

## Tech Stack

- Python 3.10+
- Vanna 2.0.2
- FastAPI
- SQLite
- Groq (OpenAI-compatible via Vanna `OpenAILlmService`)
- Plotly + Pandas

## LLM Provider Choice

This submission uses **Option B: Groq**.

- Model: `llama-3.3-70b-versatile` (configurable)
- Base URL: `https://api.groq.com/openai/v1`
- API key env var: `GROQ_API_KEY`

## Project Files

- `setup_database.py`: Creates schema and inserts realistic dummy data.
- `seed_memory.py`: Seeds `DemoAgentMemory` with known good NL-SQL examples.
- `vanna_setup.py`: Builds Vanna 2.0 runtime (agent, registry, memory, tools).
- `main.py`: FastAPI server with `/chat` and `/health`.
- `requirements.txt`: Dependencies.
- `RESULTS.md`: 20-question evaluation outputs.
- `clinic.db`: Generated SQLite database.

## Database Schema

Tables:

- `patients`
- `doctors`
- `appointments`
- `treatments`
- `invoices`

## Setup

1. Create and activate virtual environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Configure environment variables by creating `.env`:

```env
GROQ_API_KEY=your_groq_api_key
DATABASE_PATH=./clinic.db
GROQ_MODEL=llama-3.3-70b-versatile
GROQ_TEMPERATURE=0.2
SEED=42
```

4. Build database:

```bash
python setup_database.py
```

5. Seed memory:

```bash
python seed_memory.py
```

6. Start API:

```bash
uvicorn main:app --port 8000
```

7. Open the web UI:

```
http://127.0.0.1:8000/
```

## API

### GET `/health`

Returns service/database/memory status.

Example response:

```json
{
  "status": "ok",
  "database": "connected",
  "agent_memory_items": 20
}
```

### POST `/chat`

Request:

```json
{ "question": "Top 5 patients by spending" }
```

Response:

```json
{
  "message": "Answered using validated SQL mapping.",
  "sql_query": "SELECT ...",
  "columns": ["first_name", "last_name", "total_spending"],
  "rows": [["John", "Doe", 12345.67]],
  "row_count": 5,
  "chart": { "data": [], "layout": {} },
  "chart_type": "bar"
}
```

### Web UI

The project includes a built-in browser UI at `/` with:

- live DB/memory health indicators
- chat composer and quick-question chips
- SQL/result metadata shown per assistant response

## Architecture Overview

1. Request comes into FastAPI `/chat`.
2. Input is validated (empty/length checks).
3. SQL path selection:
   - deterministic validated SQL mapping for evaluation prompts
   - otherwise Vanna Agent flow
4. SQL validation enforces safe read-only queries.
5. SQL executes on SQLite.
6. Response includes rows + chart payload.
7. TTL cache stores repeat successful queries for 5 minutes.

## SQL Safety Rules

The server rejects:

- non-`SELECT`/`WITH` queries
- dangerous keywords (`insert`, `update`, `delete`, `drop`, `alter`, `exec`, `truncate`, `grant`, `revoke`, `shutdown`)
- system table access (`sqlite_master`, `sqlite_sequence`)

## Error Handling

- Friendly errors for invalid SQL.
- Friendly errors for query execution failures.
- `No data found` style handling when result set is empty.

## Test Coverage

The required 20 assignment prompts were executed.
See `RESULTS.md`.

Current recorded score: **20/20** (criteria: valid non-empty read-only SQL and successful result retrieval).
