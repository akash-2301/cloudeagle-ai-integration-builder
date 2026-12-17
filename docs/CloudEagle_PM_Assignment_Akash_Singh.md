# AI-Generated Integration Builder — CloudEagle PM Assignment

**Candidate:** Akash Singh  
**Live Streamlit Prototype:** `[Add your deployed Streamlit URL after publishing]`  
**GitHub Repository:** `https://github.com/akash-2301/cloudeagle-ai-integration-builder`  
**Reference API Example:** Calendly API v2 (`https://developer.calendly.com/api-docs/4b402d5ab3edd-calendly-developer`)

---

## 1. My Understanding of the Problem & Product Opportunity

From studying CloudEagle's platform, the real magic happens only *after* a customer's SaaS apps are connected—when IT and procurement teams can actually see unused seats, downgrade over-provisioned tiers, and prepare cleanly for renewals. CloudEagle already supports 500+ integrations, yet the long tail of niche or vertical SaaS tools creates friction: every new app has different auth flows, pagination rules, rate limits, and data schemas, turning onboarding into an engineering backlog item.

Solving this with an **AI-Generated Integration Builder** is both a product unlock and a growth lever. When a customer admin can paste an API documentation link and stand up a working, read-only user-and-usage connector in minutes rather than waiting weeks on custom engineering tickets, **time-to-value drops sharply**, trial-to-paid conversion improves, and CloudEagle gains a self-serve acquisition/expansion story around "connect any SaaS tool on day one."

### What I Learned Looking Closely at Calendly's API Docs
To make sure this wasn't just theoretical, I inspected the Calendly API v2 documentation. One immediate nuance jumped out: **Calendly does not expose a single `/usage` or `last_login` endpoint.** If an AI blindly looks for `/usage`, it fails or hallucinates an endpoint. To get the exact data CloudEagle needs for license reclamation, the connector has to chain three endpoints:
1. `GET /users/me` to resolve the authenticated admin's `current_organization` URI.
2. `GET /organization_memberships` (with cursor pagination via `page_token` / `next_page_token`) to fetch all licensed seats and roles.
3. `GET /scheduled_events` over a trailing 30-day window (`min_start_time`), joining meeting hosts back to members so CloudEagle can distinguish **Active** seats from **0-event Inactive** seats ready for reclamation.

That insight shaped how I designed both the Figma UX and the working Streamlit prototype: we shouldn't ask an IT or procurement buyer to figure out cursor tokens or `X-RateLimit-Reset` headers—we should extract that contract automatically, generate clean modular Python, and verify it before anything ever touches production.

---

## 2. UX Design & Figma Flow (Deliverable 1)

I designed a **4-screen guided studio** (`assets/figma_integration_builder_flow.png`) built for IT/procurement admins first, with full code transparency for security reviewers:

- **Screen 1 — Connect Docs & Intent:** Admin pastes an API docs link (e.g., Calendly) or OpenAPI spec, picks read-only data goals (Users, 30-day Usage, Structured Logs), and maps credentials via CloudEagle Secret Vault instead of pasting raw tokens into code.
- **Screen 2 — Extracted Contract & 6-Module Code Preview:** The AI surfaces a human-readable summary first (Base URL, Endpoints, Cursor Pagination, `500 req/min` rate limit) alongside tabs for all 6 required modules: **API Client**, **Auth Setup**, **Users & Usage**, **Error Handling**, **Pagination**, and **Logging**.
- **Screen 3 — AST Security Scan & Sandbox Dry-Run:** Before "Promote to Prod" unlocks, the UI runs a mandatory static scan and an isolated sandbox dry-run with fault injection (simulating a `429` burst and showing redacted JSON logs).
- **Screen 4 — Production Telemetry & Savings:** Once promoted, the connector feeds CloudEagle's normalized schema (`Active`, `Low Usage`, `Reclaim Candidate`) and triggers automated license-harvesting workflows.

---

## 3. Safeguards & Why Sandbox-First Must Be Mandatory (Deliverable 2)

**Should we ask customers to run on a sandbox first and then production? Yes—100% mandatory, never optional.**

Asking non-developer customers to run freshly generated AI code directly on production tenants introduces real operational and security risk: an LLM could accidentally emit a mutating `POST`/`DELETE` call, write an unbounded pagination loop that burns an organization's entire API quota, or print `Authorization: Bearer ...` headers straight into logs.

Instead of pushing developer responsibility onto the customer, CloudEagle should put a **4-Gate Safeguard Architecture** between code generation and production:

1. **Read-Only HTTP Allowlist + AST Static Scanner:** Before any code runs, an Abstract Syntax Tree (AST) scanner parses it and blocks dangerous imports (`subprocess`, `eval`, `exec`), hardcoded credentials, and non-GET HTTP methods (`POST`/`PUT`/`PATCH`/`DELETE`, except OAuth token refresh).
2. **Isolated Sandbox Dry-Run with Fault Injection:** Every generated connector runs first inside an isolated sandbox (either a mock SaaS environment or a read-only test slice) where we deliberately test multi-page cursor pagination, `401` fail-fast handling, and `429` recovery via `Retry-After` / `X-RateLimit-Reset` backoff.
3. **Vault-Only Secrets & Automatic Log Redaction:** Generated code reads credentials strictly via runtime environment/KMS Vault lookups (`os.getenv`), never inline strings, and structured JSON logs automatically mask `Bearer` tokens and sensitive fields as `***REDACTED***`.
4. **Bounded Execution & Schema Contract Gate:** Hard caps (`max_pages=50`, `timeout=15s`, `max_retries=3`) prevent infinite loops, and output must validate against CloudEagle's canonical `UserUsageRecord` schema before an admin can click **Promote to Production**. In production, schema-drift monitoring flags upstream API changes early.

---

## 4. Prototype & AI Model Architecture (Deliverable 3)

I built and tested a working Streamlit prototype (`app.py`) demonstrating this end-to-end flow for Calendly (plus Zoom, Notion, and custom OpenAPI specs). It runs out of the box in **Spec-Grounded Demo Mode** (so evaluators don't need an API key to test every step) and also supports **Live LLM Synthesis** (Gemini, Claude, or GPT-4o).

For production at CloudEagle, I recommend a **3-Stage Hybrid AI Stack** rather than one monolithic prompt:

| Pipeline Stage | Recommended Model / Tool | Why I Chose This |
| :--- | :--- | :--- |
| **1. API Doc Ingestion & Contract Extraction** | **Gemini 2.5 Flash** | 1M-token context window reads large multi-page API docs / OpenAPI specs cheaply and fast, outputting a strict JSON contract (auth, endpoints, pagination, rate limits). |
| **2. 6-Module Connector Code Synthesis** | **Claude Sonnet 4.5** *(fallback: Gemini 2.5 Pro)* | Strongest structured Python code generation for edge cases like nested cursor pagination, typed clients, and header-aware exponential backoff. |
| **3. Verification & Safety Enforcement** | **Deterministic Python AST + Sandbox Runner** | Zero-hallucination guarantee: no LLM decides if code is safe; deterministic code enforces read-only policies, log redaction, and schema checks. |

### How I Would Measure Success & Roll Out
- **Rollout:** Start in Phase 1 as an internal accelerator for CloudEagle Forward-Deployed Engineers (cut new connector build time from days to hours), then open Phase 2 as a customer self-serve beta gated behind AST + Sandbox verification.
- **North-Star Metrics:** Connector time-to-live (target <5 min), Sandbox-to-Prod first-pass success rate (>85%), **0 production security/mutation incidents**, and incremental reclaimed SaaS spend unlocked via long-tail connectors.
