"""
test_app.py - End-to-End Production & Multi-Agent Verification Test Suite for UniFinder AI.
Tests Health, JWT Authentication, Rate Limiting, Structured Error Handling, Metrics,
Database isolation, C-RAG uploads, Opportunities, Streaming, and Full Graph Execution.
"""

import io
import uuid
from fastapi.testclient import TestClient

from app import app
from rate_limiter import rate_limiter

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "online"
    assert data["auth_enabled"] is True
    assert data["rate_limiting_enabled"] is True
    assert "X-Trace-ID" in response.headers

    r2 = client.get("/api/health")
    assert r2.status_code == 200
    assert r2.json()["ok"] is True


def test_home_page():
    response = client.get("/")
    assert response.status_code == 200
    assert "UniFinder" in response.text


def test_auth_register_login_me():
    rate_limiter.reset()
    email = f"student_{uuid.uuid4().hex[:8]}@example.com"
    password = "SecurePassword123!"

    # Unauthenticated /api/auth/me must return 401
    unauth = client.get("/api/auth/me")
    assert unauth.status_code == 401

    # Register
    reg = client.post("/api/auth/register", json={
        "email": email,
        "full_name": "Test Student",
        "password": password,
    })
    assert reg.status_code == 200
    reg_data = reg.json()
    assert reg_data["success"] is True
    token = reg_data["access_token"]
    assert token

    # Duplicate email returns 409
    dup = client.post("/api/auth/register", json={
        "email": email,
        "full_name": "Test Student",
        "password": password,
    })
    assert dup.status_code == 409

    # Login
    login = client.post("/api/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    assert login.json()["access_token"]

    # Wrong password returns 401
    bad_login = client.post("/api/auth/login", json={"email": email, "password": "wrong"})
    assert bad_login.status_code == 401

    # Authenticated /api/auth/me returns user profile
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["user"]["email"] == email


def test_structured_validation_error_and_metrics():
    # Invalid payload should return structured 422 JSON with trace_id
    bad = client.post("/api/find", json={})
    assert bad.status_code == 422
    data = bad.json()
    assert data["success"] is False
    assert "trace_id" in data

    metrics_res = client.get("/api/metrics")
    assert metrics_res.status_code == 200
    metrics = metrics_res.json()["metrics"]
    assert metrics["total_requests"] >= 1
    assert "p95" in metrics["latency_ms"]


def test_rate_limiting():
    rate_limiter.reset()
    # Hit /api/auth/login repeatedly beyond limit (25/min) to verify 429 + Retry-After
    got_429 = False
    for _ in range(30):
        res = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "x"})
        if res.status_code == 429:
            got_429 = True
            assert "Retry-After" in res.headers
            assert res.json()["success"] is False
            break
    assert got_429 is True
    rate_limiter.reset()


def test_opportunities_api():
    response = client.get("/api/opportunities?destination=Germany&degree=MSc")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert len(data["scholarships"]) > 0
    assert len(data["news"]) > 0


def test_threads_api():
    cid = f"client_{uuid.uuid4().hex[:8]}"
    res = client.post("/api/threads", json={
        "title": "Test AI Counseling",
        "client_id": cid,
        "degree_level": "MSc",
        "subject": "AI",
    })
    assert res.status_code == 200
    th = res.json()["thread"]
    thread_id = th["thread_id"]
    assert th["title"] == "Test AI Counseling"

    list_res = client.get(f"/api/threads?client_id={cid}")
    assert list_res.status_code == 200
    threads = list_res.json()["threads"]
    assert any(t["thread_id"] == thread_id for t in threads)

    # Other client must NOT see this thread
    other_res = client.get("/api/threads?client_id=other_client_xyz")
    assert other_res.status_code == 200
    assert not any(t["thread_id"] == thread_id for t in other_res.json()["threads"])

    del_res = client.delete(f"/api/threads/{thread_id}")
    assert del_res.status_code == 200


def test_crag_upload_api():
    sample_content = (
        "OFFICIAL ACADEMIC TRANSCRIPT\n"
        "Student Name: John Doe\n"
        "Major: Computer Science\n"
        "Cumulative Grade Point Average (CGPA): 3.75 / 4.00\n"
        "Overall IELTS Band: 7.5\n"
        "Completed 140 credit hours in Algorithms, Data Structures, Operating Systems, Machine Learning.\n"
    )
    file_bytes = io.BytesIO(sample_content.encode("utf-8"))

    response = client.post(
        "/api/upload-doc",
        data={"session_id": "test_session_crag_99"},
        files={"file": ("transcript.txt", file_bytes, "text/plain")},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["profile_hints"]["detected_gpa"] == "3.75"
    assert data["profile_hints"]["detected_ielts"] == 7.5


def test_hitl_action_api():
    res = client.post("/api/hitl-action", json={
        "thread_id": "test_thread_hitl_1",
        "decision": "approved_include_safety",
    })
    assert res.status_code == 200
    assert res.json()["success"] is True


def test_streaming_api():
    req = {
        "message": "Find tuition free MSc in Germany with PR and jobs",
        "thread_id": "stream_test_thread",
        "session_id": "stream_test_thread",
        "client_id": "test_stream_client",
        "degree_level": "MSc",
        "subject": "Data Science",
        "country": "Germany",
        "user_gpa": 3.4,
        "user_ielts": 6.5,
        "budget_usd": 15000,
    }
    with client.stream("POST", "/api/chat/stream", json=req) as response:
        assert response.status_code == 200
        event_count = 0
        for line in response.iter_lines():
            if line:
                event_count += 1
                if event_count > 5:
                    break
        assert event_count >= 5


def test_full_agent_finder_api():
    req_body = {
        "message": "Find MSc Artificial Intelligence in Germany under $15000 budget with PR and job opportunities",
        "thread_id": "integration_test_01",
        "session_id": "integration_test_01",
        "client_id": "test_finder_client",
        "degree_level": "MSc",
        "subject": "Artificial Intelligence",
        "country": "Germany",
        "user_gpa": 3.6,
        "user_ielts": 7.0,
        "budget_usd": 15000,
    }
    res = client.post("/api/find", json=req_body)
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert len(data["discovered_universities"]) > 0
    assert "Germany" in data["dossier"]
