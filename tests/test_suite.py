"""Automated verification tests for CloudEagle AI-Generated Integration Builder."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import fitz
from src.specs import PRESET_SPECS, parse_openapi_or_doc_text
from src.generator import generate_modular_sections
from src.safeguards import scan_generated_code
from src.sandbox import run_sandbox_simulation


def main() -> None:
    # 1. Verify PDF is strictly 2 pages
    pdf_path = ROOT / "docs" / "CloudEagle_PM_Assignment_Akash_Singh.pdf"
    assert pdf_path.exists(), "PDF not generated"
    doc = fitz.open(str(pdf_path))
    print(f"PDF page count: {len(doc)}")
    assert len(doc) == 2, f"Expected 2 pages, got {len(doc)}"

    # 2. Verify all preset connectors compile and score 100 on AST scan
    for key, spec in PRESET_SPECS.items():
        mods = generate_modular_sections(spec)
        assert len(mods) == 7
        scan = scan_generated_code(mods["All-in-One Connector"])
        print(f"Preset {key} AST status={scan['status']} score={scan['score']}")
        assert scan["status"] == "PASS" and scan["score"] == 100, scan

        sb_ok = run_sandbox_simulation(key, spec.name, simulate_429=True, simulate_401=False)
        assert sb_ok.success and sb_ok.retries_triggered == 1 and sb_ok.reclaim_candidates > 0

        sb_401 = run_sandbox_simulation(key, spec.name, simulate_429=False, simulate_401=True)
        assert not sb_401.success

    # 3. Verify unsafe code gets blocked by AST gate
    unsafe = 'import requests\nrequests.delete("https://api.calendly.com/users/1")\neval("1+1")\n'
    bad_scan = scan_generated_code(unsafe)
    print(f"Unsafe AST status={bad_scan['status']} passed={bad_scan['passed']}")
    assert bad_scan["status"] == "BLOCK" and not bad_scan["passed"]

    # 4. Verify OpenAPI JSON parsing
    openapi_spec = parse_openapi_or_doc_text(
        '{"info":{"title":"Linear"},"servers":[{"url":"https://api.linear.app"}],"paths":{"/users":{},"\/audit":{}}}'
    )
    assert openapi_spec.name == "Linear" and openapi_spec.base_url == "https://api.linear.app"

    # 5. Verify app.py syntax compiles cleanly
    import py_compile
    py_compile.compile(str(ROOT / "app.py"), doraise=True)
    print("app.py syntax OK")
    print("ALL TESTS PASSED")


if __name__ == "__main__":
    main()
