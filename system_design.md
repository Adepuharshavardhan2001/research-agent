# System Design — Autonomous AI Research Agent

A deep dive into the architecture, design decisions, failure handling, and tradeoffs of an agentic research system.

**Author:** Adepu Harsha Vardhan  
**Last updated:** 2026-09-29  
**Repo:** [github.com/Adepuharshavardhan2001/research-agent](https://github.com/Adepuharshavardhan2001/research-agent)

---

## 1. Problem Statement

Researching a new topic manually takes 1–2 hours: open 10+ tabs, read articles, take notes, write a summary. Existing tools fall into two failure modes:

- **Search engines** (Google, Bing) return links, not answers. The synthesis work is still on you.
- **LLM chatbots** (ChatGPT, Claude) give answers, but can hallucinate and rarely cite sources.

Paid alternatives (Perplexity Pro at $20/month, OpenAI Deep Research at $200/month) are expensive and closed-source.

**Goal:** An autonomous research agent that:
1. Plans its own research (decides queries, sources, and when to stop)
2. Grounds every claim in cited sources
3. Costs a fraction of commercial alternatives (<$0.01 per report)
4. Handles failure gracefully (dead URLs, LLM errors, rate limits)

---

## 2. High-Level Architecture

```text
┌─────────────────────────────────────────────────────────────┐
│ CLIENT                                                      │
│ POST /research {"topic": "..."}                             │
│ GET /status/{task_id}                                       │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│ FastAPI (main.py)                                           │
│ • Validates request via Pydantic (ResearchRequest)          │
│ • Queues Celery task (run_research.delay)                   │
│ • Returns 202 Accepted + task_id                            │
│ • /health and /ready endpoints for monitoring               │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│ Redis (broker + backend)                                    │
│ • Celery task queue                                         │
│ • Task result backend                                       │
│ • Agent memory (24h TTL)                                    │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│ Celery Worker (celery_worker.py)                            │
│ • Pulls tasks from Redis                                    │
│ • Retries on failure (exponential backoff)                  │
│ • Reports progress via update_state                         │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│ run_research (tasks.py)                                     │
│ 1. Check memory (Redis) — return cached if hit              │
│ 2. Call research_agent(topic)                               │
│ 3. Save report to memory                                    │
│ 4. Return {topic, report, cached}                           │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│ research_agent (agent.py) — THE LOOP                        │
│                                                             │
│ while step < max_steps and not finished:                    │
│   decision = LLM decides next action                        │
│              (search_web / read_article / finish)           │
│   execute tool via tools.py                                 │
│   append result to AgentState                               │
│                                                             │
│ Guardrails:                                                 │
│ • max_steps (default 8)                                     │
│ • dedupe URLs (urls_seen set)                               │
│ • dedupe queries (queries_tried list)                       │
│ • forced read if repeated searches detected                 │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│ generate_report (report.py)                                 │
│ • Formats findings into a structured prompt                 │
│ • Requires citations: "(source: <url>)"                     │
│ • Refuses on insufficient evidence                          │
│ • Logs token usage for cost tracking                        │
└─────────────────────────────────────────────────────────────┘
