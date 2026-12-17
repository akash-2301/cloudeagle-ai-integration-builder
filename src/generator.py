"""AI & spec-grounded connector code generator for the CloudEagle Integration Builder."""

from __future__ import annotations

from typing import Dict, Optional
import json
import re
import requests

from src.specs import SaaSSpec


def generate_modular_sections(spec: SaaSSpec, auth_mode: str = "Bearer / PAT") -> Dict[str, str]:
    """Generate the 6 clean, production-oriented integration modules grounded in SaaSSpec."""

    class_prefix = re.sub(r"[^A-Za-z0-9]", "", spec.name.title()) or "SaaS"
    env_prefix = re.sub(r"[^A-Z0-9]", "_", spec.id.upper())
    scopes_repr = json.dumps(spec.scopes)

    auth_code = f'''import os
from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class {class_prefix}AuthConfig:
    """Credential and least-privilege scope container loaded from CloudEagle Secret Vault."""

    token_env_var: str = "{env_prefix}_API_TOKEN"
    auth_mode: str = "{auth_mode}"
    required_scopes: tuple = tuple({scopes_repr})

    def load_token(self) -> str:
        # Never embed secrets in generated source code; resolve at runtime from Vault/Env
        token = os.getenv(self.token_env_var, "").strip()
        if not token:
            raise EnvironmentError(
                f"Missing {{self.token_env_var}}. Map your {spec.name} credential in CloudEagle Vault."
            )
        return token

    def build_headers(self) -> Dict[str, str]:
        headers = {{
            "Authorization": f"Bearer {{self.load_token()}}",
            "Accept": "application/json",
            "User-Agent": "CloudEagle-Connector/1.0 ({spec.id})",
        }}
        {"headers['Notion-Version'] = '2022-06-28'" if spec.id == "notion" else ""}
        return headers
'''

    logging_code = '''import json
import logging
import re
import uuid
from typing import Any, Dict


SECRET_REGEX = re.compile(r"(Bearer\\s+)[A-Za-z0-9._\\-]+", re.IGNORECASE)


def redact_sensitive(value: Any) -> Any:
    """Mask tokens and sensitive fields before logs leave the sandbox or prod runner."""
    if isinstance(value, dict):
        sanitized: Dict[str, Any] = {}
        for k, v in value.items():
            if any(key in k.lower() for key in ("authorization", "token", "secret", "password")):
                sanitized[k] = "***REDACTED***"
            else:
                sanitized[k] = redact_sensitive(v)
        return sanitized
    if isinstance(value, str):
        return SECRET_REGEX.sub(r"\\1***REDACTED***", value)
    return value


class StructuredJsonLogger:
    """Emits structured audit logs with correlation IDs and automatic secret scrubbing."""

    def __init__(self, connector_name: str) -> None:
        self.connector_name = connector_name
        self.correlation_id = str(uuid.uuid4())[:8]
        self._logger = logging.getLogger(f"cloudeagle.{connector_name}")
        if not self._logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter("%(message)s"))
            self._logger.addHandler(handler)
            self._logger.setLevel(logging.INFO)

    def log_event(self, event: str, **fields: Any) -> str:
        payload = {
            "connector": self.connector_name,
            "correlation_id": self.correlation_id,
            "event": event,
            **redact_sensitive(fields),
        }
        line = json.dumps(payload, default=str)
        self._logger.info(line)
        return line
'''

    error_code = '''import random
import time
from typing import Optional
import requests


class IntegrationError(RuntimeError):
    """Base connector exception surfaced to CloudEagle ingestion orchestrator."""


class AuthConfigurationError(IntegrationError):
    """Raised on 401/403 so CloudEagle prompts customer admin to re-auth or fix scopes."""


def compute_backoff_seconds(response: Optional[requests.Response], attempt: int) -> float:
    """Respect provider Retry-After / X-RateLimit-Reset headers before jittered exponential backoff."""
    if response is not None:
        retry_after = response.headers.get("Retry-After") or response.headers.get("X-RateLimit-Reset")
        if retry_after:
            try:
                return min(float(retry_after) + random.uniform(0.1, 0.5), 60.0)
            except ValueError:
                pass
    return min((2 ** attempt) + random.uniform(0.2, 0.8), 30.0)


def request_with_resilience(
    session: requests.Session,
    method: str,
    url: str,
    *,
    headers: dict,
    params: Optional[dict] = None,
    logger=None,
    max_retries: int = 3,
    timeout: int = 15,
) -> dict:
    """Execute read-only HTTP request with 401/403 fail-fast and 429/5xx retry circuit breaker."""
    if method.upper() != "GET":
        raise PermissionError(f"Read-only safeguard blocked HTTP method: {method}")

    for attempt in range(max_retries + 1):
        started = time.perf_counter()
        resp = session.get(url, headers=headers, params=params, timeout=timeout)
        latency_ms = round((time.perf_counter() - started) * 1000, 1)

        if logger:
            logger.log_event(
                "http_response",
                url=url,
                status_code=resp.status_code,
                latency_ms=latency_ms,
                rate_remaining=resp.headers.get("X-RateLimit-Remaining"),
            )

        if resp.status_code == 200:
            return resp.json()
        if resp.status_code == 401:
            raise AuthConfigurationError("401 Unauthorized: token expired, revoked, or invalid.")
        if resp.status_code == 403:
            raise AuthConfigurationError("403 Forbidden: missing least-privilege read scopes or admin role.")
        if resp.status_code in (429, 500, 502, 503, 504) and attempt < max_retries:
            wait_s = compute_backoff_seconds(resp, attempt)
            if logger:
                logger.log_event("retry_scheduled", status_code=resp.status_code, wait_seconds=round(wait_s, 2))
            time.sleep(wait_s)
            continue

        raise IntegrationError(f"HTTP {resp.status_code} calling {url}: {resp.text[:200]}")

    raise IntegrationError(f"Exhausted {max_retries} retries calling {url}")
'''

    pagination_code = f'''from typing import Any, Callable, Dict, Iterator, Optional


def extract_nested(payload: dict, dotted_path: str) -> Optional[str]:
    """Safely read nested pagination cursor such as `{spec.next_token_path}`."""
    current: Any = payload
    for part in dotted_path.split("."):
        if not isinstance(current, dict):
            return None
        current = current.get(part)
    return current


def paginate_cursor(
    fetch_page_fn: Callable[[Dict[str, Any]], dict],
    *,
    base_params: Optional[Dict[str, Any]] = None,
    cursor_param: str = "{spec.pagination_param}",
    next_token_path: str = "{spec.next_token_path}",
    collection_key: str = "collection",
    max_pages: int = 50,
) -> Iterator[dict]:
    """Yield records across cursor-paginated pages with an infinite-loop circuit breaker."""
    params = dict(base_params or {{}})
    page_count = 0

    while page_count < max_pages:
        payload = fetch_page_fn(params)
        items = payload.get(collection_key) or payload.get("users") or payload.get("results") or []
        for item in items:
            yield item

        next_cursor = extract_nested(payload, next_token_path)
        page_count += 1
        if not next_cursor:
            break
        params[cursor_param] = next_cursor
'''

    client_code = f'''import requests
from typing import Any, Dict, Optional


class {class_prefix}Client:
    """Typed, read-only CloudEagle connector client for {spec.name} ({spec.base_url})."""

    BASE_URL = "{spec.base_url}"

    def __init__(
        self,
        auth_config: {class_prefix}AuthConfig,
        logger: StructuredJsonLogger,
        session: Optional[requests.Session] = None,
    ) -> None:
        self.auth_config = auth_config
        self.logger = logger
        self.session = session or requests.Session()
        self._headers = auth_config.build_headers()

    def get_json(self, path: str, params: Optional[Dict[str, Any]] = None) -> dict:
        url = f"{{self.BASE_URL}}{{path}}"
        return request_with_resilience(
            self.session,
            "GET",
            url,
            headers=self._headers,
            params=params,
            logger=self.logger,
            timeout=15,
        )
'''

    if spec.id == "calendly":
        usage_code = '''from datetime import datetime, timedelta, timezone
from typing import Dict, List


def fetch_users_and_usage(client: CalendlyClient, lookback_days: int = 30) -> List[dict]:
    """Pull Calendly licensed members + 30d scheduled_events activity normalized for CloudEagle."""
    # Step 1: Resolve organization URI for admin-scoped queries
    me_payload = client.get_json("/users/me")
    org_uri = me_payload["resource"]["current_organization"]

    # Step 2: Pull all licensed organization memberships via cursor pagination
    memberships = list(
        paginate_cursor(
            lambda p: client.get_json("/organization_memberships", params=p),
            base_params={"organization": org_uri, "count": 100},
            cursor_param="page_token",
            next_token_path="pagination.next_page_token",
            collection_key="collection",
            max_pages=50,
        )
    )

    # Step 3: Pull scheduled events over lookback window to derive real seat utilization
    min_start = (datetime.now(timezone.utc) - timedelta(days=lookback_days)).isoformat()
    events = list(
        paginate_cursor(
            lambda p: client.get_json("/scheduled_events", params=p),
            base_params={"organization": org_uri, "min_start_time": min_start, "count": 100},
            cursor_param="page_token",
            next_token_path="pagination.next_page_token",
            collection_key="collection",
            max_pages=50,
        )
    )

    event_stats: Dict[str, dict] = {}
    for ev in events:
        for host in ev.get("event_memberships", []):
            user_uri = host.get("user")
            if not user_uri:
                continue
            stat = event_stats.setdefault(user_uri, {"events": 0, "last_event_at": None})
            stat["events"] += 1
            start_time = ev.get("start_time")
            if start_time and (not stat["last_event_at"] or start_time > stat["last_event_at"]):
                stat["last_event_at"] = start_time

    # Step 4: Normalize into CloudEagle unified SaaS User & Usage schema
    normalized: List[dict] = []
    for member in memberships:
        user_obj = member.get("user", {})
        user_uri = user_obj.get("uri", "")
        usage = event_stats.get(user_uri, {"events": 0, "last_event_at": None})
        tier = "Active" if usage["events"] >= 3 else ("Low Usage" if usage["events"] > 0 else "Inactive")
        normalized.append(
            {
                "app": "Calendly",
                "user_uri": user_uri,
                "name": user_obj.get("name"),
                "email": user_obj.get("email"),
                "role": member.get("role"),
                "events_30d": usage["events"],
                "last_activity_at": usage["last_event_at"],
                "utilization_status": tier,
                "reclaim_candidate": usage["events"] == 0,
            }
        )
    return normalized
'''
    else:
        usage_code = f'''from typing import Dict, List


def fetch_users_and_usage(client: {class_prefix}Client, lookback_days: int = 30) -> List[dict]:
    """Pull {spec.name} users and usage telemetry normalized to CloudEagle's license schema."""
    users = list(
        paginate_cursor(
            lambda p: client.get_json("{spec.user_endpoint}", params=p),
            base_params={{"count": 100}},
            cursor_param="{spec.pagination_param}",
            next_token_path="{spec.next_token_path}",
            max_pages=50,
        )
    )
    usage_rows = list(
        paginate_cursor(
            lambda p: client.get_json("{spec.usage_endpoint}", params=p),
            base_params={{"days": lookback_days, "count": 100}},
            cursor_param="{spec.pagination_param}",
            next_token_path="{spec.next_token_path}",
            max_pages=50,
        )
    )
    activity_map: Dict[str, int] = {{}}
    for row in usage_rows:
        uid = row.get("user_id") or row.get("email") or row.get("id")
        if uid:
            activity_map[uid] = activity_map.get(uid, 0) + int(row.get("events", 1))

    normalized: List[dict] = []
    for u in users:
        uid = u.get("id") or u.get("email")
        events_count = activity_map.get(uid, 0)
        normalized.append(
            {{
                "app": "{spec.name}",
                "user_id": uid,
                "name": u.get("name") or u.get("display_name"),
                "email": u.get("email"),
                "role": u.get("role", "member"),
                "events_30d": events_count,
                "last_activity_at": u.get("last_login_time"),
                "utilization_status": "Active" if events_count >= 3 else ("Low Usage" if events_count > 0 else "Inactive"),
                "reclaim_candidate": events_count == 0,
            }}
        )
    return normalized
'''

    combined = "\n\n".join(
        [
            f'"""CloudEagle AI-Generated Connector for {spec.name}.\nDocs: {spec.docs_url}\nPolicy: Read-Only GET | Vault Auth | Structured Redacted Logs | Bounded Cursor Pagination\n"""',
            "# --- 1. AUTH SETUP ---\n" + auth_code,
            "# --- 2. LOGGING ---\n" + logging_code,
            "# --- 3. ERROR HANDLING ---\n" + error_code,
            "# --- 4. PAGINATION ---\n" + pagination_code,
            "# --- 5. API CLIENT ---\n" + client_code,
            "# --- 6. USERS & USAGE DATA ---\n" + usage_code,
        ]
    )

    return {
        "All-in-One Connector": combined,
        "1. API Client": client_code,
        "2. Auth Setup": auth_code,
        "3. Users & Usage": usage_code,
        "4. Error Handling": error_code,
        "5. Pagination": pagination_code,
        "6. Logging": logging_code,
    }


def call_live_llm_generator(
    spec: SaaSSpec,
    provider: str,
    api_key: str,
    extra_instructions: str = "",
) -> tuple[bool, str, str]:
    """Optional live LLM call (Gemini / OpenAI / Anthropic) for generating connector code."""
    prompt = f"""You are CloudEagle's Senior Integration Engineer AI.
Generate a clean, single-file, read-only Python connector for {spec.name} grounded in:
- Docs URL: {spec.docs_url}
- Base URL: {spec.base_url}
- Auth: {spec.auth_model} (load credentials strictly from environment variables via os.getenv)
- Scopes: {spec.scopes}
- Users Endpoint: {spec.user_endpoint}
- Usage Endpoint: {spec.usage_endpoint}
- Pagination: {spec.pagination_style} (param: {spec.pagination_param}, next token: {spec.next_token_path}, include max_pages guard)
- Rate Limits: {spec.rate_limit_note}
- Usage Strategy: {spec.usage_strategy}
{f"Additional user constraints: {extra_instructions}" if extra_instructions else ""}

Requirements:
1. Must include all 6 parts: Auth Setup, Structured Logging with REDACTED secrets, Error Handling (401, 403, 429 Retry-After/X-RateLimit-Reset backoff, 5xx retries), Bounded Pagination, Typed API Client with timeout=15, and fetch_users_and_usage() returning normalized user/usage dicts.
2. Strictly READ-ONLY HTTP GET calls only. Never use eval, exec, subprocess, or hardcoded secrets.
3. Return ONLY valid Python code without markdown fences.
"""
    try:
        if provider == "Gemini (gemini-2.5-flash)":
            resp = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}",
                json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.2}},
                timeout=30,
            )
            resp.raise_for_status()
            text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            model_used = "gemini-2.5-flash"
        elif provider == "OpenAI (gpt-4o)":
            resp = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={"model": "gpt-4o", "temperature": 0.2, "messages": [{"role": "user", "content": prompt}]},
                timeout=30,
            )
            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"]
            model_used = "gpt-4o"
        elif provider == "Anthropic (claude-sonnet-4-5)":
            resp = requests.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "claude-sonnet-4-5-20250929",
                    "max_tokens": 3500,
                    "temperature": 0.2,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=30,
            )
            resp.raise_for_status()
            text = resp.json()["content"][0]["text"]
            model_used = "claude-sonnet-4-5"
        else:
            return False, "", f"Unsupported provider: {provider}"

        cleaned = re.sub(r"^```(?:python)?\s*|\s*```$", "", text.strip(), flags=re.M)
        return True, cleaned, model_used
    except Exception as exc:
        return False, "", f"Live LLM error ({exc.__class__.__name__}): {exc}"
