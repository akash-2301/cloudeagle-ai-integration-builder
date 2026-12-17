# CloudEagle AI-Generated Integration Builder (PM Assignment Prototype)

An interactive Streamlit prototype, 4-screen Figma UI blueprint, and 2-page Product Management brief demonstrating how CloudEagle can turn any SaaS API documentation URL (such as [Calendly API v2](https://developer.calendly.com/api-docs/4b402d5ab3edd-calendly-developer)) into a **read-only, sandbox-verified** user & usage connector.

---

## What's Inside

- `app.py` — Interactive Streamlit prototype featuring:
  1. **Live Builder & Sandbox:** Parses API docs (Calendly, Zoom, Notion, or custom URL/OpenAPI JSON), generates all **6 requested connector modules** (`API Client`, `Auth Setup`, `Users & Usage`, `Error Handling`, `Pagination`, `Logging`), runs a real **Python AST Static Security Scanner**, executes an **Isolated Sandbox Dry-Run** with `429`/`401` fault injection and redacted JSON logs, and unlocks **Production Promotion** only after passing all gates.
  2. **Figma UI Blueprint:** 4-screen wireframe board (`assets/figma_integration_builder_flow.png`) built for IT & Procurement admins.
  3. **Safeguards & AI Model Strategy:** Explains why **Sandbox-first must be mandatory**, the 8-layer guardrail system, and the 3-Stage Hybrid AI stack (`Gemini 2.5 Flash` + `Claude Sonnet 4.5` / `Gemini 2.5 Pro` + Deterministic AST/Sandbox).
  4. **2-Page PM Brief:** View and download `docs/CloudEagle_PM_Assignment_Akash_Singh.pdf`.

---

## Run Locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

---

## Push to GitHub (`https://github.com/akash-2301`) & Deploy on Streamlit Cloud

1. Create a new public repository named **`cloudeagle-ai-integration-builder`** on GitHub under `https://github.com/akash-2301`.
2. Push this folder:

```bash
cd cloudeagle-ai-integration-builder
git init
git add .
git commit -m "Add CloudEagle AI Integration Builder prototype and 2-page PM assignment"
git branch -M main
git remote add origin https://github.com/akash-2301/cloudeagle-ai-integration-builder.git
git push -u origin main
```

3. Deploy on **Streamlit Community Cloud**:
   - Go to [share.streamlit.io](https://share.streamlit.io) -> **Create app**
   - Select repo `akash-2301/cloudeagle-ai-integration-builder`, branch `main`, main file path `app.py` -> **Deploy**.
4. Copy your deployed Streamlit URL into your assignment reply email (and optionally update the header link in `docs/build_pdf.py` and re-run `python docs/build_pdf.py` to regenerate the PDF with the live link!).
