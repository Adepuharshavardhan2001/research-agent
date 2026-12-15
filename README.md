Autonomous Agentic Research System
An asynchronous, production-deployed AI research agent built with FastAPI, Celery, Redis, Groq (openai/gpt-oss-120b), and Tavily Search. Given any research topic, the agent plans search queries, executes multi-step web retrieval through a Pydantic-validated tool registry, caches intermediate and final results in Redis, and synthesizes a structured, citation-backed report.

Live Swagger UI: http://16.179.185.10:8000/docs

Repository: https://github.com/Adepuharshavardhan2001/research-agent

Architecture & Workflow:

<img width="1536" height="1024" alt="image" src="https://github.com/user-attachments/assets/8759b650-4831-4219-a29b-061ac7072fb8" />

Key Engineering Features
Asynchronous Task Execution: Decouples HTTP request handling from multi-step LLM/search execution using FastAPI + Celery + Redis, preventing request timeouts on complex queries.

Function-Calling & Pydantic Tool Registry: Validates tool arguments and schemas strictly at runtime before executing external web searches.

Redis Caching & Memory (24h TTL): Deduplicates repeated research topics and persists task state and results across worker processes.

Fault-Tolerant API Calls: Uses Tenacity exponential backoff and fallback recovery to handle transient LLM or search API rate limits.

Structured Grounded Synthesis: Enforces inline source attribution and explicitly flags missing evidence rather than fabricating unsupported claims.

Automated Test Suite: Includes 31 unit and integration tests (pytest) covering API endpoints, tool registry validation, caching, and agent execution loops.

Tech Stack
Layer

Technology

API Framework

FastAPI, Uvicorn, Pydantic v2

Task Queue & Broker

Celery, Redis

LLM Inference

Groq API (openai/gpt-oss-120b)

Web Retrieval

Tavily Python SDK

Reliability & Logging

Tenacity, Structlog, Tiktoken

Testing

Pytest, HTTPX

Cloud Deployment

AWS EC2 (Ubuntu 24.04), Python 3.12, systemd

Project Structure
research-agent/
│
├── app/
│   ├── __init__.py          # Package initialization
│   ├── agent.py             # Multi-step tool-calling and synthesis loop
│   ├── cache.py             # Redis caching and task state persistence
│   ├── celery_worker.py     # Celery application and worker configuration
│   ├── config.py            # Environment configuration and model defaults
│   ├── main.py              # FastAPI routes (/research, /status, /health)
│   ├── models.py            # Pydantic request/response schemas
│   ├── tasks.py             # Asynchronous Celery task definitions
│   └── tools.py             # Pydantic-validated Tavily search tool registry
│
├── tests/                   # Pytest unit and integration test suite (31 tests)
│
├── .env.example             # Template for environment variables
├── requirements.txt         # Python 3.12 verified dependencies
└── README.md                # Project documentation

API Endpoints
1. Submit a Research Task
POST /research

Request Body:

{
  "topic": "Compare hybrid vector-BM25 retrieval with cross-encoder reranking versus agentic multi-step RAG architectures for enterprise document Q&A in 2026"
}

Response (202 Accepted / 200 OK):

{
  "task_id": "8b349907-8e8e-4ae8-90ea-a995fe54fdfe",
  "status": "processing"
}

2. Poll Task Status & Retrieve Report
GET /status/{task_id}

Response (completed):

{
  "task_id": "8b349907-8e8e-4ae8-90ea-a995fe54fdfe",
  "status": "completed",
  "result": {
    "topic": "Compare hybrid vector-BM25 retrieval...",
    "report": "## Executive Summary\n...",
    "cached": false
  },
  "error": null
}

Quick curl Test Against Live Deployment
# 1. Start a research job
curl -X POST "http://16.179.185.10:8000/research" \
  -H "Content-Type: application/json" \
  -d '{"topic": "Key architectural patterns for production LLM agent tool-calling and memory management in 2026"}'

# 2. Fetch the completed report (replace <task_id>)
curl "http://16.179.185.10:8000/status/<task_id>"

Local Setup & Installation
Prerequisites
Python 3.12+

Redis Server running locally (redis://localhost:6379/0)

API keys for Groq and Tavily

1. Clone & Create Virtual Environment
git clone https://github.com/Adepuharshavardhan2001/research-agent.git
cd research-agent
python3 -m venv venv
source venv/bin/activate        # Windows Git Bash: source venv/Scripts/activate
pip install -r requirements.txt

2. Configure Environment Variables
Create a .env file in the project root:

GROQ_API_KEY=your_groq_api_key
TAVILY_API_KEY=your_tavily_api_key
GROQ_MODEL=openai/gpt-oss-120b
REDIS_URL=redis://localhost:6379/0
MAX_TOKENS=4096

3. Run the Services (Two Terminals)
Terminal 1 — FastAPI Server:

uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

Terminal 2 — Celery Worker:

celery -A app.celery_worker:celery_app worker --loglevel=info

4. Run Tests
pytest -v

Production Deployment (AWS EC2 + systemd)
On Ubuntu 24.04 EC2, both processes run as managed systemd background services (research-api.service and research-worker.service) with automatic restarts on boot or failure:

# Check service status
sudo systemctl status research-api research-worker --no-pager

# Restart after pulling updates
git pull origin main
sudo systemctl restart research-api research-worker
