"""SaaS API specifications and doc ingestion helpers for the CloudEagle Integration Builder."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional
import json
import re
import requests


@dataclass
class SaaSSpec:
    """Structured API contract extracted from SaaS documentation."""

    id: str
    name: str
    docs_url: str
    base_url: str
    auth_model: str
    scopes: List[str]
    user_endpoint: str
    usage_endpoint: str
    pagination_style: str
    pagination_param: str
    next_token_path: str
    rate_limit_note: str
    rate_limit_rpm: int
    usage_strategy: str
    sample_endpoints: List[Dict[str, str]] = field(default_factory=list)


PRESET_SPECS: Dict[str, SaaSSpec] = {
    "calendly": SaaSSpec(
        id="calendly",
        name="Calendly",
        docs_url="https://developer.calendly.com/api-docs/4b402d5ab3edd-calendly-developer",
        base_url="https://api.calendly.com",
        auth_model="OAuth 2.0 (Authorization Code) or Personal Access Token (Bearer)",
        scopes=["users:read", "organizations:read", "scheduled_events:read"],
        user_endpoint="/organization_memberships",
        usage_endpoint="/scheduled_events",
        pagination_style="Cursor-based (page_token)",
        pagination_param="page_token",
        next_token_path="pagination.next_page_token",
        rate_limit_note="500 req/min (Paid) / 50 req/min (Free); headers X-RateLimit-Remaining & X-RateLimit-Reset; 8 OAuth token req/min.",
        rate_limit_rpm=500,
        usage_strategy=(
            "Calendly v2 has no standalone /usage endpoint. CloudEagle discovers the org URI via "
            "GET /users/me -> current_organization, pulls assigned seats via GET /organization_memberships, "
            "and joins GET /scheduled_events (30-day window) per user URI to compute real seat activity "
            "and reclaim idle licenses."
        ),
        sample_endpoints=[
            {"method": "GET", "path": "/users/me", "purpose": "Resolve authenticated user & current_organization URI"},
            {"method": "GET", "path": "/organization_memberships", "purpose": "List licensed users, emails, roles & seat states"},
            {"method": "GET", "path": "/scheduled_events", "purpose": "Pull active/canceled meetings to compute seat utilization"},
        ],
    ),
    "zoom": SaaSSpec(
        id="zoom",
        name="Zoom",
        docs_url="https://developers.zoom.us/docs/api/",
        base_url="https://api.zoom.us/v2",
        auth_model="Server-to-Server OAuth 2.0 (Account Credentials -> Bearer Token)",
        scopes=["user:read:admin", "report:read:admin"],
        user_endpoint="/users",
        usage_endpoint="/report/users",
        pagination_style="Cursor-based (next_page_token)",
        pagination_param="next_page_token",
        next_token_path="next_page_token",
        rate_limit_note="Category-based rate limits (Light/Medium/Heavy); 429 includes Retry-After header.",
        rate_limit_rpm=180,
        usage_strategy=(
            "Fetches licensed vs basic users from GET /users and joins meeting minutes / host counts "
            "from GET /report/users over a trailing 30-day window to flag Pro seats eligible for downgrade."
        ),
        sample_endpoints=[
            {"method": "GET", "path": "/users", "purpose": "Fetch licensed, basic, and pending users"},
            {"method": "GET", "path": "/report/users", "purpose": "Retrieve active meetings and meeting minutes per host"},
        ],
    ),
    "notion": SaaSSpec(
        id="notion",
        name="Notion",
        docs_url="https://developers.notion.com/reference/intro",
        base_url="https://api.notion.com/v1",
        auth_model="OAuth 2.0 or Internal Integration Secret (Bearer) + Notion-Version header",
        scopes=["read_user_info", "read_content"],
        user_endpoint="/users",
        usage_endpoint="/search",
        pagination_style="Cursor-based (start_cursor / has_more)",
        pagination_param="start_cursor",
        next_token_path="next_cursor",
        rate_limit_note="Average 3 req/sec per integration; HTTP 429 returns Retry-After in seconds.",
        rate_limit_rpm=180,
        usage_strategy=(
            "Lists workspace members and bots via GET /v1/users, then samples recently edited pages/databases "
            "via /v1/search metadata (last_edited_by) to separate active editors from passive viewers."
        ),
        sample_endpoints=[
            {"method": "GET", "path": "/users", "purpose": "Enumerate workspace members, guests, and bots"},
            {"method": "POST", "path": "/search", "purpose": "Sample recent last_edited_time activity metadata (read-only query)"},
        ],
    ),
}


def parse_openapi_or_doc_text(raw_text: str, source_url: str = "") -> SaaSSpec:
    """Parse pasted OpenAPI JSON or plain API doc text into a structured SaaSSpec."""
    stripped = raw_text.strip()
    if stripped.startswith("{"):
        try:
            spec = json.loads(stripped)
            title = spec.get("info", {}).get("title") or "Custom SaaS App"
            servers = spec.get("servers", [])
            base_url = servers[0].get("url", "https://api.example.com") if servers else "https://api.example.com"
            paths = list((spec.get("paths") or {}).keys())
            user_ep = next((p for p in paths if "user" in p.lower() or "member" in p.lower()), paths[0] if paths else "/users")
            usage_ep = next(
                (p for p in paths if any(k in p.lower() for k in ("usage", "event", "activity", "audit", "report"))),
                user_ep,
            )
            security_schemes = spec.get("components", {}).get("securitySchemes", {})
            auth_desc = ", ".join(security_schemes.keys()) if security_schemes else "OAuth 2.0 / Bearer Token"
            return SaaSSpec(
                id=re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_") or "custom_app",
                name=title,
                docs_url=source_url or "https://api.example.com/docs",
                base_url=base_url.rstrip("/"),
                auth_model=auth_desc,
                scopes=["users:read", "usage:read"],
                user_endpoint=user_ep,
                usage_endpoint=usage_ep,
                pagination_style="Cursor-based (next_page_token / cursor)",
                pagination_param="page_token",
                next_token_path="pagination.next_page_token",
                rate_limit_note="Respect HTTP 429 Retry-After / X-RateLimit-Reset headers with jittered backoff.",
                rate_limit_rpm=300,
                usage_strategy=f"Auto-extracted from OpenAPI spec ({len(paths)} paths): pulls identities from {user_ep} and activity from {usage_ep}.",
                sample_endpoints=[{"method": "GET", "path": p, "purpose": "Extracted from OpenAPI"} for p in paths[:5]],
            )
        except json.JSONDecodeError:
            pass

    # Fallback heuristic parser for pasted documentation text / URL
    url_match = re.search(r"https?://api\.[a-zA-Z0-9.-]+(?:/v\d+)?", raw_text)
    base_url = url_match.group(0) if url_match else "https://api.custom-saas.com/v1"
    name_guess = "Custom SaaS App"
    if source_url:
        host_match = re.search(r"https?://(?:developer\.|developers\.|docs\.)?([a-zA-Z0-9-]+)\.", source_url)
        if host_match:
            name_guess = host_match.group(1).capitalize()

    if "calendly" in (source_url + raw_text).lower():
        return PRESET_SPECS["calendly"]
    if "zoom" in (source_url + raw_text).lower():
        return PRESET_SPECS["zoom"]
    if "notion" in (source_url + raw_text).lower():
        return PRESET_SPECS["notion"]

    return SaaSSpec(
        id=re.sub(r"[^a-z0-9]+", "_", name_guess.lower()).strip("_") or "custom_saas",
        name=name_guess,
        docs_url=source_url or "https://developer.example.com/docs",
        base_url=base_url,
        auth_model="Bearer Token / OAuth 2.0",
        scopes=["users:read", "activity:read"],
        user_endpoint="/users",
        usage_endpoint="/events",
        pagination_style="Cursor-based (page_token)",
        pagination_param="page_token",
        next_token_path="pagination.next_page_token",
        rate_limit_note="Default defensive rate limit: 120 req/min with 429 exponential backoff.",
        rate_limit_rpm=120,
        usage_strategy=f"Reads user directory via /users and usage telemetry via /events from {base_url}.",
        sample_endpoints=[
            {"method": "GET", "path": "/users", "purpose": "Fetch licensed workspace users"},
            {"method": "GET", "path": "/events", "purpose": "Fetch recent activity events for seat utilization"},
        ],
    )


def try_fetch_docs_snippet(url: str, timeout: int = 6) -> tuple[bool, str]:
    """Attempt live retrieval of OpenAPI/HTML doc metadata; fail gracefully offline."""
    if not url or not url.startswith(("http://", "https://")):
        return False, "Invalid URL; expected http:// or https://."
    try:
        resp = requests.get(
            url,
            timeout=timeout,
            headers={"User-Agent": "CloudEagle-IntegrationBuilder/1.0"},
        )
        resp.raise_for_status()
        content_type = resp.headers.get("Content-Type", "")
        text = resp.text[:12000]
        if "json" in content_type or text.lstrip().startswith("{"):
            return True, text
        # Strip noisy HTML tags to surface readable doc hints
        clean = re.sub(r"<script.*?</script>|<style.*?</style>", " ", text, flags=re.S | re.I)
        clean = re.sub(r"<[^>]+>", " ", clean)
        clean = re.sub(r"\s+", " ", clean).strip()
        return True, clean[:4000]
    except Exception as exc:
        return False, f"Live fetch unavailable ({exc.__class__.__name__}); using grounded doc parser."
