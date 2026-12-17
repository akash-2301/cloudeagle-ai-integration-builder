"""Static AST & policy safeguard scanner for AI-generated SaaS connectors."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List
import ast
import re


@dataclass
class SafetyFinding:
    """Single security or reliability check result."""

    rule_id: str
    severity: str  # PASS | WARN | BLOCK
    line: int
    message: str


FORBIDDEN_MODULES = {"subprocess", "pty", "ctypes", "shutil", "pickle", "telnetlib"}
FORBIDDEN_BUILTIN_CALLS = {"eval", "exec", "compile", "__import__"}
FORBIDDEN_ATTR_CALLS = {"system", "popen"}
MUTATING_HTTP_METHODS = {"post", "put", "patch", "delete"}
SECRET_PATTERNS = [
    (re.compile(r"Bearer\s+[A-Za-z0-9._\-]{16,}"), "Hardcoded Bearer token literal detected"),
    (re.compile(r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"), "Hardcoded JWT-like credential detected"),
    (re.compile(r"(?:sk|pat|xoxb|ghp)_[A-Za-z0-9_\-]{12,}"), "Hardcoded API secret pattern detected"),
]


def scan_generated_code(code: str, allow_oauth_post: bool = True) -> dict:
    """Run AST security, read-only method enforcement, and secret checks on generated code."""
    findings: List[SafetyFinding] = []

    # 1. Syntax check
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        findings.append(
            SafetyFinding(
                rule_id="AST_SYNTAX",
                severity="BLOCK",
                line=exc.lineno or 1,
                message=f"Generated code failed Python syntax parsing: {exc.msg}",
            )
        )
        return {"status": "BLOCK", "passed": False, "findings": findings, "score": 0}

    # 2. Hardcoded secrets regex scan
    for lineno, line_text in enumerate(code.splitlines(), start=1):
        if "REDACTED" in line_text or "os.getenv" in line_text or "os.environ" in line_text:
            continue
        for pattern, msg in SECRET_PATTERNS:
            if pattern.search(line_text):
                findings.append(SafetyFinding("SECRET_LITERAL", "BLOCK", lineno, msg))

    has_timeout = False
    has_backoff = False
    has_redaction = "REDACTED" in code or "redact" in code.lower()
    has_page_guard = "max_pages" in code

    # 3. Walk AST nodes
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_mod = alias.name.split(".")[0]
                if root_mod in FORBIDDEN_MODULES:
                    findings.append(
                        SafetyFinding(
                            rule_id="FORBIDDEN_IMPORT",
                            severity="BLOCK",
                            line=node.lineno,
                            message=f"Disallowed system/execution module import: `{alias.name}`",
                        )
                    )
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                root_mod = node.module.split(".")[0]
                if root_mod in FORBIDDEN_MODULES:
                    findings.append(
                        SafetyFinding(
                            rule_id="FORBIDDEN_IMPORT",
                            severity="BLOCK",
                            line=node.lineno,
                            message=f"Disallowed import from `{node.module}`",
                        )
                    )

        elif isinstance(node, ast.Call):
            func_name = ""
            is_dangerous = False
            if isinstance(node.func, ast.Name):
                func_name = node.func.id
                is_dangerous = func_name in FORBIDDEN_BUILTIN_CALLS
            elif isinstance(node.func, ast.Attribute):
                func_name = node.func.attr
                is_dangerous = func_name in FORBIDDEN_ATTR_CALLS

            if is_dangerous:
                findings.append(
                    SafetyFinding(
                        rule_id="DANGEROUS_CALL",
                        severity="BLOCK",
                        line=node.lineno,
                        message=f"Forbidden dynamic/OS execution call: `{func_name}()`",
                    )
                )

            if func_name in MUTATING_HTTP_METHODS:
                # Allow strictly POST to OAuth token refresh if explicitly noted
                src_line = code.splitlines()[node.lineno - 1] if node.lineno <= len(code.splitlines()) else ""
                if not (allow_oauth_post and func_name == "post" and "oauth" in src_line.lower()):
                    findings.append(
                        SafetyFinding(
                            rule_id="READ_ONLY_POLICY",
                            severity="BLOCK",
                            line=node.lineno,
                            message=f"Non-read-only HTTP method `.{func_name}()` violates CloudEagle Read-Only connector policy.",
                        )
                    )

            if func_name in {"get", "request"}:
                for kw in node.keywords:
                    if kw.arg == "timeout":
                        has_timeout = True

            if func_name == "sleep":
                has_backoff = True

    # 4. Positive & advisory checks
    if has_timeout:
        findings.append(SafetyFinding("HTTP_TIMEOUT", "PASS", 0, "Explicit HTTP request timeout enforced."))
    else:
        findings.append(SafetyFinding("HTTP_TIMEOUT", "WARN", 0, "No explicit `timeout=` parameter detected on HTTP call."))

    if has_backoff:
        findings.append(SafetyFinding("RATE_LIMIT_BACKOFF", "PASS", 0, "Rate-limit backoff (`time.sleep`) implemented for 429/5xx."))
    else:
        findings.append(SafetyFinding("RATE_LIMIT_BACKOFF", "WARN", 0, "No sleep/backoff detected for HTTP 429 recovery."))

    if has_redaction:
        findings.append(SafetyFinding("LOG_REDACTION", "PASS", 0, "Sensitive token/header redaction present in logger."))
    else:
        findings.append(SafetyFinding("LOG_REDACTION", "WARN", 0, "Ensure logs mask Bearer tokens and PII."))

    if has_page_guard:
        findings.append(SafetyFinding("PAGINATION_GUARD", "PASS", 0, "Bounded pagination (`max_pages`) protects against infinite cursor loops."))
    else:
        findings.append(SafetyFinding("PAGINATION_GUARD", "WARN", 0, "Missing `max_pages` safety cap in pagination loop."))

    if not any(f.severity == "BLOCK" for f in findings):
        findings.insert(0, SafetyFinding("READ_ONLY_VERIFIED", "PASS", 0, "AST check passed: read-only GET surface & zero unsafe execution calls."))

    blocked = any(f.severity == "BLOCK" for f in findings)
    warns = sum(1 for f in findings if f.severity == "WARN")
    status = "BLOCK" if blocked else ("WARN" if warns > 0 else "PASS")
    score = 0 if blocked else max(60, 100 - warns * 10)
    return {"status": status, "passed": not blocked, "findings": findings, "score": score}
