"""
observability.py - Structured Logging, Distributed Request Tracing & Runtime Metrics.
"""

import json
import logging
import os
import sys
import threading
import time
import uuid
from collections import deque
from contextvars import ContextVar
from typing import Any, Deque, Dict, Optional

TRACE_ID_VAR: ContextVar[str] = ContextVar("trace_id", default="-")


class StructuredJsonFormatter(logging.Formatter):
    """Formats log records as clean single-line JSON with trace_id correlation."""

    def format(self, record: logging.LogRecord) -> str:
        payload: Dict[str, Any] = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(record.created)),
            "level": record.levelname,
            "logger": record.name,
            "trace_id": getattr(record, "trace_id", TRACE_ID_VAR.get("-")),
            "msg": record.getMessage(),
        }
        if hasattr(record, "extra_fields") and isinstance(record.extra_fields, dict):
            payload.update(record.extra_fields)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def get_logger(name: str = "unifinder") -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        level_name = os.getenv("LOG_LEVEL", "INFO").upper()
        logger.setLevel(getattr(logging, level_name, logging.INFO))
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(StructuredJsonFormatter())
        logger.addHandler(handler)
        logger.propagate = False
    return logger


def log_event(logger: logging.Logger, level: int, message: str, **fields: Any) -> None:
    logger.log(level, message, extra={"extra_fields": fields, "trace_id": TRACE_ID_VAR.get("-")})


def new_trace_id() -> str:
    return uuid.uuid4().hex[:12]


class MetricsRegistry:
    """Thread-safe in-memory runtime metrics registry for /api/metrics."""

    def __init__(self, max_latencies: int = 500):
        self._lock = threading.Lock()
        self.total_requests = 0
        self.total_errors = 0
        self.rate_limited_requests = 0
        self.agent_invocations = 0
        self.total_estimated_cost_usd = 0.0
        self._latencies_ms: Deque[float] = deque(maxlen=max_latencies)
        self._by_path: Dict[str, int] = {}

    def record_request(self, path: str, status_code: int, duration_ms: float) -> None:
        with self._lock:
            self.total_requests += 1
            if status_code >= 500:
                self.total_errors += 1
            if status_code == 429:
                self.rate_limited_requests += 1
            self._latencies_ms.append(round(duration_ms, 2))
            self._by_path[path] = self._by_path.get(path, 0) + 1

    def record_agent_run(self, cost_usd: float = 0.0) -> None:
        with self._lock:
            self.agent_invocations += 1
            self.total_estimated_cost_usd += cost_usd

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            samples = sorted(self._latencies_ms)
            n = len(samples)
            p50 = samples[n // 2] if n else 0.0
            p95 = samples[min(n - 1, int(n * 0.95))] if n else 0.0
            avg = round(sum(samples) / n, 2) if n else 0.0
            return {
                "total_requests": self.total_requests,
                "total_errors": self.total_errors,
                "rate_limited_requests": self.rate_limited_requests,
                "agent_invocations": self.agent_invocations,
                "total_estimated_cost_usd": round(self.total_estimated_cost_usd, 6),
                "latency_ms": {"avg": avg, "p50": p50, "p95": p95, "samples": n},
                "top_routes": dict(sorted(self._by_path.items(), key=lambda x: x[1], reverse=True)[:10]),
                "langsmith_enabled": bool(os.getenv("LANGCHAIN_API_KEY")),
            }


metrics_registry = MetricsRegistry()
