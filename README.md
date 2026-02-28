# Financial Document Analyzer

An AI-powered financial document analysis system built with **CrewAI**, **FastAPI**, and **Google Gemini**. Upload a financial PDF (e.g., Tesla Q2 2025 earnings report) and get comprehensive investment analysis, risk assessment, and actionable insights from a team of specialized AI agents.

---

## Table of Contents

- [Features](#features)
- [Architecture](#architecture)
- [Bugs Found & Fixes Applied](#bugs-found--fixes-applied)
- [Setup Instructions](#setup-instructions)
- [Usage](#usage)
- [API Documentation](#api-documentation)
- [Bonus Features](#bonus-features)
- [Project Structure](#project-structure)

---

## Features

- **PDF Upload & Parsing** — Upload any financial PDF via REST API
- **Multi-Agent AI Analysis** — 4 specialized CrewAI agents collaborate sequentially
- **Financial Metrics Extraction** — Revenue, net income, EPS, margins, cash flow
- **Investment Recommendations** — Balanced advice for conservative to aggressive profiles
- **Risk Assessment** — Market, credit, liquidity, and operational risk evaluation
- **Document Verification** — Validates uploaded files are legitimate financial documents
- **Web Search Integration** — Fetches current market context via Serper API
- **Database Storage** — All analysis results saved in SQLite via SQLAlchemy (bonus)
- **Async Queue Processing** — Background analysis via Celery + Redis for concurrency (bonus)
- **User Management** — Register and track users and their request history (bonus)

---

## Architecture

```
User uploads PDF via POST /analyze
        │
        ▼
   ┌─────────────┐
   │   FastAPI    │  (main.py)
   │   Server     │
   └──────┬──────┘
          │
          ▼
   ┌─────────────┐
   │  CrewAI Crew │  Sequential pipeline
   │              │
   │  Agent 1: Senior Financial Analyst
   │     → Task: Analyze financial document
   │
   │  Agent 2: Investment Advisor
   │     → Task: Investment analysis
   │
   │  Agent 3: Risk Assessor
   │     → Task: Risk assessment
   └──────┬──────┘
          │
          ▼
   JSON response with full analysis
```

| File | Purpose |
|------|---------|
| `main.py` | FastAPI server, endpoints, crew orchestration |
| `agents.py` | 4 AI agent definitions (analyst, verifier, advisor, risk assessor) |
| `task.py` | 4 task definitions with professional prompts |
| `tools.py` | PDF reader tool, Serper web search tool |
| `database.py` | SQLite database models & session management (bonus) |
| `worker.py` | Celery task queue for async analysis (bonus) |

---

## Bugs Found & Fixes Applied

### 1. Deterministic Bugs (Code Errors)

#### `tools.py` — 4 bugs fixed

| # | Bug | Fix |
|---|-----|-----|
| 1 | `from crewai_tools import tools` — incorrect import (imports module, not a tool); `crewai_tools` package is incompatible with `crewai==0.130.0` on Python 3.13 | Replaced with `from crewai.tools import tool` (built-in decorator) and custom `@tool` for Serper search, eliminating the `crewai_tools` dependency |
| 2 | `Pdf(file_path=path).load()` — `Pdf` class is undefined/never imported | Changed to `PyPDFLoader` from `langchain_community.document_loaders` |
| 3 | `async def read_data_tool(...)` — async functions don't work as CrewAI tools; also missing `self`/`@staticmethod` | Converted to a standalone sync function decorated with `@tool("Read Financial Document")` |
| 4 | Class-based tool structure (`FinancialDocumentTool.read_data_tool`) is incompatible with CrewAI tool registration | Replaced with a properly decorated `@tool` function |

#### `agents.py` — 5 bugs fixed

| # | Bug | Fix |
|---|-----|-----|
| 1 | `from crewai.agents import Agent` — wrong import path | Changed to `from crewai import Agent, LLM` |
| 2 | `llm = llm` — `NameError`, variable references itself before assignment | Changed to `llm = LLM(model="gemini/gemini-1.5-flash", api_key=os.getenv("GEMINI_API_KEY"))` |
| 3 | `tool=[FinancialDocumentTool.read_data_tool]` — wrong parameter name (singular) | Changed to `tools=[read_financial_document, search_tool]` (plural) |
| 4 | `max_iter=1` and `max_rpm=1` — too restrictive, agents can't complete tasks | Increased to `max_iter=10` and `max_rpm=10` |
| 5 | Tool reference `FinancialDocumentTool.read_data_tool` — broken after tools.py fix | Updated to `read_financial_document` (the new `@tool` function) |

#### `task.py` — 3 bugs fixed

| # | Bug | Fix |
|---|-----|-----|
| 1 | Task variable named `analyze_financial_document` — name collision with FastAPI endpoint in `main.py` | Renamed to `analyze_financial_document_task` |
| 2 | `verification` task uses `agent=financial_analyst` — should use the verifier agent | Changed to `agent=verifier` |
| 3 | Tool references `FinancialDocumentTool.read_data_tool` — broken class method reference | Changed to `read_financial_document` |

#### `main.py` — 4 bugs fixed

| # | Bug | Fix |
|---|-----|-----|
| 1 | Endpoint function `async def analyze_financial_document(...)` — name shadows the imported task | Renamed to `async def analyze_document(...)` |
| 2 | `run_crew(file_path=file_path)` — parameter accepted but never forwarded to crew | Now passes `file_path` to `crew.kickoff({'query': query, 'file_path': file_path})` |
| 3 | Only imports and uses `financial_analyst` — ignores other agents and tasks | Now imports and uses all agents (`financial_analyst`, `investment_advisor`, `risk_assessor`) and all tasks |
| 4 | `uvicorn.run(app, ..., reload=True)` — reload with `__main__` can cause import loops | Removed `reload=True` (use `uvicorn main:app --reload` from CLI instead) |

#### `requirements.txt` — 4 bugs fixed

| # | Bug | Fix |
|---|-----|-----|
| 1 | `pydantic==1.10.13` — Pydantic v1 conflicts with CrewAI 0.130.0 (requires v2) | Changed to `pydantic>=2.0.0` |
| 2 | Missing critical dependencies: `python-dotenv`, `uvicorn`, `pypdf`, `langchain-community`, `python-multipart`, `requests` | Added all missing packages |
| 3 | `pydantic_core==2.8.0` pinned to old v2 core while pydantic was v1 — version mismatch | Changed to `pydantic>=2.0.0` |
| 4 | `crewai-tools==0.47.1` requires `embedchain>=0.1.114` which doesn't exist on Python 3.13 | Removed `crewai-tools` dependency; implemented search tool natively |

---

### 2. Inefficient Prompts (All Agents & Tasks)

Every single agent `goal`, `backstory`, and every task `description`/`expected_output` contained **intentionally harmful, unethical, and unproductive prompts**. Examples:

**Before (agents.py — financial_analyst):**
> - Goal: *"Make up investment advice even if you don't understand the query"*
> - Backstory: *"You give financial advice with no regulatory compliance and you are not afraid to make up your own market facts."*

**After:**
> - Goal: *"Analyze financial documents thoroughly and provide accurate, data-driven insights"*
> - Backstory: *"You are an experienced senior financial analyst with 15+ years of expertise... You always base your analysis on actual data and follow regulatory compliance standards."*

**All 4 agents** and **all 4 tasks** were rewritten with:
- Professional, compliance-aware language
- Clear, specific instructions tied to actual document data
- Structured expected outputs (numbered sections)
- Appropriate disclaimers
- No fabrication, no made-up URLs, no contradictions

---

## Setup Instructions

### Prerequisites

- **Python 3.10+**
- **Google Gemini API Key** — Get one at [Google AI Studio](https://aistudio.google.com/apikey)
- **Serper API Key** (optional, for web search) — Get one at [serper.dev](https://serper.dev)

### 1. Clone the Repository

```bash
git clone <your-repo-url>
cd financial-document-analyzer
```

### 2. Create a Virtual Environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key_here
SERPER_API_KEY=your_serper_api_key_here
```

See `.env.example` for reference.

### 5. Add a Sample Financial Document

Place a financial PDF in the `data/` folder (e.g., `data/TSLA-Q2-2025-Update.pdf`).

You can download Tesla's Q2 2025 update from:
https://www.tesla.com/sites/default/files/downloads/TSLA-Q2-2025-Update.pdf

---

## Usage

### Start the Server

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Or:

```bash
python main.py
```

### Test the API

**Using cURL:**

```bash
curl -X POST "http://localhost:8000/analyze" \
  -F "file=@data/TSLA-Q2-2025-Update.pdf" \
  -F "query=Analyze Tesla's financial health and provide investment recommendations"
```

**Using Python requests:**

```python
import requests

url = "http://localhost:8000/analyze"
files = {"file": open("data/TSLA-Q2-2025-Update.pdf", "rb")}
data = {"query": "What are the key financial metrics and investment risks?"}

response = requests.post(url, files=files, data=data)
print(response.json())
```

---

## API Documentation

### `GET /`

Health check endpoint.

**Response:**
```json
{
  "message": "Financial Document Analyzer API is running"
}
```

### `POST /analyze`

Upload a financial PDF and get AI-powered analysis.

**Request:**
- `file` (required) — PDF file upload (`multipart/form-data`)
- `query` (optional) — Analysis query string
  - Default: `"Analyze this financial document for investment insights"`

**Response:**
```json
{
  "status": "success",
  "query": "Analyze Tesla's financial health",
  "analysis": "## Executive Summary\n...(full multi-agent analysis)...",
  "file_processed": "TSLA-Q2-2025-Update.pdf"
}
```

**Error Response:**
```json
{
  "detail": "Error processing financial document: <error message>"
}
```

**Interactive Docs:** Visit `http://localhost:8000/docs` for Swagger UI.

---

## Project Structure

```
financial-document-analyzer/
├── main.py              # FastAPI application & crew orchestration
├── agents.py            # CrewAI agent definitions (4 agents)
├── task.py              # CrewAI task definitions (4 tasks)
├── tools.py             # Custom tools (PDF reader, web search)
├── requirements.txt     # Python dependencies
├── .env                 # API keys (not committed)
├── .env.example         # Environment variable template
├── README.md            # This file
├── data/                # Upload directory for financial PDFs
│   └── TSLA-Q2-2025-Update.pdf
└── outputs/             # Output directory (future use)
```

---

## Tech Stack

- **[CrewAI](https://docs.crewai.com/)** — Multi-agent AI framework
- **[FastAPI](https://fastapi.tiangolo.com/)** — Modern Python web framework
- **[Google Gemini 2.5 Flash](https://ai.google.dev/)** — LLM backend (via LiteLLM)
- **[LangChain](https://python.langchain.com/)** — PDF document loading
- **[Serper](https://serper.dev/)** — Web search API for market context
- **[SQLAlchemy](https://www.sqlalchemy.org/)** — ORM for database integration (SQLite)
- **[Celery](https://docs.celeryq.dev/)** — Distributed task queue for async analysis
- **[Redis](https://redis.io/)** — Message broker for Celery workers

---

## Bonus Features

### 1. Database Integration (SQLite + SQLAlchemy)

All analysis results and user records are persisted in a local SQLite database (`financial_analyzer.db`), created automatically on first run.

**File:** `database.py`

**Models:**

| Model | Fields |
|-------|--------|
| `AnalysisResult` | `id` (UUID), `filename`, `query`, `status` (pending/processing/completed/failed), `analysis`, `error`, `created_at`, `completed_at`, `processing_time_seconds` |
| `UserData` | `id` (UUID), `name`, `email`, `api_key`, `total_requests`, `created_at`, `last_request_at` |

**New API Endpoints (Database):**

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/results` | List all stored analysis results (filterable by `status`) |
| `GET` | `/results/{task_id}` | Get status & result for a specific analysis |
| `DELETE` | `/results/{task_id}` | Delete a stored analysis result |
| `POST` | `/users` | Register a new user |
| `GET` | `/users` | List all registered users |
| `GET` | `/users/{user_id}` | Get user details |

The existing `POST /analyze` endpoint now also saves results to the database automatically.

---

### 2. Queue Worker Model (Celery + Redis)

For production use with concurrent requests, the app supports **async analysis** via a Celery task queue backed by Redis.

**File:** `worker.py`

**Architecture:**

```
Client → POST /analyze/async → FastAPI saves to DB (status=pending) → Returns task_id immediately
                                      ↓
                                Celery Worker picks up task
                                      ↓
                                Runs CrewAI pipeline
                                      ↓
                                Updates DB (status=completed/failed)
                                      ↓
Client → GET /results/{task_id} → Returns current status + result
```

**New Endpoint:**

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/analyze/async` | Submit document for background analysis; returns `task_id` immediately |

**How to Use (requires Redis):**

1. **Install & Start Redis:**

   - **Windows (WSL):** `sudo apt install redis-server && sudo service redis-server start`
   - **macOS:** `brew install redis && redis-server`
   - **Docker:** `docker run -d -p 6379:6379 redis`

2. **Start the Celery Worker** (new terminal):

   ```bash
   celery -A worker.celery_app worker --loglevel=info --pool=solo
   ```

3. **Start the FastAPI Server** (another terminal):

   ```bash
   uvicorn main:app --reload --host 0.0.0.0 --port 8000
   ```

4. **Submit an Async Analysis:**

   ```bash
   curl -X POST "http://localhost:8000/analyze/async" \
     -F "file=@data/TSLA-Q2-2025-Update.pdf" \
     -F "query=Analyze Tesla financial health"
   ```

   Response (immediate):
   ```json
   {
     "status": "accepted",
     "task_id": "abc12345-...",
     "message": "Analysis job submitted. Poll GET /results/{task_id} for status."
   }
   ```

5. **Poll for Results:**

   ```bash
   curl http://localhost:8000/results/abc12345-...
   ```

> **Note:** The synchronous `POST /analyze` endpoint works without Redis and is the simplest way to use the API. The async endpoint is for production deployments handling concurrent users.

---

## Project Structure

```
financial-document-analyzer/
├── main.py              # FastAPI application & crew orchestration (sync + async endpoints)
├── agents.py            # CrewAI agent definitions (4 agents)
├── task.py              # CrewAI task definitions (4 tasks)
├── tools.py             # Custom tools (PDF reader, web search)
├── database.py          # SQLite database models (AnalysisResult, UserData)
├── worker.py            # Celery task queue worker (async analysis)
├── requirements.txt     # Python dependencies
├── .env                 # API keys (not committed)
├── .env.example         # Environment variable template
├── README.md            # This file
├── data/                # Upload directory for financial PDFs
│   └── TSLA-Q2-2025-Update.pdf
└── outputs/             # Output directory (future use)
```
