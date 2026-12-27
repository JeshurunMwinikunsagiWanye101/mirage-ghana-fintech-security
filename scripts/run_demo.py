"""Reproducible demonstration (TestClient, isolated DB, synthetic GHS data).

Flow: ingest data/transactions.csv -> risk scoring + auto-cases -> queue
review -> analyst decisions (clear one benign-ish flag, escalate the worst)
-> stats + investigation summary report. Writes evidence files.
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import os

from fastapi.testclient import TestClient

from fintech_monitor.app import create_app
from fintech_monitor.config import Settings


def _require(condition: bool, detail: object = "demo check failed") -> None:
    """Fail the demo loudly (works under `python -O`, unlike bare assert)."""
    if not condition:
        raise SystemExit(f"Demo check failed: {detail}")


_DEMO_PASSWORDS = {
    "admin": os.environ.get("MIRAGE_DEMO_ADMIN_PASSWORD", "MirageAdmin!2026"),
    "analyst": os.environ.get("MIRAGE_DEMO_ANALYST_PASSWORD", "MirageAnalyst!2026"),
    "viewer": os.environ.get("MIRAGE_DEMO_VIEWER_PASSWORD", "MirageViewer!2026"),
}

def main() -> int:
    evidence = ROOT / "evidence"
    evidence.mkdir(parents=True, exist_ok=True)
    if not (ROOT / "data" / "transactions.csv").is_file():
        import subprocess  # nosec B404 - demo runner, fixed internal argv only

        subprocess.run([sys.executable, str(ROOT / "scripts" / "generate_data.py")], check=True)  # nosec B603 - fixed internal argv, no shell
    csv_text = (ROOT / "data" / "transactions.csv").read_text(encoding="utf-8")
    lines: list[str] = ["Mirage Ghana Fintech Security Monitor — demonstration (synthetic GHS data only)", ""]

    def log(text: str) -> None:
        lines.append(text)
        print(text)

    with tempfile.TemporaryDirectory() as tmp:
        settings = Settings.from_env(root=ROOT, db_path=Path(tmp) / "demo.db", seed_passwords={"admin": "MirageAdmin!2026", "analyst": "MirageAnalyst!2026", "viewer": "MirageViewer!2026"})
        fastapi_app = create_app(settings)
        client = TestClient(fastapi_app)
        login = client.post("/api/auth/login", json={"username": "analyst",
                                                     "password": _DEMO_PASSWORDS["analyst"]})
        _require(login.status_code == 200, login.text)
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        log("LOGIN analyst -> HTTP 200")

        imported = client.post("/api/transactions/import-csv",
                               json={"csv_text": csv_text}, headers=headers)
        _require(imported.status_code == 200, imported.text)
        body = imported.json()
        log(f"IMPORT inserted={body['inserted']} cases_opened={body['cases_opened']} "
            f"summary={json.dumps(body['summary'])}")

        # Idempotency: re-import inserts nothing new (tx_ref unique).
        again = client.post("/api/transactions/import-csv",
                            json={"csv_text": csv_text}, headers=headers)
        log(f"REIMPORT inserted={again.json()['inserted']} (expected 0 new)")

        queue = client.get("/api/cases?status=OPEN", headers=headers).json()["cases"]
        log(f"QUEUE open cases={len(queue)}; top risk:")
        for case in queue[:3]:
            log(f"  case #{case['id']} score={case['risk_score']} {case['tx_ref']} "
                f"GHS {case['amount_ghs']:,.2f} rules={case['rule_hits']}")

        if queue:
            worst = queue[0]["id"]
            r = client.post(f"/api/cases/{worst}/decision", headers=headers, json={
                "decision": "escalated", "assignee": "analyst",
                "notes": "Escalated per demo: layered anomalies (synthetic scenario)."})
            _require(r.status_code == 200, r.text)
            log(f"DECISION case #{worst} -> ESCALATED")
        if len(queue) > 1:
            mid = queue[-1]["id"]
            r = client.post(f"/api/cases/{mid}/decision", headers=headers, json={
                "decision": "cleared", "notes": "Cleared in demo after review of synthetic context."})
            _require(r.status_code == 200, r.text)
            log(f"DECISION case #{mid} -> CLEARED")

        stats = client.get("/api/stats", headers=headers)
        log(f"STATS {json.dumps(stats.json())}")

        report = client.get("/api/report", headers=headers)
        _require(report.status_code == 200, "demo check failed")
        (evidence / "sample-investigation-report.md").write_text(report.text, encoding="utf-8")
        log(f"REPORT written: evidence/sample-investigation-report.md ({len(report.text)} chars)")

        dash = client.get("/")
        log(f"DASHBOARD GET / -> HTTP {dash.status_code} contains_ghs_table={'GHS' in dash.text}")

        client.close()
        fastapi_app.state.connection.close()

    (evidence / "demo-transcript.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nTranscript saved: {evidence / 'demo-transcript.txt'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
