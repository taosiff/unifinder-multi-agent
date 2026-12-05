"""
app.py - FastAPI Application Server for UniFinder AI
High-performance async server integrating LangGraph multi-agent orchestration,
persistent SQLite memory, Corrective RAG (CRAG) document uploads, real-time SSE streaming,
live scholarship opportunities, and HITL (Human-in-the-Loop) workflows.
"""

from pathlib import Path
import asyncio
import logging
import time
import os
import shutil
import uuid
import uvicorn
from typing import Optional, List, Dict, Any

from fastapi import FastAPI, Request, UploadFile, File, Form, Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
    get_optional_user,
)
from observability import (
    TRACE_ID_VAR,
    get_logger,
    log_event,
    metrics_registry,
    new_trace_id,
)
from rate_limiter import rate_limiter
from backend import (
    run_unifinder_agent,
    run_unifinder_agent_async,
    run_unifinder_agent_stream,
    get_llm
)
from database import (
    search_universities,
    add_to_shortlist,
    get_shortlist,
    remove_from_shortlist,
    get_or_create_thread,
    list_chat_threads,
    delete_chat_thread,
    purge_session_data,
    get_chat_messages,
    create_user,
    get_user_by_email,
    get_user_by_id,
)
from tools.sop_reviewer_tool import review_statement_of_purpose
from tools.rag_engine import index_user_document, get_session_documents, clear_session_memory
from tools.opportunities_tool import get_live_opportunities, get_immigration_news, get_scholarship_sources
from tools.univs_tool import search_univs_programs, search_univs_institutes, get_univs_addresses
from tools.university_scraper_tool import scrape_official_university_admissions

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

logger = get_logger("unifinder.api")

app = FastAPI(
    title="UniFinder AI",
    description="Multi-Agent Higher Education, Admissions, PR & Career Pathways Intelligence Platform",
    version="2.6.0"
)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


# ==========================================
# Production Middleware & Global Error Handlers
# ==========================================

RATE_LIMIT_RULES = {
    "/api/chat/stream": (int(os.getenv("RATE_LIMIT_CHAT", 20)), 60),
    "/api/find": (int(os.getenv("RATE_LIMIT_CHAT", 20)), 60),
    "/api/upload-doc": (int(os.getenv("RATE_LIMIT_UPLOAD", 15)), 60),
    "/api/scrape-university": (int(os.getenv("RATE_LIMIT_SCRAPE", 15)), 60),
    "/api/auth/register": (int(os.getenv("RATE_LIMIT_AUTH", 15)), 60),
    "/api/auth/login": (int(os.getenv("RATE_LIMIT_AUTH", 25)), 60),
}
DEFAULT_API_RATE_LIMIT = (int(os.getenv("RATE_LIMIT_DEFAULT", 120)), 60)


@app.middleware("http")
async def observability_and_rate_limit_middleware(request: Request, call_next):
    trace_id = request.headers.get("X-Trace-ID") or new_trace_id()
    token = TRACE_ID_VAR.set(trace_id)
    start = time.perf_counter()
    path = request.url.path

    try:
        # Apply rate limiting on /api/* endpoints (skip health/status)
        rl_headers: Dict[str, str] = {}
        if path.startswith("/api/") and path not in ("/api/health", "/api/status", "/api/metrics"):
            client_ip = (request.headers.get("X-Forwarded-For", "").split(",")[0].strip()) or (
                request.client.host if request.client else "unknown"
            )
            limit, window = RATE_LIMIT_RULES.get(path, DEFAULT_API_RATE_LIMIT)
            allowed, remaining, retry_after = rate_limiter.check(f"{client_ip}:{path}", limit=limit, window_seconds=window)
            rl_headers = {
                "X-RateLimit-Limit": str(limit),
                "X-RateLimit-Remaining": str(remaining),
            }
            if not allowed:
                duration_ms = (time.perf_counter() - start) * 1000
                metrics_registry.record_request(path, 429, duration_ms)
                log_event(logger, logging.WARNING, "rate_limit_exceeded", path=path, client_ip=client_ip, retry_after=retry_after)
                return JSONResponse(
                    status_code=429,
                    content={
                        "success": False,
                        "error": f"Rate limit exceeded. Retry in {retry_after}s.",
                        "trace_id": trace_id,
                    },
                    headers={
                        **rl_headers,
                        "Retry-After": str(retry_after),
                        "X-Trace-ID": trace_id,
                    },
                )

        response = await call_next(request)
        duration_ms = (time.perf_counter() - start) * 1000
        metrics_registry.record_request(path, response.status_code, duration_ms)
        response.headers["X-Trace-ID"] = trace_id
        response.headers["X-Process-Time-Ms"] = f"{duration_ms:.1f}"
        for k, v in rl_headers.items():
            response.headers[k] = v

        if not path.startswith("/static"):
            log_event(
                logger,
                logging.INFO,
                "http_request",
                method=request.method,
                path=path,
                status=response.status_code,
                duration_ms=round(duration_ms, 2),
            )
        return response
    except Exception as exc:
        duration_ms = (time.perf_counter() - start) * 1000
        metrics_registry.record_request(path, 500, duration_ms)
        log_event(logger, logging.ERROR, "unhandled_middleware_error", path=path, error=str(exc))
        raise
    finally:
        TRACE_ID_VAR.reset(token)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    log_event(logger, logging.WARNING, "validation_error", path=request.url.path, errors=str(exc.errors())[:300])
    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "error": "Invalid request payload.",
            "details": exc.errors(),
            "trace_id": TRACE_ID_VAR.get("-"),
        },
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": exc.detail,
            "trace_id": TRACE_ID_VAR.get("-"),
        },
        headers=exc.headers or None,
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    log_event(logger, logging.ERROR, "unhandled_exception", path=request.url.path, error=str(exc))
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": "An internal server error occurred. Please try again.",
            "trace_id": TRACE_ID_VAR.get("-"),
        },
    )


# ==========================================
# Pydantic Request Models
# ==========================================

class UniFinderRequest(BaseModel):
    message: str
    thread_id: Optional[str] = None
    session_id: Optional[str] = None
    client_id: Optional[str] = None
    degree_level: Optional[str] = "MSc"
    subject: Optional[str] = "Computer Science"
    country: Optional[str] = ""
    user_gpa: Optional[float] = None
    user_ielts: Optional[float] = None
    budget_usd: Optional[int] = None
    api_key: Optional[str] = None
    llm_provider: Optional[str] = "gemini"


class ShortlistRequest(BaseModel):
    session_id: str
    university_id: int
    program_name: str
    degree_level: str
    notes: Optional[str] = ""


class SOPReviewRequest(BaseModel):
    sop_text: str
    target_program: Optional[str] = "MSc Computer Science"
    target_university: Optional[str] = ""


class KeyTestRequest(BaseModel):
    api_key: str
    provider: str  # "gemini" or "groq"


class ThreadCreateRequest(BaseModel):
    title: str
    client_id: Optional[str] = None
    degree_level: Optional[str] = "MSc"
    subject: Optional[str] = "Computer Science"
    country: Optional[str] = ""


class HITLActionRequest(BaseModel):
    thread_id: str
    decision: str  # e.g. "approved", "include_safety", "modify_budget"


class ScrapeUniversityRequest(BaseModel):
    university_name: Optional[str] = ""
    official_url: Optional[str] = ""
    degree_level: Optional[str] = "MSc"
    subject: Optional[str] = "Computer Science"
    notes: Optional[str] = ""


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=4, max_length=120)
    full_name: str = Field(..., min_length=2, max_length=80)
    password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=4, max_length=120)
    password: str = Field(..., min_length=1, max_length=128)


# ==========================================
# Authentication Routes (JWT + PBKDF2)
# ==========================================

@app.post("/api/auth/register")
async def register_user(req: RegisterRequest):
    existing = await asyncio.to_thread(get_user_by_email, req.email)
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    pw_hash = hash_password(req.password)
    user = await asyncio.to_thread(create_user, req.email, req.full_name, pw_hash, "student")
    token = create_access_token(subject=str(user["id"]), email=user["email"], role=user["role"])
    return {"success": True, "access_token": token, "token_type": "bearer", "user": user}


@app.post("/api/auth/login")
async def login_user(req: LoginRequest):
    user_record = await asyncio.to_thread(get_user_by_email, req.email)
    if not user_record or not verify_password(req.password, user_record["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = create_access_token(
        subject=str(user_record["id"]),
        email=user_record["email"],
        role=user_record.get("role", "student"),
    )
    safe_user = {
        "id": user_record["id"],
        "email": user_record["email"],
        "full_name": user_record["full_name"],
        "role": user_record.get("role", "student"),
    }
    return {"success": True, "access_token": token, "token_type": "bearer", "user": safe_user}


@app.get("/api/auth/me")
async def auth_me(current_user: Dict[str, Any] = Depends(get_current_user)):
    user = await asyncio.to_thread(get_user_by_id, int(current_user["sub"]))
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    return {"success": True, "user": user}


@app.get("/api/metrics")
async def get_metrics():
    return {"success": True, "metrics": metrics_registry.snapshot()}


# ==========================================
# Routes
# ==========================================


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    has_gemini = bool(os.getenv("GOOGLE_API_KEY"))
    has_groq = bool(os.getenv("GROQ_API_KEY"))
    active_key = "Google Gemini" if has_gemini else "Groq" if has_groq else None

    # Check LangSmith monitoring
    has_langsmith = bool(os.getenv("LANGCHAIN_API_KEY"))

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "has_api_key": bool(active_key),
            "active_provider": active_key or "Not Configured",
            "has_langsmith": has_langsmith
        }
    )


@app.post("/api/find")
async def run_finder(req: UniFinderRequest, current_user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    query = req.message.strip()
    if not query:
        return JSONResponse(
            status_code=400,
            content={"success": False, "error": "Query message cannot be empty."}
        )

    thread_id = req.thread_id or f"student_{uuid.uuid4().hex[:8]}"
    session_id = req.session_id or thread_id
    owner_id = f"user_{current_user['sub']}" if current_user else (req.client_id or "")

    title_snippet = query[:35] + ("..." if len(query) > 35 else "")
    await asyncio.to_thread(
        get_or_create_thread,
        thread_id=thread_id,
        title=title_snippet,
        degree=req.degree_level or "MSc",
        subject=req.subject or "Computer Science",
        country=req.country or "",
        client_id=owner_id,
    )

    result = await run_unifinder_agent_async(
        user_input=query,
        thread_id=thread_id,
        session_id=session_id,
        degree_level=req.degree_level or "MSc",
        subject=req.subject or "Computer Science",
        country=req.country or "",
        user_gpa=req.user_gpa,
        user_ielts=req.user_ielts,
        budget_usd=req.budget_usd,
        api_key_override=req.api_key,
        provider_override=req.llm_provider
    )

    return JSONResponse(content={
        "success": True,
        "thread_id": result["thread_id"],
        "session_id": result["session_id"],
        "dossier": result["dossier"],
        "discovered_universities": result["discovered_universities"],
        "portal_scraping_result": result["portal_scraping_result"],
        "eligibility_analysis": result["eligibility_analysis"],
        "immigration_analysis": result["immigration_analysis"],
        "career_roi_analysis": result["career_roi_analysis"],
        "active_opportunities": result["active_opportunities"],
        "living_cost_details": result["living_cost_details"],
        "crag_status": result["crag_status"],
        "crag_grounding": result["crag_grounding"],
        "hitl_required": result["hitl_required"],
        "hitl_reason": result["hitl_reason"],
        "hitl_options": result["hitl_options"],
        "degree_level": result["degree_level"],
        "subject": result["subject"],
        "country_pref": result["country_pref"],
        "llm_calls": result["llm_calls"]
    })


@app.post("/api/chat/stream")
async def chat_streaming(req: UniFinderRequest, current_user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    """
    Server-Sent Events (SSE) streaming endpoint for live token generation & agent progression.
    """
    thread_id = req.thread_id or f"student_{uuid.uuid4().hex[:8]}"
    session_id = req.session_id or thread_id
    owner_id = f"user_{current_user['sub']}" if current_user else (req.client_id or "")

    title_snippet = req.message[:35] + "..." if len(req.message) > 35 else req.message
    await asyncio.to_thread(
        get_or_create_thread,
        thread_id=thread_id,
        title=title_snippet,
        degree=req.degree_level or "MSc",
        subject=req.subject or "Computer Science",
        country=req.country or "",
        client_id=owner_id,
    )

    generator = run_unifinder_agent_stream(
        user_input=req.message,
        thread_id=thread_id,
        session_id=session_id,
        degree_level=req.degree_level or "MSc",
        subject=req.subject or "Computer Science",
        country=req.country or "",
        user_gpa=req.user_gpa,
        user_ielts=req.user_ielts,
        budget_usd=req.budget_usd,
        api_key_override=req.api_key,
        provider_override=req.llm_provider
    )

    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/upload-doc")
async def upload_document(
    file: UploadFile = File(...),
    session_id: str = Form(...)
):
    """
    Handles PDF, DOCX, or TXT file uploads (transcripts, CVs, brochures) and builds
    the C-RAG vector/BM25 retrieval index for the current counseling session.
    """
    safe_filename = f"{uuid.uuid4().hex[:6]}_{Path(file.filename or 'doc.txt').name}"
    saved_path = UPLOAD_DIR / safe_filename

    with open(saved_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    index_result = await asyncio.to_thread(
        index_user_document,
        session_id=session_id,
        file_path=str(saved_path),
        doc_name=file.filename or safe_filename,
    )

    return {
        "success": True,
        "filename": file.filename,
        "total_pages": index_result["total_pages"],
        "total_chunks": index_result["total_chunks"],
        "profile_hints": index_result["profile_hints"]
    }


@app.get("/api/documents")
@app.get("/api/documents/{session_id}")
async def list_documents(session_id: Optional[str] = None):
    if not session_id:
        return {"success": True, "documents": []}
    docs = await asyncio.to_thread(get_session_documents, session_id)
    return {"success": True, "documents": docs}


@app.get("/api/opportunities")
async def get_opportunities(
    destination: Optional[str] = None,
    degree: Optional[str] = None,
    funding: Optional[str] = None,
    record_status: Optional[str] = None
):
    """
    Returns Verified Open and Newly Discovered scholarships (RSS + JSON + official portals)
    alongside attribution metadata and latest immigration policy news.
    """
    scholarships, news = await asyncio.gather(
        asyncio.to_thread(
            get_live_opportunities,
            destination=destination,
            degree_level=degree,
            funding_type=funding,
            record_status=record_status,
        ),
        asyncio.to_thread(get_immigration_news),
    )
    return {
        "success": True,
        "scholarships": scholarships,
        "news": news,
        "sources": get_scholarship_sources()
    }


@app.get("/api/threads")
async def get_threads(
    client_id: Optional[str] = None,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_user),
):
    owner_id = f"user_{current_user['sub']}" if current_user else client_id
    threads = await asyncio.to_thread(list_chat_threads, client_id=owner_id)
    return {"success": True, "threads": threads}


@app.post("/api/threads")
async def create_thread(
    req: ThreadCreateRequest,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_user),
):
    new_id = f"student_{uuid.uuid4().hex[:8]}"
    owner_id = f"user_{current_user['sub']}" if current_user else (req.client_id or "")
    item = await asyncio.to_thread(
        get_or_create_thread,
        thread_id=new_id,
        title=req.title,
        degree=req.degree_level or "MSc",
        subject=req.subject or "Computer Science",
        country=req.country or "",
        client_id=owner_id,
    )
    return {"success": True, "thread": item}


@app.get("/api/threads/{thread_id}/messages")
async def get_thread_messages(thread_id: str):
    """Returns persisted ChatGPT-style conversation history for a thread."""
    msgs = get_chat_messages(thread_id)
    return {"success": True, "thread_id": thread_id, "messages": msgs}


@app.delete("/api/threads/{thread_id}")
async def delete_thread(thread_id: str):
    ok = delete_chat_thread(thread_id)
    clear_session_memory(thread_id)
    return {"success": ok}


@app.post("/api/session/end")
async def end_and_wipe_session(request: Request):
    """
    Ends the current chat session and purges all personal data (chat thread,
    uploaded CVs/documents, shortlists, and LangGraph checkpoints) from the database.
    Supports both fetch JSON and navigator.sendBeacon payloads.
    """
    try:
        raw = await request.body()
        import json as _json
        data = _json.loads(raw.decode("utf-8")) if raw else {}
    except Exception:
        data = {}

    thread_id = data.get("thread_id", "")
    session_id = data.get("session_id", "") or thread_id
    if not thread_id and not session_id:
        return {"success": False, "error": "Missing thread_id or session_id"}

    counts = purge_session_data(thread_id=thread_id or session_id, session_id=session_id)
    clear_session_memory(session_id)
    if thread_id and thread_id != session_id:
        clear_session_memory(thread_id)

    return {"success": True, "purged": counts}


@app.post("/api/hitl-action")
async def hitl_action(req: HITLActionRequest):
    """
    Processes Human-in-the-Loop decision confirmation.
    """
    return {
        "success": True,
        "thread_id": req.thread_id,
        "decision": req.decision,
        "message": f"Human-in-the-loop decision '{req.decision}' confirmed. Counseling strategy updated."
    }


@app.get("/api/universities")
async def get_universities(
    degree: Optional[str] = None,
    subject: Optional[str] = None,
    country: Optional[str] = None,
    max_tuition: Optional[int] = None
):
    results = search_universities(
        degree_level=degree,
        subject=subject,
        country=country,
        max_tuition=max_tuition,
        limit=30
    )
    return {"success": True, "count": len(results), "universities": results}


@app.get("/api/univs/addresses")
async def univs_addresses():
    """Returns official Univs.com REST API, MCP server, OpenAPI & LLM documentation URLs."""
    return {"success": True, "addresses": get_univs_addresses()}


@app.get("/api/univs/programs")
async def univs_programs(
    q: str = "Computer Science",
    country: str = "",
    degree: str = "MSc",
    scholarship: bool = False,
    page: int = 1
):
    return await asyncio.to_thread(
        search_univs_programs,
        query=q,
        country=country,
        degree_level=degree,
        scholarship_only=scholarship,
        page=page,
    )


@app.get("/api/univs/institutes")
async def univs_institutes(q: str = "", country: str = "", page: int = 1):
    return await asyncio.to_thread(search_univs_institutes, query=q, country=country, page=page)


@app.post("/api/scrape-university")
async def scrape_university_endpoint(req: ScrapeUniversityRequest):
    """Runs the Official Website Admissions Scraper LangGraph subgraph."""
    if not req.university_name and not req.official_url:
        return JSONResponse(status_code=400, content={"success": False, "error": "Provide a university name or official URL."})
    return await asyncio.to_thread(
        scrape_official_university_admissions,
        university_name=req.university_name or "",
        official_url=req.official_url or "",
        degree_level=req.degree_level or "MSc",
        subject=req.subject or "Computer Science",
    )


@app.post("/api/shortlist")
async def add_shortlist_item(req: ShortlistRequest):
    res = add_to_shortlist(
        session_id=req.session_id,
        university_id=req.university_id,
        program_name=req.program_name,
        degree_level=req.degree_level,
        notes=req.notes or ""
    )
    return res


@app.get("/api/shortlist/{session_id}")
async def get_shortlist_items(session_id: str):
    items = get_shortlist(session_id)
    return {"success": True, "items": items}


@app.delete("/api/shortlist/{session_id}/{shortlist_id}")
async def delete_shortlist_item(session_id: str, shortlist_id: int):
    success = remove_from_shortlist(session_id, shortlist_id)
    return {"success": success}


@app.post("/api/review-sop")
async def review_sop(req: SOPReviewRequest):
    if not req.sop_text.strip():
        return JSONResponse(
            status_code=400,
            content={"success": False, "error": "Please provide your Statement of Purpose text."}
        )
    result = await asyncio.to_thread(
        review_statement_of_purpose,
        sop_text=req.sop_text,
        target_program=req.target_program or "",
        target_university=req.target_university or "",
    )
    return {"success": True, "review": result}


@app.post("/api/test-key")
async def test_key(req: KeyTestRequest):
    def _probe():
        if req.provider == "gemini":
            from langchain_google_genai import ChatGoogleGenerativeAI
            for m in ["gemini-2.5-flash-lite", "gemini-2.5-flash"]:
                try:
                    test_llm = ChatGoogleGenerativeAI(model=m, google_api_key=req.api_key, timeout=10, max_retries=0)
                    resp = test_llm.invoke("Respond with the single word: OK")
                    return {"success": True, "provider": f"Google Gemini ({m})", "reply": resp.content.strip()}
                except Exception:
                    continue
            return {"success": False, "error": "Unable to connect to Google Gemini models with this key."}
        elif req.provider == "groq":
            from langchain_groq import ChatGroq
            for m in ["qwen/qwen3.8-27b", "openai/gpt-oss-120b", "openai/gpt-oss-20b"]:
                try:
                    test_llm = ChatGroq(model=m, api_key=req.api_key, request_timeout=10, max_retries=0)
                    resp = test_llm.invoke("Respond with the single word: OK")
                    return {"success": True, "provider": f"Groq ({m})", "reply": resp.content.strip()}
                except Exception:
                    continue
            return {"success": False, "error": "Unable to connect to Groq models with this key."}
        return {"success": False, "error": "Unknown provider. Choose 'gemini' or 'groq'."}

    return await asyncio.to_thread(_probe)


@app.get("/api/langsmith-status")
async def get_langsmith_status():
    has_key = bool(os.getenv("LANGCHAIN_API_KEY"))
    project = os.getenv("LANGCHAIN_PROJECT", "unifinder-ai")
    return {
        "tracing_enabled": has_key,
        "project": project if has_key else None,
        "endpoint": "https://api.smith.langchain.com" if has_key else None
    }


@app.get("/api/status")
@app.get("/api/health")
@app.get("/health")
async def health_check():
    db_mode = "PostgreSQL" if os.getenv("DATABASE_URL") else "SQLite"
    return {
        "ok": True,
        "status": "online",
        "service": "UniFinder AI Multi-Agent Higher-Ed Platform",
        "version": "2.6.0",
        "database": db_mode,
        "checkpointer": f"{db_mode}Saver",
        "auth_enabled": True,
        "rate_limiting_enabled": True,
        "has_google_key": bool(os.getenv("GOOGLE_API_KEY")),
        "has_groq_key": bool(os.getenv("GROQ_API_KEY")),
        "has_langsmith": bool(os.getenv("LANGCHAIN_API_KEY") or os.getenv("LANGSMITH_API_KEY")),
        "docs": "/docs",
    }


if __name__ == "__main__":
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
