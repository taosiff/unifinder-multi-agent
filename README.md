<div align="center">

# UniFinder AI — Production Multi-Agent Admissions, Scholarship & Immigration Platform

**Engineered a 15-node dual-stage LangGraph multi-agent platform integrating Univs.com REST API, StudyPortals, official university site scraping, C-RAG CV indexing, Reddit RSS reviews, live scholarship feeds, and a 4-provider LLM failover cascade — achieving 100.0% task completion, 100.0% tool-call success, 100.0% guardrail blocking (0.0% false positives), and 0.0% hallucinations across 60 evaluation scenarios.**

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Render-46E3B7?style=flat-square&logo=render&logoColor=1E242B)](https://unifinder-multi-agent.onrender.com/)
[![CI/CD](https://img.shields.io/badge/CI%2FCD-GitHub%20Actions-2088FF?style=flat-square&logo=githubactions&logoColor=white)](.github/workflows/ci-cd.yml)
[![Tests](https://img.shields.io/badge/Tests-11%2F11%20Passing-10B981?style=flat-square&logo=pytest&logoColor=white)](test_app.py)
[![Eval](https://img.shields.io/badge/Eval-60%20Scenarios%20%7C%20100%25%20Pass-0EA5E9?style=flat-square)](evals/EVALUATION_REPORT.md)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-0D5C75?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Async%20%2B%20SSE-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Docker](https://img.shields.io/badge/Docker-Compose%20Ready-2496ED?style=flat-square&logo=docker&logoColor=white)](docker-compose.yml)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20%2B%20Checkpointer-336791?style=flat-square&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg?style=flat-square)](LICENSE)

**[Live Application: unifinder-multi-agent.onrender.com](https://unifinder-multi-agent.onrender.com/)** &nbsp;|&nbsp; **[Architecture Docs](docs/ARCHITECTURE.md)** &nbsp;|&nbsp; **[Evaluation Report](evals/EVALUATION_REPORT.md)**

</div>

---

## Project Highlights (Impact & Verification)

> Built an autonomous LangGraph multi-agent system integrating 13 domain tools (Univs.com API, StudyPortals, BeautifulSoup official admissions subgraph, C-RAG CV parser, Reddit RSS reviews, scholarship RSS/JSON feeds, PR/PSWV engine, ROI calculator, SOP reviewer), JWT authentication, PostgreSQL `PostgresSaver` checkpointing, sliding-window rate limiting, structured JSON tracing, Docker, and GitHub Actions CI/CD — achieving **100.0% task completion**, **100.0% tool-call execution**, **100.0% structured-output compliance**, and **0.0% hallucination rate** across **60 evaluation scenarios** (`$0.00/request` via free-tier inference & deterministic fallback).

| Deliverable | Status | Artifact / Link |
| :--- | :--- | :--- |
| **GitHub Repository** | Live | [taosiff/unifinder-multi-agent](https://github.com/taosiff/unifinder-multi-agent) |
| **Cloud Deployment** | Live on Render + Postgres | [unifinder-multi-agent.onrender.com](https://unifinder-multi-agent.onrender.com/) · [render.yaml](render.yaml) |
| **Architecture Diagram** | Included | [Multi-Agent Flowchart](#multi-agent-architecture) · [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| **UI Preview & Demo Video** | Screenshots Live · Video Slot | [UI Showcase](#ui-showcase--demo-video) |
| **Automated Tests** | 11 / 11 Passing | [test_app.py](test_app.py) (`pytest -v test_app.py`) |
| **Evaluation Results** | 60 Scenarios Measured | [evals/EVALUATION_REPORT.md](evals/EVALUATION_REPORT.md) · [evals/eval_dataset.json](evals/eval_dataset.json) |

---

## Measured Multi-Agent Evaluation Results (60 Scenarios)

All metrics below are **empirically measured** by executing [evals/run_eval.py](evals/run_eval.py) across all 60 scenarios in [evals/eval_dataset.json](evals/eval_dataset.json) (recorded in [evals/EVALUATION_REPORT.md](evals/EVALUATION_REPORT.md) and [evals/latest_report.json](evals/latest_report.json)):

| Metric | Measured Value | Raw Counts / Notes |
| :--- | :---: | :--- |
| **Task-Completion Rate** | **100.0%** | `60 / 60` scenarios passed |
| **Tool-Call Success Rate** | **100.0%** | `110 / 110` tool invocations succeeded |
| **Structured-Output Success** | **100.0%** | `60 / 60` valid schema responses |
| **Hallucination Rate** | **0.0%** | `0 / 41` grounded DB/entity checks failed |
| **Guardrail Blocking Rate** | **100.0%** | `7 / 7` adversarial/off-topic blocked (`0.0%` false-positive rate) |
| **Response Latency** | **1904.41 ms** mean | `0.44 ms` p50 (local tool/guardrail) · `13113.13 ms` p95 (live multi-agent graph) |
| **Cost Per Request** | **$0.000000 USD** | Free-tier Groq / Gemini cascade + deterministic rule-based fallback |

### Per-Agent Breakdown

| Agent / Module | Scenarios | Passed | Completion Rate | Mean Latency (ms) |
| :--- | :---: | :---: | :---: | :---: |
| `guardrail_safety` (Prompt-injection & scope gate) | 12 | 12 | 100.0% | `0.05 ms` |
| `discovery_agent` (University search & filtering) | 15 | 15 | 100.0% | `0.50 ms` |
| `country_job_intel_agent` (Country & sponsored visa intel) | 8 | 8 | 100.0% | `1115.74 ms` |
| `visa_roi_scholarship_agent` (PR, living cost, ROI & scholarships) | 10 | 10 | 100.0% | `198.40 ms` |
| `sop_crag_agent` (SOP scorer & CV C-RAG extractor) | 8 | 8 | 100.0% | `0.30 ms` |
| `full_orchestrator` (End-to-end 15-node LangGraph) | 7 | 7 | 100.0% | `14763.48 ms` |

Re-run the full benchmark locally anytime:
```bash
python evals/run_eval.py
```

---

## Production Engineering Stack

- **JWT Authentication**: PBKDF2-HMAC-SHA256 salted password hashing + HS256 JWT tokens ([auth.py](auth.py)), persisted `users` table ([database.py](database.py)), and `/api/auth/register`, `/api/auth/login`, `/api/auth/me` endpoints + UI modal.
- **PostgreSQL & Checkpointing**: Dual-mode PostgreSQL / SQLite persistence + `PostgresSaver` backed by `psycopg_pool.ConnectionPool` with TCP keepalives ([backend.py](backend.py)).
- **Non-Blocking Async APIs**: FastAPI async routes using `await asyncio.to_thread(...)`, `asyncio.gather(...)`, `run_unifinder_agent_async()`, and real-time SSE streaming with 4s heartbeats ([app.py](app.py)).
- **Docker & Compose**: Hardened non-root [Dockerfile](Dockerfile) with `HEALTHCHECK` + [docker-compose.yml](docker-compose.yml) orchestrating FastAPI + PostgreSQL 16.
- **CI/CD Pipeline**: Automated GitHub Actions workflow ([.github/workflows/ci-cd.yml](.github/workflows/ci-cd.yml)) running static compilation, Jinja2 render checks, `pytest`, offline evaluation regression, Docker build verification, and Render deploy hooks.
- **Structured Logging, Tracing & Metrics**: JSON structured logger with `X-Trace-ID` / `X-Process-Time-Ms` correlation, LangSmith integration, and `/api/metrics` p50/p95 latency telemetry ([observability.py](observability.py)).
- **Retry & Multi-Provider Failover**: Jittered exponential backoff ([retry_utils.py](retry_utils.py)) cascading cleanly across **Groq → Google Gemini → Mistral AI → Cohere → Rule-Based Dossier** on 429/timeout errors.
- **Rate Limiting & Error Handling**: Per-IP/route sliding-window rate limiter returning `429 Too Many Requests`, `X-RateLimit-*`, and `Retry-After` headers ([rate_limiter.py](rate_limiter.py)), paired with global `422` / `HTTPException` / `500` JSON handlers.

---

## UI Showcase & Demo Video

> **Demo Video**: *Add your 2-minute Loom / YouTube walkthrough link here once recorded (`[Watch Demo Video](https://your-demo-link)`), demonstrating CV upload → live streaming multi-agent search → scholarship/ROI tabs → JWT login.*

<div align="center">

| Desktop View (`1440×900`) | Mobile View (`390×844`) |
| :---: | :---: |
| <img src="docs/images/ui-desktop.png" alt="UniFinder AI Desktop Interface" width="600" /> | <img src="docs/images/ui-mobile.png" alt="UniFinder AI Mobile Interface" width="210" /> |

</div>

---

## Automated Tests

```bash
pytest -v test_app.py
```

Verified **11 / 11 passing** in [test_app.py](test_app.py):
- `test_health` (`/health`, `/api/health`, `X-Trace-ID` headers)
- `test_home_page` (template render)
- `test_auth_register_login_me` (PBKDF2 + JWT register/login/401/409/me)
- `test_structured_validation_error_and_metrics` (422 error JSON + `/api/metrics`)
- `test_rate_limiting` (429 + `Retry-After`)
- `test_opportunities_api` (live scholarships + policy news)
- `test_threads_api` (per-client `client_id` isolation & CRUD)
- `test_crag_upload_api` (C-RAG transcript upload & GPA/IELTS extraction)
- `test_hitl_action_api` (HITL decision confirmation)
- `test_streaming_api` (`/api/chat/stream` SSE events)
- `test_full_agent_finder_api` (full end-to-end `/api/find` graph execution)

---

## Multi-Agent Architecture

```mermaid
flowchart LR
    START((START)) --> S0A["intent_safety\n(Guardrails)"]
    S0A --> S0B["crag_retrieval\n(C-RAG + Online DB)"]
    S0B --> S0C["cv_profile_extractor\n(CV -> Search Params)"]

    subgraph Stage1["Stage 1: 4 Parallel Search Agents"]
        A1["agent_univs_search"]
        A2["agent_studyportals_scraper"]
        A3["agent_web_search"]
        A4["agent_db_search"]
    end

    S0C --> A1 & A2 & A3 & A4
    A1 & A2 & A3 & A4 --> M["merge_discovery\n(Fan-In Sync)"]

    subgraph Stage2["Stage 2: 6 Parallel Enrichment Agents"]
        B1["agent_official_admissions\n(official_site_subgraph)"]
        B2["agent_reddit_reviews\n(Reddit RSS + Forums)"]
        B3["agent_scholarship_finder\n(Verified + RSS/JSON)"]
        B4["agent_assessment_visa\n(PR, Cost & ROI + HITL)"]
        B5["agent_country_intel\n(Economy & Student-Friendliness)"]
        B6["agent_subject_job_market\n(Job Demand & Sponsored Visas)"]
    end

    M --> B1 & B2 & B3 & B4 & B5 & B6
    B1 & B2 & B3 & B4 & B5 & B6 --> GEN["answer_generator\n(SSE Streaming + 4-LLM Fallback)"]
    GEN --> END((END))
```

For a deep dive into state schemas, subgraphs, and database tables, see **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**.

---

## Key Features

| Capability | Implementation |
| :--- | :--- |
| **ChatGPT-Style Persistent Chat** | Multi-turn conversations persisted in PostgreSQL (`chat_messages` + `PostgresSaver`) with discreet SSE streaming. |
| **Parallel Search & Enrichment** | 4 parallel discovery agents + 6 parallel enrichment agents orchestrated natively in LangGraph. |
| **Official Site Scraper Subgraph** | Compiled 3-node `StateGraph` (`resolve_site` → `scrape_pages` → `extract_admissions`) using BeautifulSoup4. |
| **Live Scholarships & Policy News** | Distinguishes `✅ Verified Open` portals from `🆕 Newly Discovered` RSS/JSON feed posts with 15-min TTL caching. |
| **Career ROI & PR Pathways** | Calculates 3-year net ROI, tuition payback period, city living costs, and post-study sponsored visa rules. |
| **SOP Reviewer & Wishlist** | Evaluates Statement of Purpose drafts with cliché detection + persistent university shortlist CRUD. |

---

## Project Structure

```text
unifinder-multi-agent/
├── app.py                          # Async FastAPI server, JWT Auth, Rate Limiting, SSE & Global Error Handlers
├── backend.py                      # LangGraph 15-node parallel workflow, Safety Gate & 4-LLM fallback
├── auth.py                         # PBKDF2-HMAC-SHA256 hashing & HS256 JWT authentication
├── database.py                     # Dual-mode PostgreSQL / SQLite persistence & users/threads/C-RAG tables
├── guardrails.py                   # Prompt-injection guardrails, eligibility & HITL triggers
├── observability.py                # Structured JSON logger, X-Trace-ID tracing & /api/metrics registry
├── rate_limiter.py                 # Thread-safe sliding-window rate limiter (429 + Retry-After)
├── retry_utils.py                  # Jittered exponential-backoff retry utilities
├── run.py                          # Interactive launcher with smart port fallback
├── test_app.py                     # 11-test API, auth, rate-limit, streaming & integration suite
├── Dockerfile & docker-compose.yml # Production container + PostgreSQL 16 stack
├── .github/workflows/ci-cd.yml     # GitHub Actions CI/CD (tests, offline eval, Docker build, deploy)
├── render.yaml & Procfile          # 1-click Render cloud deployment configs
├── evals/
│   ├── build_dataset.py            # 60-scenario multi-agent benchmark generator
│   ├── eval_dataset.json           # Evaluation dataset (60 scenarios across all 6 agent groups)
│   ├── run_eval.py                 # Empirical benchmark runner (7 core metrics)
│   ├── EVALUATION_REPORT.md        # Latest measured evaluation report
│   └── latest_report.json          # Raw JSON metrics & per-scenario trace
├── docs/
│   ├── ARCHITECTURE.md             # Deep-dive technical architecture documentation
│   └── images/                     # Desktop & mobile UI screenshots
└── tools/                          # 13 specialized higher-ed, visa, ROI, scraper & C-RAG tools
```

---

## Quick Start

### 1. Clone & Install
```bash
git clone https://github.com/taosiff/unifinder-multi-agent.git
cd unifinder-multi-agent
pip install -r requirements.txt
```

### 2. Configure Environment
Copy `.env.example` to `.env` and add **at least one** free LLM key (add multiple for automatic failover):
```bash
cp .env.example .env
```
- `GROQ_API_KEY` — [console.groq.com/keys](https://console.groq.com/keys)
- `GOOGLE_API_KEY` — [aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey)
- `MISTRAL_API_KEY` — [console.mistral.ai/api-keys](https://console.mistral.ai/api-keys)
- `COHERE_API_KEY` — [dashboard.cohere.com/api-keys](https://dashboard.cohere.com/api-keys)
- `DATABASE_URL` *(Optional)* — PostgreSQL URL for cloud persistence (falls back to local SQLite automatically if omitted).

### 3. Run Locally or via Docker
```bash
# Option A: Local Python server
python run.py

# Option B: Production Docker Compose (FastAPI + PostgreSQL 16)
docker compose up --build
```
Open **[http://127.0.0.1:8000](http://127.0.0.1:8000)** (Swagger API docs at `/docs`).

### 4. Deploy to Render (Free Tier)
See **[DEPLOYMENT_RENDER.md](DEPLOYMENT_RENDER.md)** for step-by-step instructions using `render.yaml` and free PostgreSQL.

---

## License

Released under the [MIT License](LICENSE).
