"""Generates a high-resolution 4-screen Figma-style UI wireframe board as PNG."""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def _load_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = (
        [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def _load_mono(size: int) -> ImageFont.ImageFont:
    for path in [
        "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/cour.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    ]:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def _pill(draw: ImageDraw.ImageDraw, x: int, y: int, text: str, bg: str, fg: str, font) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 10, 5
    draw.rounded_rectangle([x, y, x + tw + pad_x * 2, y + th + pad_y * 2], radius=10, fill=bg)
    draw.text((x + pad_x, y + pad_y - 1), text, fill=fg, font=font)
    return x + tw + pad_x * 2


def render_figma_board(output_path: str | Path) -> Path:
    """Render a crisp 4-screen Figma wireframe canvas for the CloudEagle AI Integration Builder."""
    W, H = 1800, 960
    img = Image.new("RGB", (W, H), "#1E1E2E")
    draw = ImageDraw.Draw(img)

    f_title = _load_font(20, bold=True)
    f_sub = _load_font(14, bold=False)
    f_h2 = _load_font(16, bold=True)
    f_h3 = _load_font(13, bold=True)
    f_body = _load_font(12, bold=False)
    f_small = _load_font(11, bold=False)
    f_mono = _load_mono(11)

    # Top Figma-style Toolbar
    draw.rectangle([0, 0, W, 56], fill="#181825")
    draw.ellipse([24, 20, 36, 32], fill="#F38BA8")
    draw.ellipse([44, 20, 56, 32], fill="#F9E2AF")
    draw.ellipse([64, 20, 76, 32], fill="#A6E3A1")
    draw.text((98, 16), "Figma  /  CloudEagle  -  AI-Generated Integration Builder (Customer Flow)", fill="#F8FAFC", font=f_title)
    _pill(draw, W - 365, 14, "4-Gate Sandbox -> Prod Architecture", "#313244", "#CBD5E1", f_body)
    _pill(draw, W - 125, 14, "Prototype v1.0", "#2563EB", "#FFFFFF", f_body)

    # Subtitle strip
    draw.text(
        (36, 72),
        "Design Goal: Let non-developer IT/Procurement admins connect any SaaS app from its API docs in <3 mins with zero prod risk.",
        fill="#94A3B8",
        font=f_sub,
    )

    cards_x = [36, 474, 912, 1350]
    card_w = 414
    card_y = 114
    card_h = 800

    screen_headers = [
        ("1 / Connect Docs & Intent", "Input URL + Read-Only Scope", "#2563EB"),
        ("2 / AI Spec Map & Code Gen", "6-Module Connector Preview", "#7C3AED"),
        ("3 / AST & Sandbox Dry-Run", "Mandatory Safety Gate", "#D97706"),
        ("4 / Prod Sync & Telemetry", "Seat Usage & Savings", "#059669"),
    ]

    for idx, x0 in enumerate(cards_x):
        label, badge, accent = screen_headers[idx]
        # Frame label outside card (Figma frame header)
        draw.text((x0, card_y - 24), label, fill="#E2E8F0", font=f_h3)
        # Card background
        draw.rounded_rectangle([x0, card_y, x0 + card_w, card_y + card_h], radius=16, fill="#FFFFFF", outline="#334155", width=2)
        # Top App Chrome inside frame
        draw.rounded_rectangle([x0, card_y, x0 + card_w, card_y + 58], radius=16, fill="#0F172A")
        draw.rectangle([x0, card_y + 40, x0 + card_w, card_y + 58], fill="#0F172A")
        draw.text((x0 + 18, card_y + 19), "CloudEagle Studio", fill="#FFFFFF", font=f_h2)
        _pill(draw, x0 + card_w - 180, card_y + 16, badge, accent, "#FFFFFF", f_small)

        # Flow connector arrows between frames
        if idx < 3:
            ax1 = x0 + card_w + 3
            ax2 = cards_x[idx + 1] - 3
            ay = card_y + 390
            draw.line([ax1, ay, ax2 - 6, ay], fill="#60A5FA", width=3)
            draw.polygon([(ax2, ay), (ax2 - 9, ay - 6), (ax2 - 9, ay + 6)], fill="#60A5FA")

        y = card_y + 76
        pad = x0 + 20

        if idx == 0:
            draw.text((pad, y), "Step 1: Point to SaaS API Docs", fill="#0F172A", font=f_h2)
            y += 28
            draw.text((pad, y), "API Documentation URL or OpenAPI Spec", fill="#475569", font=f_small)
            y += 20
            draw.rounded_rectangle([pad, y, x0 + card_w - 20, y + 40], radius=8, fill="#F1F5F9", outline="#CBD5E1")
            draw.text((pad + 10, y + 12), "https://developer.calendly.com/api-docs/...", fill="#0F172A", font=f_small)
            y += 56

            draw.text((pad, y), "What data should CloudEagle pull?", fill="#475569", font=f_small)
            y += 22
            checks = [
                ("[x] Licensed Users & Roles (/organization_memberships)", True),
                ("[x] 30d Meeting Usage (/scheduled_events)", True),
                ("[x] Structured JSON Logging + Secret Redaction", True),
                ("[ ] Write / Deprovision Access (Locked in Builder)", False),
            ]
            for label_txt, active in checks:
                bg = "#EFF6FF" if active else "#F8FAFC"
                border = "#93C5FD" if active else "#E2E8F0"
                fg = "#1E3A8A" if active else "#94A3B8"
                draw.rounded_rectangle([pad, y, x0 + card_w - 20, y + 36], radius=8, fill=bg, outline=border)
                draw.text((pad + 10, y + 10), label_txt, fill=fg, font=f_small)
                y += 44

            y += 8
            draw.text((pad, y), "Auth & Credential Vault Mapping", fill="#475569", font=f_small)
            y += 22
            draw.rounded_rectangle([pad, y, x0 + card_w - 20, y + 66], radius=8, fill="#ECFDF5", outline="#6EE7B7")
            draw.text((pad + 12, y + 10), "Auth Model: OAuth 2.0 / PAT (Read-Only Scopes)", fill="#065F46", font=f_h3)
            draw.text((pad + 12, y + 32), "Secret stored in CloudEagle KMS Vault (never in code)", fill="#047857", font=f_small)
            y += 84

            draw.text((pad, y), "AI Engine Selection", fill="#475569", font=f_small)
            y += 22
            draw.rounded_rectangle([pad, y, x0 + card_w - 20, y + 54], radius=8, fill="#F8FAFC", outline="#CBD5E1")
            draw.text((pad + 12, y + 9), "Parser: Gemini 2.5 Flash (1M ctx doc reader)", fill="#0F172A", font=f_small)
            draw.text((pad + 12, y + 29), "Code Gen: Claude Sonnet 4.5 / Gemini 2.5 Pro", fill="#334155", font=f_small)
            y += 78

            draw.rounded_rectangle([pad, y, x0 + card_w - 20, y + 46], radius=10, fill="#2563EB")
            draw.text((pad + 78, y + 14), "Parse Docs & Generate Connector ->", fill="#FFFFFF", font=f_h3)

        elif idx == 1:
            draw.text((pad, y), "Step 2: Extracted Contract + Code", fill="#0F172A", font=f_h2)
            y += 28
            draw.rounded_rectangle([pad, y, x0 + card_w - 20, y + 144], radius=10, fill="#F8FAFC", outline="#CBD5E1")
            contract_lines = [
                ("Base URL:", "https://api.calendly.com"),
                ("Users:", "GET /users/me -> /organization_memberships"),
                ("Usage:", "GET /scheduled_events (min_start_time=-30d)"),
                ("Pagination:", "Cursor (page_token -> next_page_token)"),
                ("Rate Limit:", "500 rpm (Paid) | 429 X-RateLimit-Reset"),
            ]
            cy = y + 12
            for k, v in contract_lines:
                draw.text((pad + 10, cy), k, fill="#475569", font=f_small)
                draw.text((pad + 86, cy), v, fill="#0F172A", font=f_small)
                cy += 24
            y += 160

            draw.text((pad, y), "Generated 6-Module Connector", fill="#0F172A", font=f_h3)
            y += 24
            tabs = ["Client", "Auth", "Users/Usage", "Errors", "Paging", "Logs"]
            tx = pad
            for tidx, t in enumerate(tabs):
                t_bg = "#7C3AED" if tidx == 2 else "#E2E8F0"
                t_fg = "#FFFFFF" if tidx == 2 else "#334155"
                tx = _pill(draw, tx, y, t, t_bg, t_fg, f_small) + 6
            y += 36

            draw.rounded_rectangle([pad, y, x0 + card_w - 20, y + 290], radius=10, fill="#0F172A")
            code_lines = [
                "def fetch_users_and_usage(client):",
                '  me = client.get_json("/users/me")',
                '  org = me["resource"]["current_organization"]',
                "  members = paginate_cursor(",
                '    "/organization_memberships",',
                '    params={"organization": org, "count": 100}',
                "  )",
                "  events = paginate_cursor(",
                '    "/scheduled_events",',
                '    params={"min_start_time": thirty_days_ago}',
                "  )",
                "  # Join active host counts per member URI",
                "  # Enforce 429 X-RateLimit-Reset backoff",
                "  # Mask Authorization header in JSON logs",
                "  return normalize_cloudeagle_schema(members)",
            ]
            cy = y + 14
            for cl in code_lines:
                draw.text((pad + 12, cy), cl, fill="#E2E8F0", font=f_mono)
                cy += 18
            y += 310

            draw.rounded_rectangle([pad, y, x0 + card_w - 20, y + 46], radius=10, fill="#7C3AED")
            draw.text((pad + 74, y + 14), "Run AST Scan & Sandbox Dry-Run ->", fill="#FFFFFF", font=f_h3)

        elif idx == 2:
            draw.text((pad, y), "Step 3: Safeguards & Sandbox Gate", fill="#0F172A", font=f_h2)
            y += 28
            draw.rounded_rectangle([pad, y, x0 + card_w - 20, y + 140], radius=10, fill="#ECFDF5", outline="#10B981")
            draw.text((pad + 12, y + 10), "AST Static Security Gate: PASSED (100/100)", fill="#065F46", font=f_h3)
            checks = [
                "[PASS] Read-only GET allowlist (0 POST/DELETE calls)",
                "[PASS] Zero eval / exec / subprocess / os.system",
                "[PASS] Secrets via os.getenv() + log ***REDACTED***",
                "[PASS] Bounded pagination (max_pages=50 circuit breaker)",
            ]
            cy = y + 36
            for ch in checks:
                draw.text((pad + 12, cy), ch, fill="#047857", font=f_small)
                cy += 24
            y += 156

            draw.text((pad, y), "Isolated Sandbox Execution (Mock + Fault Injection)", fill="#0F172A", font=f_h3)
            y += 24
            draw.rounded_rectangle([pad, y, x0 + card_w - 20, y + 215], radius=10, fill="#111827")
            log_lines = [
                '{"event":"sandbox_boot","auth":"***REDACTED***"}',
                '{"ep":"/users/me","status":200,"ms":94.6}',
                '{"ep":"/organization_memberships","status":200}',
                '{"ep":"?page_token=sNjq4...","status":429}',
                '{"event":"retry_scheduled","wait_s":1.18}',
                '{"ep":"?page_token=sNjq4...","status":200}',
                '{"ep":"/scheduled_events","records":63,"status":200}',
                '{"event":"sandbox_complete","schema":"PASS"}',
            ]
            cy = y + 12
            for ll in log_lines:
                col = "#FBBF24" if "429" in ll or "retry" in ll else "#34D399"
                draw.text((pad + 10, cy), ll, fill=col, font=f_mono)
                cy += 24
            y += 232

            draw.rounded_rectangle([pad, y, x0 + card_w - 20, y + 76], radius=10, fill="#FFFBEB", outline="#F59E0B")
            draw.text((pad + 12, y + 10), "Production Promotion Policy", fill="#92400E", font=f_h3)
            draw.text((pad + 12, y + 32), "Customers NEVER run raw AI code directly in Prod.", fill="#B45309", font=f_small)
            draw.text((pad + 12, y + 50), "Must pass Sandbox + Schema Test + Admin Sign-off.", fill="#B45309", font=f_small)
            y += 96

            draw.rounded_rectangle([pad, y, x0 + card_w - 20, y + 46], radius=10, fill="#D97706")
            draw.text((pad + 86, y + 14), "Approve & Promote to Production ->", fill="#FFFFFF", font=f_h3)

        elif idx == 3:
            draw.text((pad, y), "Step 4: Live Prod Connector Output", fill="#0F172A", font=f_h2)
            y += 28
            # KPI tiles
            kpis = [("Total Seats", "6", "#0F172A"), ("Inactive (30d)", "2", "#DC2626"), ("Est. Savings", "$384/yr", "#059669")]
            kx = pad
            kw = 116
            for kl, kv, kc in kpis:
                draw.rounded_rectangle([kx, y, kx + kw, y + 68], radius=10, fill="#F8FAFC", outline="#CBD5E1")
                draw.text((kx + 10, y + 10), kl, fill="#64748B", font=f_small)
                draw.text((kx + 10, y + 32), kv, fill=kc, font=f_h2)
                kx += kw + 13
            y += 86

            draw.text((pad, y), "Normalized CloudEagle License Table", fill="#0F172A", font=f_h3)
            y += 24
            rows = [
                ("Ananya Verma", "28 events", "Active", "#DCFCE7", "#166534"),
                ("Vikram Joshi", "19 events", "Active", "#DCFCE7", "#166534"),
                ("Rohan Kulkarni", "14 events", "Active", "#DCFCE7", "#166534"),
                ("Meera Nair", "2 events", "Low Usage", "#FEF3C7", "#92400E"),
                ("Siddharth Rao", "0 events", "Reclaim", "#FEE2E2", "#991B1B"),
                ("Priya Menon", "0 events", "Reclaim", "#FEE2E2", "#991B1B"),
            ]
            for name, ev, st, sbg, sfg in rows:
                draw.rounded_rectangle([pad, y, x0 + card_w - 20, y + 40], radius=8, fill="#FFFFFF", outline="#E2E8F0")
                draw.text((pad + 10, y + 12), name, fill="#0F172A", font=f_small)
                draw.text((pad + 150, y + 12), ev, fill="#475569", font=f_small)
                _pill(draw, x0 + card_w - 115, y + 7, st, sbg, sfg, f_small)
                y += 48

            y += 12
            draw.rounded_rectangle([pad, y, x0 + card_w - 20, y + 96], radius=10, fill="#F0FDF4", outline="#86EFAC")
            draw.text((pad + 12, y + 10), "Connector Deployed to Prod Schedule", fill="#166534", font=f_h3)
            draw.text((pad + 12, y + 34), "- Sync Cadence: Every 24h (Read-Only Worker)", fill="#15803D", font=f_small)
            draw.text((pad + 12, y + 54), "- Auto-Workflow: Notify 2 idle users via Slack", fill="#15803D", font=f_small)
            draw.text((pad + 12, y + 74), "- Drift Alert: Auto-recheck on 404/Schema change", fill="#15803D", font=f_small)
            y += 116

            draw.rounded_rectangle([pad, y, x0 + card_w - 20, y + 46], radius=10, fill="#059669")
            draw.text((pad + 86, y + 14), "Export Connector Bundle (.zip / .py)", fill="#FFFFFF", font=f_h3)

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, format="PNG")
    return out


if __name__ == "__main__":
    p = Path(__file__).resolve().parent.parent / "assets" / "figma_integration_builder_flow.png"
    render_figma_board(p)
    print("Generated:", p)
