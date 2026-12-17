"""CloudEagle AI-Generated Integration Builder — Interactive PM Prototype."""

from __future__ import annotations

from pathlib import Path
import io
import json
import zipfile

import pandas as pd
import plotly.express as px
import streamlit as st

from src.figma_generator import render_figma_board
from src.generator import call_live_llm_generator, generate_modular_sections
from src.safeguards import scan_generated_code
from src.sandbox import format_logs_ndjson, run_sandbox_simulation
from src.specs import PRESET_SPECS, parse_openapi_or_doc_text, try_fetch_docs_snippet


ROOT_DIR = Path(__file__).resolve().parent
FIGMA_IMG_PATH = ROOT_DIR / "assets" / "figma_integration_builder_flow.png"
PDF_DOC_PATH = ROOT_DIR / "docs" / "CloudEagle_PM_Assignment_Akash_Singh.pdf"


st.set_page_config(
    page_title="CloudEagle | AI Integration Builder",
    page_icon="🦅",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .hero-box {
        background: linear-gradient(135deg, #0F172A 0%, #1E3A8A 100%);
        color: #FFFFFF;
        padding: 1.35rem 1.6rem;
        border-radius: 14px;
        margin-bottom: 1rem;
    }
    .hero-box h1 { margin: 0 0 0.35rem 0; font-size: 1.65rem; color: #FFFFFF; }
    .hero-box p { margin: 0; color: #CBD5E1; font-size: 0.96rem; }
    .gate-card {
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 1rem;
        background: #FFFFFF;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def ensure_figma_asset() -> Path:
    if not FIGMA_IMG_PATH.exists():
        render_figma_board(FIGMA_IMG_PATH)
    return FIGMA_IMG_PATH


def build_bundle_zip(app_id: str, full_code: str, spec_dict: dict, safety_report: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"{app_id}_connector.py", full_code)
        zf.writestr("manifest.json", json.dumps(spec_dict, indent=2))
        serializable_findings = [
            {"rule": f.rule_id, "severity": f.severity, "line": f.line, "message": f.message}
            for f in safety_report["findings"]
        ]
        zf.writestr(
            "safety_attestation.json",
            json.dumps({"status": safety_report["status"], "score": safety_report["score"], "findings": serializable_findings}, indent=2),
        )
    return buf.getvalue()


# Sidebar — Engine & Safeguard Controls
with st.sidebar:
    st.markdown("### Configuration")
    engine_mode = st.radio(
        "Generation Engine",
        ["Spec-Grounded Compiler (No API Key Needed)", "Live LLM Mode (Bring Your Key)"],
        help="Demo mode runs deterministically with zero external dependencies. Live mode calls Gemini, OpenAI, or Anthropic.",
    )

    llm_provider = "Gemini (gemini-2.5-flash)"
    llm_key = ""
    if engine_mode.startswith("Live LLM"):
        llm_provider = st.selectbox(
            "AI Model",
            ["Gemini (gemini-2.5-flash)", "Anthropic (claude-sonnet-4-5)", "OpenAI (gpt-4o)"],
        )
        llm_key = st.text_input("Provider API Key", type="password", placeholder="Paste key (kept in session only)")

    st.divider()
    st.markdown("### Policy Guardrails")
    st.checkbox("Enforce Read-Only GET Allowlist", value=True, disabled=True)
    st.checkbox("Require Sandbox Pass Before Prod", value=True, disabled=True)
    st.checkbox("Auto-Redact Auth & PII in Logs", value=True, disabled=True)

    st.divider()
    st.caption("Built by Akash Singh for CloudEagle PM Assignment")


st.markdown(
    """
    <div class="hero-box">
        <h1>CloudEagle AI-Generated Integration Builder</h1>
        <p>Turn any SaaS API documentation URL into a read-only, sandbox-verified user &amp; license-usage connector in minutes—without exposing customers to raw production risk.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

tab_builder, tab_figma, tab_safeguards, tab_brief = st.tabs(
    [
        "1. Live Builder & Sandbox",
        "2. Figma UI Blueprint",
        "3. Safeguards & AI Models",
        "4. 2-Page PM Brief",
    ]
)

with tab_builder:
    col_in, col_spec = st.columns([1.05, 1.15], gap="large")

    with col_in:
        st.subheader("Step 1: Point to SaaS API Documentation")
        preset_choice = st.selectbox(
            "Choose SaaS App Preset or Custom Docs",
            [
                "Calendly (Assignment Hero Example)",
                "Zoom (Meeting & License Telemetry)",
                "Notion (Workspace Member Activity)",
                "Custom URL / Paste OpenAPI Spec",
            ],
        )

        if preset_choice.startswith("Calendly"):
            active_spec = PRESET_SPECS["calendly"]
            docs_url = st.text_input("API Documentation URL", value=active_spec.docs_url)
            raw_doc_paste = ""
        elif preset_choice.startswith("Zoom"):
            active_spec = PRESET_SPECS["zoom"]
            docs_url = st.text_input("API Documentation URL", value=active_spec.docs_url)
            raw_doc_paste = ""
        elif preset_choice.startswith("Notion"):
            active_spec = PRESET_SPECS["notion"]
            docs_url = st.text_input("API Documentation URL", value=active_spec.docs_url)
            raw_doc_paste = ""
        else:
            docs_url = st.text_input("API Documentation / OpenAPI URL", value="https://developer.calendly.com/api-docs/4b402d5ab3edd-calendly-developer")
            raw_doc_paste = st.text_area(
                "Optional: Paste OpenAPI JSON or endpoint snippet",
                height=115,
                placeholder='{"info":{"title":"Linear"},"servers":[{"url":"https://api.linear.app"}], "paths":{"/users":{}}}',
            )
            fetched_text = ""
            if st.button("Fetch Live Docs Metadata"):
                ok, msg = try_fetch_docs_snippet(docs_url)
                if ok:
                    fetched_text = msg
                    st.success("Fetched live metadata from URL.")
                else:
                    st.info(msg)
            active_spec = parse_openapi_or_doc_text(raw_doc_paste or fetched_text, docs_url)

        auth_choice = st.selectbox(
            "Preferred Auth Model",
            ["OAuth 2.0 (Least-Privilege Read Scopes)", "Personal Access Token (Bearer via CloudEagle Vault)"],
        )
        lookback = st.slider("Usage Lookback Window (days)", min_value=7, max_value=90, value=30, step=1)
        seat_cost = st.number_input("Avg. Monthly License Cost ($/seat)", min_value=5, max_value=200, value=16, step=1)

        if st.button("Generate 6-Module Connector", type="primary", use_container_width=True):
            st.session_state["generated_app_id"] = active_spec.id
            st.session_state["sandbox_result"] = None

    with col_spec:
        st.subheader("Step 2: Extracted API Contract")
        st.info(f"**Why this matters for {active_spec.name}:** {active_spec.usage_strategy}")
        c1, c2 = st.columns(2)
        c1.markdown(f"**Base URL:** `{active_spec.base_url}`")
        c1.markdown(f"**User Endpoint:** `{active_spec.user_endpoint}`")
        c1.markdown(f"**Pagination:** `{active_spec.pagination_style}`")
        c2.markdown(f"**Usage Endpoint:** `{active_spec.usage_endpoint}`")
        c2.markdown(f"**Rate Limit:** {active_spec.rate_limit_rpm} req/min")
        c2.markdown(f"**Scopes:** `{', '.join(active_spec.scopes)}`")

        st.markdown("**Mapped Endpoints:**")
        st.dataframe(pd.DataFrame(active_spec.sample_endpoints), hide_index=True, use_container_width=True)

    st.divider()

    # Code Generation (6 Requested Modules + Live LLM Option)
    modules = generate_modular_sections(active_spec, auth_mode=auth_choice)
    full_code = modules["All-in-One Connector"]
    model_badge = "Deterministic Spec-Grounded Compiler (Zero-Hallucination Template + Spec Injection)"

    if engine_mode.startswith("Live LLM"):
        if llm_key:
            if st.button("Run Live LLM Code Synthesis", use_container_width=False):
                with st.spinner(f"Calling {llm_provider}..."):
                    ok, llm_code, info = call_live_llm_generator(active_spec, llm_provider, llm_key)
                if ok:
                    st.session_state["live_llm_code"] = llm_code
                    st.session_state["live_llm_model"] = info
                    st.success(f"Synthesized connector via `{info}` and queued for AST safety check.")
                else:
                    st.error(info)
            if st.session_state.get("live_llm_code"):
                full_code = st.session_state["live_llm_code"]
                modules["All-in-One Connector"] = full_code
                model_badge = f"Live LLM ({st.session_state.get('live_llm_model')}) + AST Safeguard"
        else:
            st.warning("Live LLM Mode selected — paste an API key in the sidebar, or switch back to Spec-Grounded Demo Mode.")

    st.subheader("Step 3: Generated Integration Code (All 6 Core Components)")
    st.caption(f"Engine: **{model_badge}**")
    selected_module = st.radio(
        "Inspect Component",
        list(modules.keys()),
        horizontal=True,
    )
    st.code(modules[selected_module], language="python")

    st.divider()

    # Step 4: Safeguard Gate (AST Scan + Sandbox Execution)
    st.subheader("Step 4: Safeguard Gate (Static AST Check -> Isolated Sandbox -> Prod Promotion)")
    safety = scan_generated_code(full_code)

    g_col1, g_col2 = st.columns([1.0, 1.2], gap="large")
    with g_col1:
        st.markdown("#### A. Static AST Security & Policy Scan")
        if safety["status"] == "PASS":
            st.success(f"AST Gate PASSED ({safety['score']}/100) — Safe for Sandbox Execution")
        elif safety["status"] == "WARN":
            st.warning(f"AST Gate PASSED with Warnings ({safety['score']}/100)")
        else:
            st.error("AST Gate BLOCKED — Dangerous or Mutating Operations Detected")

        findings_df = pd.DataFrame(
            [
                {
                    "Status": f.severity,
                    "Rule": f.rule_id,
                    "Line": f.line if f.line else "-",
                    "Details": f.message,
                }
                for f in safety["findings"]
            ]
        )
        st.dataframe(findings_df, hide_index=True, use_container_width=True)

    with g_col2:
        st.markdown("#### B. Isolated Sandbox Dry-Run (Fault Injection)")
        f_col1, f_col2 = st.columns(2)
        inject_429 = f_col1.checkbox("Simulate HTTP 429 Rate Limit Burst", value=True)
        inject_401 = f_col2.checkbox("Simulate Expired Token (HTTP 401)", value=False)

        if st.button("Run in Isolated Sandbox", type="primary", disabled=not safety["passed"], use_container_width=True):
            st.session_state["sandbox_result"] = run_sandbox_simulation(
                active_spec.id,
                active_spec.name,
                simulate_429=inject_429,
                simulate_401=inject_401,
                seat_price_usd=int(seat_cost),
            )

        sb_res = st.session_state.get("sandbox_result")
        if sb_res is None:
            st.info("Click **Run in Isolated Sandbox** to validate pagination, 429 backoff recovery, redacted JSON logs, and normalized license output before production.")
        elif not sb_res.success:
            st.error("Sandbox detected HTTP 401 Unauthorized — connector failed fast and surfaced re-authentication prompt instead of retrying blindly.")
            st.code(format_logs_ndjson(sb_res.logs), language="json")
        else:
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Pages Fetched", sb_res.pages_fetched)
            m2.metric("429 Retries Recovered", sb_res.retries_triggered)
            m3.metric("Reclaim Candidates", sb_res.reclaim_candidates)
            m4.metric("Est. Annual Savings", f"${sb_res.estimated_monthly_savings_usd * 12}/yr")

            with st.expander("Inspect Redacted Structured JSON Logs", expanded=True):
                st.code(format_logs_ndjson(sb_res.logs), language="json")

    # Normalized Telemetry & Production Promotion Gate
    sb_res = st.session_state.get("sandbox_result")
    if sb_res and sb_res.success:
        st.divider()
        st.markdown("#### C. Normalized CloudEagle Telemetry Preview & Production Promotion")
        t_col1, t_col2 = st.columns([1.35, 0.85], gap="large")
        df_users = pd.DataFrame(sb_res.normalized_users)
        with t_col1:
            st.dataframe(df_users, hide_index=True, use_container_width=True)
        with t_col2:
            fig = px.bar(
                df_users,
                x="Name",
                y="Events (30d)",
                color="Utilization",
                color_discrete_map={"Active": "#059669", "Low Usage": "#D97706", "Inactive": "#DC2626"},
                title=f"{active_spec.name} 30-Day Seat Utilization",
            )
            fig.update_layout(height=280, margin=dict(l=10, r=10, t=40, b=10))
            st.plotly_chart(fig, use_container_width=True)

        admin_ack = st.checkbox("Admin Sign-off: Verified least-privilege read scopes and CloudEagle Secret Vault mapping.")
        promo_ready = safety["passed"] and sb_res.success and admin_ack
        bundle_bytes = build_bundle_zip(
            active_spec.id,
            full_code,
            {
                "app": active_spec.name,
                "base_url": active_spec.base_url,
                "scopes": active_spec.scopes,
                "lookback_days": lookback,
                "sandbox_verified": True,
            },
            safety,
        )
        p_col1, p_col2 = st.columns(2)
        with p_col1:
            if st.button("Promote Connector to Production Schedule", type="primary", disabled=not promo_ready, use_container_width=True):
                st.success(f"{active_spec.name} connector promoted to Production! Daily read-only sync scheduled.")
        with p_col2:
            st.download_button(
                "Download Verified Connector Bundle (.zip)",
                data=bundle_bytes,
                file_name=f"cloudeagle_{active_spec.id}_connector_bundle.zip",
                mime="application/zip",
                disabled=not promo_ready,
                use_container_width=True,
            )

with tab_figma:
    st.subheader("Figma UI / UX Blueprint (4-Screen Self-Serve Flow)")
    st.markdown(
        "Designed for **IT & Procurement Admins**—hiding raw coding boilerplate behind a guided 4-step studio while giving technical reviewers full transparency into the generated code, AST scan, and sandbox telemetry. "
        "[Open Editable Design in Figma](https://www.figma.com/design/7c44nADXP6ZoSCXPNHAPMm?node-id=3-36)"
    )
    img_path = ensure_figma_asset()
    st.image(str(img_path), use_container_width=True, caption="CloudEagle AI Integration Builder — 4-Screen Figma Wireframe Flow")

    f1, f2, f3, f4 = st.columns(4)
    f1.info("**Screen 1: Docs & Intent**\nPaste API docs URL, pick read-only goals (users + usage), map OAuth/Vault.")
    f2.info("**Screen 2: Contract & Code**\nPreview extracted endpoints, pagination keys, and the 6 clean connector modules.")
    f3.warning("**Screen 3: Sandbox Gate**\nMandatory AST check + mock dry-run with 429 simulation & redacted logs.")
    f4.success("**Screen 4: Prod Telemetry**\nUnlock Prod sync only after passing sandbox; immediately surface idle seats.")

with tab_safeguards:
    st.subheader("Deliverable 2: Should Customers Run on Sandbox First? (And Key Safeguards)")
    st.markdown(
        """
        **Yes — Sandbox-first should be mandatory, not optional.** Asking customers to become developers by generating and executing AI-written code directly against production SaaS tenants creates unacceptable blast radius (accidental `DELETE`/`POST` mutations, infinite pagination loops exhausting API quotas, or credential leaks in logs).

        The right product pattern is **Managed Sandbox -> Automated Gate -> Zero-Touch Prod Promotion**: customers validate behavior in an isolated sandbox without writing infrastructure code, and CloudEagle only promotes code that passes automated verification.
        """
    )
    safeguard_rows = [
        ("1. Read-Only HTTP Allowlist", "AST & network proxy block POST/PUT/PATCH/DELETE calls (except OAuth refresh) so an integration never alters or deletes customer data."),
        ("2. Isolated Sandbox Dry-Run", "First run hits a mock SaaS environment or read-only customer test tenant with fault injection (429/401) before Prod credentials are ever unlocked."),
        ("3. Static AST Security Scanner", "Rejects `eval`, `exec`, `subprocess`, arbitrary file writes, and unpinned network hosts before execution."),
        ("4. CloudEagle Secret Vault", "Generated code only reads `os.getenv(...)` injected transiently by KMS Vault; raw tokens are never stored in prompt history or source code."),
        ("5. Automatic Log Redaction", "Structured JSON logger scrubs `Bearer` headers, secrets, and sensitive PII fields automatically."),
        ("6. Bounded Loops & Quotas", "Hard caps on `max_pages` (e.g., 50 pages) and `max_retries`, plus header-aware `X-RateLimit-Reset` / `Retry-After` backoff."),
        ("7. Schema Contract Validation", "Output must conform to CloudEagle's canonical `UserUsageRecord` schema before downstream license-reclamation workflows can consume it."),
        ("8. Schema Drift Monitoring", "Prod worker alerts CloudEagle & auto-regenerates connector diffs if an upstream SaaS API returns unexpected `404` or field changes."),
    ]
    st.dataframe(pd.DataFrame(safeguard_rows, columns=["Safeguard Layer", "How It Protects Customers & CloudEagle"]), hide_index=True, use_container_width=True)

    st.divider()
    st.subheader("Deliverable 3: Recommended AI Model Stack")
    st.markdown(
        "Instead of relying on one expensive model for everything, I designed a **3-stage hybrid pipeline** that balances doc comprehension, code reliability, latency, and unit economics:"
    )
    model_rows = [
        ("Stage 1: API Doc & OpenAPI Ingestion", "Gemini 2.5 Flash", "1M-token context window digests massive multi-page API docs / OpenAPI specs cheaply and extracts structured JSON contracts (endpoints, auth, pagination, rate limits)."),
        ("Stage 2: Connector Code Synthesis", "Claude Sonnet 4.5 (or Gemini 2.5 Pro)", "Highest accuracy for clean, idiomatic Python HTTP clients, cursor pagination edge cases, and structured error handling via tool/schema constraints."),
        ("Stage 3: Safety & Contract Verification", "Deterministic AST + Sandbox Runner (No LLM)", "Zero-hallucination enforcement: verifies syntax, read-only policy, log redaction, and schema adherence before showing 'Promote to Prod'."),
    ]
    st.dataframe(pd.DataFrame(model_rows, columns=["Pipeline Stage", "Recommended Model", "Why This Choice"]), hide_index=True, use_container_width=True)

with tab_brief:
    st.subheader("Humanized 2-Page PM Assignment Document")
    if PDF_DOC_PATH.exists():
        st.download_button(
            "Download 2-Page Assignment PDF",
            data=PDF_DOC_PATH.read_bytes(),
            file_name=PDF_DOC_PATH.name,
            mime="application/pdf",
            type="primary",
        )
    md_path = ROOT_DIR / "docs" / "CloudEagle_PM_Assignment_Akash_Singh.md"
    if md_path.exists():
        st.markdown(md_path.read_text(encoding="utf-8"))
    else:
        st.info("2-page assignment document will appear here once generated.")
