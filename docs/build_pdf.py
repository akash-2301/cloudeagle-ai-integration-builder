"""Build a crisp, strictly 2-page PDF submission for Akash Singh's CloudEagle PM Assignment."""

from __future__ import annotations

from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parent.parent
IMG_PATH = ROOT / "assets" / "figma_integration_builder_flow.png"
PDF_PATH = ROOT / "docs" / "CloudEagle_PM_Assignment_Akash_Singh.pdf"


def build_pdf() -> Path:
    doc = SimpleDocTemplate(
        str(PDF_PATH),
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        title="CloudEagle PM Assignment - AI-Generated Integration Builder",
        author="Akash Singh",
    )

    styles = getSampleStyleSheet()
    s_title = ParagraphStyle(
        "TitleCustom",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=18,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=2,
    )
    s_meta = ParagraphStyle(
        "Meta",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#334155"),
        spaceAfter=6,
    )
    s_h2 = ParagraphStyle(
        "H2Custom",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=10.8,
        leading=13.5,
        textColor=colors.HexColor("#1E3A8A"),
        spaceBefore=5,
        spaceAfter=3,
    )
    s_body = ParagraphStyle(
        "BodyCustom",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.7,
        leading=11.8,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=4,
    )
    s_bullet = ParagraphStyle(
        "BulletCustom",
        parent=s_body,
        leftIndent=10,
        firstLineIndent=-7,
        spaceAfter=2.5,
    )
    s_tbl_hdr = ParagraphStyle(
        "TblHdr",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.2,
        leading=10.2,
        textColor=colors.white,
    )
    s_tbl_cell = ParagraphStyle(
        "TblCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.0,
        leading=10.2,
        textColor=colors.HexColor("#1E293B"),
    )

    story = []

    # --- PAGE 1 ---
    story.append(Paragraph("AI-Generated Integration Builder — CloudEagle PM Assignment", s_title))
    story.append(
        Paragraph(
            "<b>Candidate:</b> Akash Singh &nbsp;|&nbsp; "
            "<b>Prototype (Streamlit):</b> <i>[Insert Deployed Streamlit Link]</i> &nbsp;|&nbsp; "
            "<b>GitHub:</b> github.com/akash-2301/cloudeagle-ai-integration-builder",
            s_meta,
        )
    )

    banner = Table(
        [[Paragraph(
            "<b>Core Thesis:</b> Turn any SaaS API documentation URL into a read-only, sandbox-verified user &amp; usage connector in under 3 minutes—moving integrations from an engineering bottleneck to a safe self-serve workflow.",
            ParagraphStyle("Banner", parent=s_body, textColor=colors.HexColor("#0F172A"), spaceAfter=0),
        )]],
        colWidths=[182 * mm],
    )
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EFF6FF")),
        ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#93C5FD")),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(banner)
    story.append(Spacer(1, 4))

    story.append(Paragraph("1. Problem Framing &amp; What I Learned Inspecting Calendly's API", s_h2))
    story.append(
        Paragraph(
            "Based on my understanding of CloudEagle, license savings and renewal intelligence only kick in after customer apps are connected. While CloudEagle supports 500+ apps, long-tail SaaS tools still stall onboarding because every vendor has different auth models, pagination rules, and rate limits. Automating connector generation from API docs cuts time-to-value from weeks to minutes and directly supports self-serve adoption and expansion.",
            s_body,
        )
    )
    story.append(
        Paragraph(
            "When I inspected the Calendly API v2 documentation (<i>developer.calendly.com</i>), one practical nuance stood out: <b>Calendly has no standalone /usage or last_login endpoint.</b> An AI that guesses endpoints fails here. To measure real license utilization, the connector must chain <b>GET /users/me</b> (resolve <i>current_organization</i>), paginate <b>GET /organization_memberships</b> (cursor <i>page_token</i>) for licensed seats, and join <b>GET /scheduled_events</b> over 30 days to separate active hosts from 0-event reclaim candidates—while respecting user rate limits (500 req/min paid, 50 free) via <i>X-RateLimit-Reset</i>.",
            s_body,
        )
    )

    story.append(Paragraph("2. Figma UI Blueprint &amp; 6-Module Architecture (Deliverable 1)", s_h2))
    story.append(
        Paragraph(
            "Because CloudEagle's primary users are IT and procurement admins—not backend engineers—the UI hides raw boilerplate behind a guided 4-step studio while exposing full transparency and auditability:",
            s_body,
        )
    )

    if IMG_PATH.exists():
        img = Image(str(IMG_PATH), width=182 * mm, height=97 * mm)
        story.append(img)
        story.append(Spacer(1, 4))

    story.append(Paragraph("<b>How the 6 Requested Code Modules Map to the Flow:</b>", s_body))
    bullets_p1 = [
        "<b>1. API Client &amp; 2. Auth Setup:</b> Typed Python session client (<i>15s</i> timeout) reading OAuth 2.0 / PAT credentials strictly from CloudEagle Secret Vault (<i>os.getenv</i>), enforcing least-privilege read scopes (<i>users:read, organizations:read, scheduled_events:read</i>).",
        "<b>3. Users &amp; Usage + 4. Pagination:</b> Normalizes seats + 30-day activity into CloudEagle's canonical schema using cursor loops (<i>next_page_token</i>) capped at <i>max_pages=50</i> to block infinite loops.",
        "<b>5. Error Handling &amp; 6. Logging:</b> Fails fast on <i>401/403</i> (triggers re-auth prompt), recovers from <i>429/5xx</i> via header-aware jittered backoff, and emits structured JSON logs with automatic <i>Bearer ***REDACTED***</i> scrubbing.",
    ]
    for b in bullets_p1:
        story.append(Paragraph("&bull; " + b, s_bullet))

    # --- PAGE 2 ---
    story.append(PageBreak())

    story.append(Paragraph("3. Safeguards &amp; Should Customers Run in Sandbox First? (Deliverable 2)", s_h2))
    story.append(
        Paragraph(
            "<b>Direct Answer: Yes—sandbox-first must be a mandatory gate, never an optional toggle.</b> Asking IT or procurement teams to run freshly generated AI code straight against production SaaS tenants creates severe blast radius: an LLM mistake could fire mutating <i>POST/DELETE</i> calls, trigger infinite pagination loops that exhaust org-wide API limits, or leak live OAuth tokens into debug logs.",
            s_body,
        )
    )
    story.append(
        Paragraph(
            "Instead of expecting customers to act like senior engineers, CloudEagle should enforce a <b>4-Gate Safety Pipeline</b> so the 'Promote to Production' button only unlocks once automated checks pass:",
            s_body,
        )
    )

    sg_data = [
        [Paragraph("Safeguard Gate", s_tbl_hdr), Paragraph("What It Enforces &amp; Why It Matters", s_tbl_hdr)],
        [Paragraph("<b>1. Read-Only HTTP &amp; AST Gate</b>", s_tbl_cell), Paragraph("Static Python AST scanner blocks <i>eval, exec, subprocess</i>, hardcoded secrets, and any non-GET HTTP method (except OAuth refresh) before code ever executes.", s_tbl_cell)],
        [Paragraph("<b>2. Isolated Sandbox Dry-Run</b>", s_tbl_cell), Paragraph("Executes first in an isolated sandbox (mock tenant or read-only test slice) with fault injection—verifying cursor pagination and <i>429 / 401</i> handling safely.", s_tbl_cell)],
        [Paragraph("<b>3. Vault Secrets &amp; Redacted Logs</b>", s_tbl_cell), Paragraph("Credentials are injected transiently from CloudEagle KMS Vault at runtime; structured JSON logs automatically scrub <i>Authorization</i> headers and tokens.", s_tbl_cell)],
        [Paragraph("<b>4. Bounds &amp; Schema Contract</b>", s_tbl_cell), Paragraph("Enforces <i>max_pages</i>, <i>max_retries</i>, and HTTP timeouts; validates output against CloudEagle's <i>UserUsageRecord</i> schema plus ongoing prod schema-drift alerts.", s_tbl_cell)],
    ]
    sg_table = Table(sg_data, colWidths=[48 * mm, 134 * mm], repeatRows=1)
    sg_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(sg_table)
    story.append(Spacer(1, 6))

    story.append(Paragraph("4. Working Prototype &amp; AI Model Selection (Deliverable 3)", s_h2))
    story.append(
        Paragraph(
            "I built a working Streamlit prototype (<i>app.py</i>) implementing the Calendly workflow end-to-end—covering spec extraction, 6-module code generation, real Python AST scanning, isolated sandbox simulation (with <i>429/401</i> fault injection and redacted logs), and normalized seat-reclamation analytics. Evaluators can test everything immediately in <b>Spec-Grounded Demo Mode</b> (no API key needed) or switch to <b>Live LLM Mode</b>.",
            s_body,
        )
    )
    story.append(
        Paragraph(
            "For CloudEagle's production architecture, I would avoid a single monolithic prompt and use a <b>3-Stage Hybrid Pipeline</b> that pairs long-context doc reading with strict deterministic verification:",
            s_body,
        )
    )

    ai_data = [
        [Paragraph("Stage", s_tbl_hdr), Paragraph("Selected Model / Engine", s_tbl_hdr), Paragraph("Strategic Rationale &amp; Trade-off", s_tbl_hdr)],
        [Paragraph("<b>1. Doc &amp; OpenAPI Parsing</b>", s_tbl_cell), Paragraph("<b>Gemini 2.5 Flash</b>", s_tbl_cell), Paragraph("1M-token context ingests multi-page docs &amp; OpenAPI specs quickly at low cost, outputting a strict JSON contract (auth, endpoints, pagination, limits).", s_tbl_cell)],
        [Paragraph("<b>2. Connector Code Synthesis</b>", s_tbl_cell), Paragraph("<b>Claude Sonnet 4.5</b><br/><i>(fallback: Gemini 2.5 Pro)</i>", s_tbl_cell), Paragraph("Top reliability for clean, typed Python, nested cursor loops, and edge-case retry logic without bloated abstractions.", s_tbl_cell)],
        [Paragraph("<b>3. Safety &amp; Contract Gate</b>", s_tbl_cell), Paragraph("<b>Deterministic AST + Sandbox</b><br/><i>(No LLM)</i>", s_tbl_cell), Paragraph("Never trust an LLM to grade its own safety. Deterministic AST + sandbox tests guarantee read-only compliance and schema accuracy.", s_tbl_cell)],
    ]
    ai_table = Table(ai_data, colWidths=[38 * mm, 44 * mm, 100 * mm], repeatRows=1)
    ai_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(ai_table)
    story.append(Spacer(1, 6))

    story.append(Paragraph("5. Phased Rollout &amp; Success Metrics", s_h2))
    rollout_bullets = [
        "<b>Phase 1 (Internal Copilot):</b> Launch to CloudEagle integration engineers first to shrink custom connector delivery from ~1–2 weeks to &lt;1 day while collecting failure telemetry on tricky auth/pagination edge cases.",
        "<b>Phase 2 (Customer Self-Serve Beta):</b> Open to IT admins for read-only long-tail SaaS apps, strictly gated by AST checks, mandatory sandbox pass, and Vault-backed OAuth/PAT credentials.",
        "<b>Metrics That Matter:</b> Median connector time-to-live (&lt;5 min), first-pass Sandbox pass rate (&gt;85%), <b>zero prod mutation/leak incidents</b>, and net new reclaimed SaaS spend unlocked across long-tail apps.",
    ]
    for b in rollout_bullets:
        story.append(Paragraph("&bull; " + b, s_bullet))

    doc.build(story)
    return PDF_PATH


if __name__ == "__main__":
    out = build_pdf()
    print("Built PDF:", out)
