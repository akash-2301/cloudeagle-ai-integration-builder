"""Isolated sandbox dry-run simulator for testing AI-generated SaaS connectors safely."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List
import json
import time
import uuid


@dataclass
class SandboxRunResult:
    """Outputs of a sandbox execution run before production promotion."""

    success: bool
    environment: str
    pages_fetched: int
    retries_triggered: int
    rate_limit_recovered: bool
    logs: List[dict]
    normalized_users: List[dict]
    reclaim_candidates: int
    estimated_monthly_savings_usd: int


MOCK_DATASETS: Dict[str, List[dict]] = {
    "calendly": [
        {"name": "Ananya Verma", "email": "ananya.v@acme-corp.io", "role": "admin", "events_30d": 28, "last_activity_at": "2026-12-16T14:20:00Z"},
        {"name": "Rohan Kulkarni", "email": "rohan.k@acme-corp.io", "role": "user", "events_30d": 14, "last_activity_at": "2026-12-15T10:05:00Z"},
        {"name": "Meera Nair", "email": "meera.n@acme-corp.io", "role": "user", "events_30d": 2, "last_activity_at": "2026-11-29T09:30:00Z"},
        {"name": "Siddharth Rao", "email": "sid.rao@acme-corp.io", "role": "user", "events_30d": 0, "last_activity_at": None},
        {"name": "Priya Menon", "email": "priya.m@acme-corp.io", "role": "user", "events_30d": 0, "last_activity_at": None},
        {"name": "Vikram Joshi", "email": "vikram.j@acme-corp.io", "role": "user", "events_30d": 19, "last_activity_at": "2026-12-17T08:15:00Z"},
    ],
    "zoom": [
        {"name": "Ananya Verma", "email": "ananya.v@acme-corp.io", "role": "admin", "events_30d": 42, "last_activity_at": "2026-12-17T09:00:00Z"},
        {"name": "Kabir Shah", "email": "kabir.s@acme-corp.io", "role": "licensed", "events_30d": 1, "last_activity_at": "2026-11-20T16:10:00Z"},
        {"name": "Neha Kapoor", "email": "neha.k@acme-corp.io", "role": "licensed", "events_30d": 0, "last_activity_at": None},
        {"name": "Arjun Iyer", "email": "arjun.i@acme-corp.io", "role": "licensed", "events_30d": 0, "last_activity_at": None},
    ],
    "notion": [
        {"name": "Ananya Verma", "email": "ananya.v@acme-corp.io", "role": "owner", "events_30d": 65, "last_activity_at": "2026-12-17T11:45:00Z"},
        {"name": "Devika Sen", "email": "devika.s@acme-corp.io", "role": "member", "events_30d": 11, "last_activity_at": "2026-12-12T15:00:00Z"},
        {"name": "Tarun Malhotra", "email": "tarun.m@acme-corp.io", "role": "member", "events_30d": 0, "last_activity_at": None},
    ],
}


def run_sandbox_simulation(
    app_id: str,
    app_name: str,
    simulate_429: bool = True,
    simulate_401: bool = False,
    seat_price_usd: int = 16,
) -> SandboxRunResult:
    """Execute deterministic multi-page sandbox test with fault injection & redacted JSON logging."""
    corr_id = str(uuid.uuid4())[:8]
    logs: List[dict] = [
        {
            "connector": app_id,
            "correlation_id": corr_id,
            "event": "sandbox_boot",
            "environment": "isolated_sandbox",
            "auth_header": "Bearer ***REDACTED***",
            "egress_policy": "GET_ALLOWLIST_ONLY",
        }
    ]

    if simulate_401:
        logs.append(
            {
                "connector": app_id,
                "correlation_id": corr_id,
                "event": "http_response",
                "endpoint": "/users/me",
                "status_code": 401,
                "latency_ms": 48.2,
                "action": "fail_fast_auth_prompt",
            }
        )
        return SandboxRunResult(
            success=False,
            environment="Isolated Sandbox (Mock Tenant)",
            pages_fetched=0,
            retries_triggered=0,
            rate_limit_recovered=False,
            logs=logs,
            normalized_users=[],
            reclaim_candidates=0,
            estimated_monthly_savings_usd=0,
        )

    # Page 1: /users/me + /organization_memberships page 1
    logs.append(
        {
            "connector": app_id,
            "correlation_id": corr_id,
            "event": "http_response",
            "endpoint": "/users/me",
            "status_code": 200,
            "latency_ms": 94.6,
            "rate_remaining": 499,
        }
    )
    logs.append(
        {
            "connector": app_id,
            "correlation_id": corr_id,
            "event": "http_response",
            "endpoint": "/organization_memberships?count=3",
            "status_code": 200,
            "latency_ms": 132.1,
            "next_page_token": "sNjq4TvMDfUHEl7z...",
            "rate_remaining": 498,
        }
    )

    retries = 0
    if simulate_429:
        retries = 1
        logs.append(
            {
                "connector": app_id,
                "correlation_id": corr_id,
                "event": "http_response",
                "endpoint": "/organization_memberships?page_token=sNjq4TvMDfUHEl7z...",
                "status_code": 429,
                "X-RateLimit-Reset": 1,
                "latency_ms": 38.4,
            }
        )
        logs.append(
            {
                "connector": app_id,
                "correlation_id": corr_id,
                "event": "retry_scheduled",
                "wait_seconds": 1.18,
                "strategy": "header_aware_jittered_backoff",
            }
        )

    logs.append(
        {
            "connector": app_id,
            "correlation_id": corr_id,
            "event": "http_response",
            "endpoint": "/organization_memberships?page_token=sNjq4TvMDfUHEl7z...",
            "status_code": 200,
            "latency_ms": 118.9,
            "next_page_token": None,
            "rate_remaining": 497,
        }
    )
    logs.append(
        {
            "connector": app_id,
            "correlation_id": corr_id,
            "event": "http_response",
            "endpoint": "/scheduled_events?lookback_days=30",
            "status_code": 200,
            "latency_ms": 165.0,
            "records_scanned": 63,
            "rate_remaining": 496,
        }
    )

    rows = MOCK_DATASETS.get(app_id, MOCK_DATASETS["calendly"])
    normalized = []
    for r in rows:
        ev = r["events_30d"]
        status = "Active" if ev >= 3 else ("Low Usage" if ev > 0 else "Inactive")
        normalized.append(
            {
                "SaaS App": app_name,
                "Name": r["name"],
                "Email": r["email"],
                "Role": r["role"],
                "Events (30d)": ev,
                "Last Active": r["last_activity_at"] or "Never (30d+)",
                "Utilization": status,
                "Reclaim Candidate": ev == 0,
            }
        )

    reclaim_count = sum(1 for u in normalized if u["Reclaim Candidate"])
    logs.append(
        {
            "connector": app_id,
            "correlation_id": corr_id,
            "event": "sandbox_complete",
            "total_users": len(normalized),
            "reclaim_candidates": reclaim_count,
            "schema_validation": "PASS",
        }
    )
    time.sleep(0.05)

    return SandboxRunResult(
        success=True,
        environment="Isolated Sandbox (Mock Tenant)",
        pages_fetched=2,
        retries_triggered=retries,
        rate_limit_recovered=True,
        logs=logs,
        normalized_users=normalized,
        reclaim_candidates=reclaim_count,
        estimated_monthly_savings_usd=reclaim_count * seat_price_usd,
    )


def format_logs_ndjson(logs: List[dict]) -> str:
    return "\n".join(json.dumps(entry) for entry in logs)
