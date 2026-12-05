<div align="center">

# UniFinder AI — Multi-Agent Higher-Education, Scholarship & Immigration Intelligence

**An autonomous LangGraph multi-agent platform that turns a student's CV or study goals into verified university matches, live scraped admissions data, student reviews, scholarship opportunities, post-study work visa roadmaps, and career ROI forecasts.**

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Render-46E3B7?style=flat-square&logo=render&logoColor=1E242B)](https://unifinder-multi-agent.onrender.com/)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-0D5C75?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-1E242B?style=flat-square)](https://langchain-ai.github.io/langgraph/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Cloud%20Ready-336791?style=flat-square&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg?style=flat-square)](LICENSE)

**[Live Application: unifinder-multi-agent.onrender.com](https://unifinder-multi-agent.onrender.com/)**

<br/>

<img src="docs/images/ui-desktop.png" alt="UniFinder AI Desktop Interface" width="760" />

</div>

---

## Production Engineering & Evaluation

- **Authentication**: PBKDF2-HMAC-SHA256 password hashing + HS256 JWT tokens ([auth.py](auth.py), `/api/auth/register`, `/api/auth/login`, `/api/auth/me`).
- **PostgreSQL & Checkpointing**: Dual-mode PostgreSQL / SQLite persistence ([database.py](database.py)) + `PostgresSaver` with `psycopg_pool.ConnectionPool` keepalives ([backend.py](backend.py)).
- **Async APIs**: Non-blocking FastAPI routes (`await asyncio.to_thread` / `run_unifinder_agent_async` + SSE streaming) ([app.py](app.py)).
- **Docker & Cloud Deployment**: Production multi-container `Dockerfile` + `docker-compose.yml` (FastAPI + PostgreSQL 16) and Render Blueprint ([render.yaml](render.yaml)).
- **CI/CD**: Automated GitHub Actions workflow ([.github/workflows/ci-cd.yml](.github/workflows/ci-cd.yml)) running syntax checks, `pytest`, evaluation benchmarks, Docker builds, and Render deploy hooks.
- **Logging, Tracing & Metrics**: Structured JSON logging with per-request `X-Trace-ID` correlation, LangSmith tracing, and live latency/cost stats at `/api/metrics` ([observability.py](observability.py)).
- **Retry, Fallback, Rate Limiting & Error Handling**: Jittered exponential-backoff retries ([retry_utils.py](retry_utils.py)) cascading across Groq → Gemini → Mistral → Cohere → Rule-Based fallback, sliding-window per-IP rate limiting returning `429` + `Retry-After` ([rate_limiter.py](rate_limiter.py)), and structured `422`/`500` error handlers.
- **60-Scenario Agent Evaluation**: Reproducible benchmark ([evals/run_eval.py](evals/run_eval.py), [evals/eval_dataset.json](evals/eval_dataset.json)) with observed metrics in [evals/EVALUATION_REPORT.md](evals/EVALUATION_REPORT.md).

---

## Why UniFinder AI?

International students applying for **BSc, MSc, or PhD** degrees face fragmented data across university portals, scholarship feeds, visa rulebooks, and student forums. **UniFinder AI** solves this with a **dual-stage parallel LangGraph multi-agent architecture**:

- **Parallel Discovery**: Queries the **Univs.com Public Catalogue API** (22,900+ institutes), **StudyPortals**, **DuckDuckGo Web Intelligence**, and a **curated PostgreSQL/SQLite database** concurrently.
- **Official Website Admissions Subgraph**: A compiled LangGraph subgraph (`official_site_subgraph`) crawls target university websites to extract **tuition, IELTS/TOEFL minimums, GPA cutoffs, deadlines, intakes, and programs**.
- **CV-Driven Search & Corrective RAG (C-RAG)**: Upload a PDF/DOCX/TXT CV or transcript—chunks and extracted profile facts (`GPA`, `IELTS`, `Major`, `Skills`, `Recommended Degree`) persist in **online PostgreSQL** (`session_documents`) and automatically drive university & program search.
- **Attribution-Compliant Live Scholarships**: Combines **Verified Open** government portals with **Newly Discovered** records from **Worldwide Scholarships RSS** and **Open Scholarships JSON (CC-BY-4.0)**, preserving original links and attribution.
- **Resilient 4-Provider Free LLM Fallback**: Automatically cascades across **Groq → Google Gemini → Mistral AI → Cohere** on rate limits or failures.
- **Privacy-First Exit Wipe**: 1-to-1 chat thread & session binding with one-click **`End Chat & Wipe Data`** (or auto-wipe on tab exit) that purges threads, messages, CVs, shortlists, and LangGraph checkpoints.

---

## UI Screenshots

<div align="center">

### Desktop View
![UniFinder AI Desktop Interface](docs/images/ui-desktop.png)

### Mobile View
![UniFinder AI Mobile Interface](docs/images/ui-mobile.png)

</div>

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
├── app.py                          # FastAPI server, REST APIs & SSE streaming
├── backend.py                      # LangGraph 15-node parallel workflow & 4-LLM fallback
├── database.py                     # Dual-mode PostgreSQL / SQLite persistence & exit wipe
├── guardrails.py                   # Prompt-injection guardrails, eligibility & HITL triggers
├── run.py                          # Interactive launcher with smart port fallback
├── test_app.py                     # End-to-end verification suite
├── requirements.txt                # Python dependencies
├── render.yaml & Procfile          # 1-click Render cloud deployment configs
├── DEPLOYMENT_RENDER.md            # Render + PostgreSQL deployment guide
├── docs/
│   └── ARCHITECTURE.md             # Deep-dive technical architecture documentation
├── tools/
│   ├── univs_tool.py               # Univs.com Public Catalogue REST API integration
│   ├── mastersportal_tool.py       # StudyPortals (Masters/Bachelors/PhD) scraper
│   ├── university_scraper_tool.py  # Official university site crawler & LangGraph subgraph
│   ├── reviews_tool.py             # Reddit RSS + forum student/alumni reviews extractor
│   ├── country_job_intel_tool.py   # Country economics & subject sponsored-visa intelligence
│   ├── scholarship_feeds_tool.py   # Worldwide Scholarships RSS + Open Scholarships JSON
│   ├── opportunities_tool.py       # Unified Verified Open & Newly Discovered scholarships
│   ├── rag_engine.py               # Online DB-backed C-RAG & CV profile extraction
│   ├── pr_visa_tool.py             # Post-study work permit & PR feasibility engine
│   ├── career_roi_tool.py          # Starting salary & tuition payback ROI calculator
│   ├── living_cost_tool.py         # City living costs & currency converter
│   ├── sop_reviewer_tool.py        # Statement of Purpose evaluator
│   └── web_intelligence.py         # DuckDuckGo live web search & page reader
├── templates/
│   └── index.html                  # Ghost White, Cool Gray & Freezing Blue dashboard
└── static/
    ├── style.css                   # Responsive UI design system
    └── script.js                   # ChatGPT-style SSE client & interactive controllers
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

### 3. Run Locally
```bash
python run.py
```
Open **[http://127.0.0.1:8000](http://127.0.0.1:8000)**.

### 4. Deploy to Render (Free Tier)
See **[DEPLOYMENT_RENDER.md](DEPLOYMENT_RENDER.md)** for step-by-step instructions using `render.yaml` and free PostgreSQL.

---

## License

Released under the [MIT License](LICENSE).
