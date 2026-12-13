# System Design — Autonomous AI Research Agent

A deep dive into the architecture, design decisions, failure handling, and tradeoffs of an agentic research system.

**Author:** Adepu Harsha Vardhan  
**Last updated:** 2026-09-29  
**Repo:** [github.com/Adepuharshavardhan2001/research-agent](https://github.com/Adepuharshavardhan2001/research-agent)

---

## 1. Problem Statement

Researching a new topic manually typically takes 1–2 hours of opening multiple tabs, reading articles, taking notes, and synthesizing findings. Existing tools generally fall into two failure modes:

- **Search engines** (Google, Bing) return ranked links rather than synthesized answers, leaving the reading and synthesis work to the user.
- **Standalone LLM chatbots** (ChatGPT, Claude) generate fluent answers, but can hallucinate and often lack verifiable source grounding.

Commercial research tools (such as Perplexity Pro at $20/month or OpenAI Deep Research at $200/month) are costly and closed-source.

**Goal:** Build an autonomous research agent that:
1. Plans its own research strategy (deciding which queries to run, which sources to inspect, and when to stop)
2. Grounds key claims in explicit source citations
3. Operates at a fraction of commercial costs (under ~$0.01 per report)
4. Degrades gracefully under partial failures (dead URLs, transient LLM errors, rate limits)

---

## 2. High-Level Architecture


┌─────────────────────────────────────────────────────────────┐
│ CLIENT                                                      │
│ • Submits research topic via HTTP POST                      │
│ • Polls task status endpoint for progress and final report  │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│ API Gateway Layer (FastAPI)                                 │
│ • Validates incoming request schema                         │
│ • Enqueues asynchronous research task                       │
│ • Returns 202 Accepted + task tracking ID                   │
│ • Exposes liveness and readiness health probes              │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│ Broker, Result Backend & Cache (Redis)                      │
│ • Persistent Celery task queue & worker state store         │
│ • Idempotent report cache with 24-hour TTL                  │
│ • Bounded list of recently researched topics                │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│ Asynchronous Worker Layer (Celery)                          │
│ • Pulls tasks sequentially (fair dispatch)                  │
│ • Checks Redis cache before running agent                   │
│ • Publishes stage-by-stage progress updates                 │
│ • Retries transient failures with exponential backoff       │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│ Agentic Decision Loop                                       │
│ • Iteratively prompts LLM with tool definitions & state     │
│ • LLM selects next action: search_web / read_article / stop │
│ • Guardrails: max-step cap (8), URL & query deduplication,  │
│   forced-read override on repeat searches, fallback path    │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│ Report Synthesis Layer                                      │
│ • Compiles extracted evidence under strict context caps     │
│ • Enforces inline source URL citations for key claims       │
│ • Refuses unsupported sections ("Insufficient data")        │
│ • Records prompt/completion token usage for cost auditing   │
└─────────────────────────────────────────────────────────────┘

## 3. Component Design

### 3.1 API Layer (FastAPI)

**Responsibilities:**
- Accept incoming research topic submissions
- Enforce request validation rules at the system boundary
- Enqueue background jobs and return a tracking identifier (`202 Accepted`)
- Expose a polling endpoint mapping internal worker states (`PENDING`, `STARTED`, `SUCCESS`, `FAILURE`) into clean client statuses (`queued`, `running`, `completed`, `failed`)
- Provide separate liveness and readiness probes (verifying Redis reachability)

**Why Asynchronous Execution Instead of In-Process Background Tasks?**
- End-to-end research takes roughly 30–60 seconds, which is generally too slow for a synchronous HTTP request.
- In-process background tasks do not survive server restarts, lack built-in retry policies, and cannot scale across separate worker processes.
- Using a dedicated task queue persists jobs in Redis, enables exponential-backoff retries, and allows independent horizontal scaling of API and worker nodes.

### 3.2 Worker Execution & Idempotency (Celery + Redis)

**Reliability Configuration:**
- **Late Acknowledgment:** Tasks are acknowledged only after completion so a sudden worker crash automatically requeues the job.
- **Worker Loss Protection:** Hard worker terminations trigger task rejection and requeuing rather than silent job loss.
- **Fair Dispatch:** Workers prefetch one task at a time so long-running research jobs do not block queued requests.
- **Execution Time Bounds:** Soft and hard task time limits prevent runaway jobs from permanently occupying a worker slot.

**Idempotency & Caching:**
- Before launching the agent loop, the worker checks Redis for an existing report matching the normalized topic.
- Cache hits return immediately with zero LLM or search API spend and sub-second latency.

### 3.3 The Agent Loop

At each step, the LLM receives a compact summary of the current research state rather than raw unbounded chat history:
- Target research topic
- Current step number and remaining step budget
- Counts of searches executed and articles read
- List of queries already searched (to prevent repetition)
- List of URLs already read (to prevent duplicate fetches)
- Available unread URLs discovered from prior searches
- An urgency prompt when one step remains before the hard limit

**Built-In Loop Guardrails:**

| Guardrail | Failure Mode Prevented |
| :--- | :--- |
| **Max-step budget (default 8)** | Infinite tool-calling loops and runaway token spend |
| **URL deduplication** | Re-fetching and re-reading the same web page |
| **Query deduplication** | Repeating identical web searches |
| **Forced-read override** | Agent stalling in repeated search cycles when unread URLs exist |
| **LLM retry budget** | Transient API timeouts or malformed tool arguments |
| **Linear fallback pipeline** | Empty output if the LLM fails to select tools or terminates before gathering evidence |

### 3.4 External Tools (Web Search & Article Extraction)

Both tools enforce strict input/output schemas and follow a **non-raising contract**: instead of throwing unhandled exceptions that crash the worker, every tool returns a structured status flag alongside either clean data or a descriptive error reason.

- **Transient Retry Strategy:** Network timeouts and connection resets trigger exponential-backoff retries, while permanent HTTP errors (such as `403 Forbidden` or `404 Not Found`) fail fast so the agent can immediately pivot to another URL.
- **HTML Hygiene & Bounded Context:** Extracted web pages are stripped of scripts, stylesheets, navigation bars, headers, footers, and forms, normalized for whitespace, checked for minimum readable length, and truncated at a character ceiling with an explicit truncation marker.

### 3.5 Report Synthesis

- **Citation Grounding:** The synthesis prompt instructs the model to attach explicit source URLs to key claims so every statement can be verified.
- **Anti-Hallucination Refusal Path:** If the gathered sources lack evidence for a requested section, the model is instructed to state `"Insufficient data"` rather than extrapolate.
- **Context & Cost Governance:** Total source text is capped before synthesis to stay well within model context limits, and prompt/completion token counts are recorded in structured logs for cost auditing.

### 3.6 Shared Memory Layer (Redis)

- **Cross-Process Sharing:** Because the API server and Celery worker run as separate OS processes, Redis acts as the shared state store.
- **Bounded Storage:** Cached reports use a 24-hour Time-To-Live (TTL), and the recent-topics index is capped to a fixed maximum length, avoiding schema migrations or unbounded disk growth.

---

## 4. Design Decisions & Tradeoffs

| Decision | Chosen Approach | Alternative Considered | Tradeoff Accepted |
| :--- | :--- | :--- | :--- |
| **Inference Provider** | Groq-hosted open-weight LLM with native tool calling | OpenAI GPT-4o | Smaller model selection in exchange for ~1–2s step latency and substantially lower per-report cost |
| **Agent Orchestration** | Custom loop over standard function-calling APIs | LangChain / LangGraph | Slightly more explicit orchestration code in exchange for full transparency, zero framework abstraction leaks, and lighter dependencies |
| **Task Execution** | Celery + Redis | FastAPI `BackgroundTasks` | Operational overhead of running Redis in exchange for crash recovery, retries, and multi-worker scaling |
| **State Storage** | Redis with 24h TTL | SQLite / PostgreSQL | Ephemeral rather than permanent history in exchange for $O(1)$ lookups, native TTL expiration, and zero extra infrastructure |
| **Step Budget** | Default cap of 8 steps | 4 steps or 15+ steps | Empirically allows 2–3 searches and 3–4 article reads while preventing runaway cost on ambiguous topics |

---

## 5. Failure Handling

The architecture assumes partial external failures are routine rather than exceptional:

1. **Blocked or Dead Web Pages (`403` / `404`):** During benchmark evaluation across 20 article fetches, two URLs failed (one anti-bot `403` block and one stale `404` link). Because the reader tool returned a structured failure status instead of raising, the agent observed the error in its next state summary and selected alternative URLs, completing all 10 benchmark topics.
2. **Transient LLM Errors:** Individual decision calls retry up to 3 times on API errors. If all retries fail, execution transitions seamlessly to a deterministic single-search, single-read fallback pipeline so the user still receives a cited summary.
3. **Zero-Evidence Termination:** If the LLM invokes `finish` prematurely without reading any sources, the system intercepts the empty state and runs the fallback pipeline before synthesis.
4. **Infrastructure Restarts:** Redis persistence combined with Celery late acknowledgments ensures queued or in-flight tasks survive process restarts without silent drops.

---

## 6. Evaluation Methodology

### Benchmark Setup
Evaluated across a curated set of **10 topics** spanning AI/ML, data engineering, MLOps, and AI ethics.

### Recorded Metrics (2026-09-29 Run)

| Metric | Result | What It Measures |
| :--- | :--- | :--- |
| **Success Rate** | 100% (10/10) | Percentage of topics producing a valid, non-empty report |
| **Average Latency** | 59.28s | End-to-end wall-clock runtime per research task |
| **Average Cost** | ~$0.00153 | Estimated inference spend per report based on token usage |
| **Keyword Coverage** | 90% | Fraction of expected domain terms present in the final output |
| **Citation Density** | 21.2 / report | Average count of explicit `(source: <url>)` attributions per report |
| **Report Length** | 6,189 chars | Average length of generated output |

### Metric Rationale & Limitations
- Deterministic metrics (keyword recall, citation count, latency, and cost) provide fast, reproducible regression checks without introducing LLM-as-a-judge variance or extra API spend.
- **Known Limitation:** Keyword coverage verifies topical breadth rather than prose coherence or factual faithfulness; adding sampled human or LLM-judge faithfulness scoring is a planned next step.

---

## 7. Known Limitations & Roadmap

### Current Limitations
- **HTML-Only Extraction:** Binary documents (PDFs), images, and JavaScript-rendered single-page apps are skipped.
- **No Token Streaming:** Reports are delivered as a single payload upon task completion rather than streamed incrementally.
- **Ephemeral Memory:** Research findings expire after 24 hours with no long-term semantic search across past reports.
- **No Per-IP Rate Limiting:** The API layer does not yet throttle bursts from individual clients.

### Planned Improvements
- **Short-Term:** Add per-IP rate limiting, Server-Sent Events (SSE) progress/token streaming, and an endpoint to browse cached recent topics.
- **Medium-Term:** Support PDF parsing/OCR, introduce a cross-encoder reranker to prioritize high-signal search results before fetching full pages, and add hybrid retrieval (BM25 + vector search).
- **Long-Term:** Split research into specialized sub-agents (search planner, deep reader, verifier/synthesizer), persist long-term knowledge in a vector database (`pgvector` or Pinecone), and route simple queries to smaller, faster models.
