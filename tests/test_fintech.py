"""Tests: scoring rules, CSV validation, import/queue/decisions, RBAC."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fintech_monitor.app import create_app
from fintech_monitor.config import Settings
from fintech_monitor.domain import (
    DomainError,
    parse_csv,
    risk_band,
    score_transaction,
)

if not (ROOT / "data" / "transactions.csv").is_file():
    subprocess.run([sys.executable, str(ROOT / "scripts" / "generate_data.py")], check=True)
CSV_TEXT = (ROOT / "data" / "transactions.csv").read_text(encoding="utf-8")


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    return TestClient(create_app(Settings.from_env(root=ROOT, db_path=tmp_path / "t.db", seed_passwords={"admin": "MirageAdmin!2026", "analyst": "MirageAnalyst!2026", "viewer": "MirageViewer!2026"})))


def auth(client: TestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture()
def analyst(client: TestClient) -> dict[str, str]:
    return auth(client, "analyst", "MirageAnalyst!2026")


def base_txn(**overrides: object) -> dict[str, object]:
    txn: dict[str, object] = {
        "tx_ref": "GH-TX-1", "account_ref": "GH-ACC-001", "amount_ghs": 250.0,
        "tx_type": "transfer", "hour": 10, "beneficiary_new": False,
        "device_new": False, "account_age_days": 500, "velocity_last_hour": 1,
    }
    txn.update(overrides)
    return txn


# -------------------------------------------------------------------- domain

def test_benign_transaction_minimal() -> None:
    scored = score_transaction(base_txn())
    assert scored["risk_score"] == 0 and scored["risk_band"] == "MINIMAL"
    assert scored["flagged"] is False


def test_layered_anomaly_scores_high_and_flags() -> None:
    scored = score_transaction(base_txn(
        amount_ghs=25000, hour=2, beneficiary_new=True, device_new=True))
    assert {"HIGH_VALUE", "NEW_BENEFICIARY", "OFF_HOURS", "NEW_DEVICE"} <= set(scored["rule_hits"])
    assert scored["risk_score"] >= 60 and scored["flagged"] is True


def test_velocity_and_new_account_rules() -> None:
    scored = score_transaction(base_txn(velocity_last_hour=8, account_age_days=4))
    assert {"VELOCITY", "NEW_ACCOUNT"} <= set(scored["rule_hits"])


def test_custom_thresholds_are_configurable() -> None:
    txn = base_txn(amount_ghs=15000)
    default = score_transaction(txn)
    raised = score_transaction(txn, rules={"high_value_ghs": 20000.0})
    assert "HIGH_VALUE" in default["rule_hits"]
    assert "HIGH_VALUE" not in raised["rule_hits"]


def test_risk_bands() -> None:
    assert risk_band(60) == "HIGH" and risk_band(40) == "MEDIUM"
    assert risk_band(20) == "LOW" and risk_band(0) == "MINIMAL"


def test_validation_errors() -> None:
    with pytest.raises(DomainError):
        score_transaction(base_txn(amount_ghs=-5))
    with pytest.raises(DomainError):
        score_transaction(base_txn(hour=25))
    with pytest.raises(DomainError):
        score_transaction(base_txn(tx_type="carrier_pigeon"))
    with pytest.raises(DomainError):
        parse_csv("a,b\n1,2\n")


def test_bundled_dataset_flags_anomalies() -> None:
    rows = parse_csv(CSV_TEXT)
    scored = [score_transaction(r) for r in rows]
    flagged_refs = {t["tx_ref"] for t in scored if t["flagged"]}
    assert {"GH-TX-9001", "GH-TX-9003"} <= flagged_refs
    assert len(rows) >= 50


# ----------------------------------------------------------------------- api

def test_import_queue_and_decisions(client: TestClient, analyst: dict[str, str]) -> None:
    resp = client.post("/api/transactions/import-csv", headers=analyst,
                       json={"csv_text": CSV_TEXT})
    assert resp.status_code == 200, resp.text
    assert resp.json()["inserted"] >= 50
    assert resp.json()["cases_opened"] >= 1

    again = client.post("/api/transactions/import-csv", headers=analyst,
                        json={"csv_text": CSV_TEXT})
    assert again.json()["inserted"] == 0  # dedupe by tx_ref

    queue = client.get("/api/cases?status=OPEN", headers=analyst).json()["cases"]
    assert queue
    case_id = queue[0]["id"]
    decided = client.post(f"/api/cases/{case_id}/decision", headers=analyst, json={
        "decision": "escalated", "notes": "Layered anomalies; escalate (synthetic)."})
    assert decided.status_code == 200 and decided.json()["status"] == "ESCALATED"

    stats = client.get("/api/stats", headers=analyst)
    assert stats.json()["transactions"] >= 50 and stats.json()["flagged"] >= 1
    report = client.get("/api/report", headers=analyst)
    assert "synthetic" in report.text.lower()


def test_import_rejects_bad_csv_and_viewer_cannot_write(client: TestClient, analyst: dict[str, str]) -> None:
    assert client.post("/api/transactions/import-csv", headers=analyst,
                       json={"csv_text": "x,y\n1,2\n"}).status_code == 422
    viewer = auth(client, "viewer", "MirageViewer!2026")
    assert client.post("/api/transactions/import-csv", headers=viewer,
                       json={"csv_text": CSV_TEXT}).status_code == 403


def test_dashboard(client: TestClient) -> None:
    resp = client.get("/")
    assert resp.status_code == 200 and "Ghana Fintech" in resp.text


# --- Audit remediation regression tests (SEC-01 credentials / SEC-02 sessions) ---

def _remediation_passwords() -> dict[str, str]:
    return {"admin": "MirageAdmin!2026", "analyst": "MirageAnalyst!2026", "viewer": "MirageViewer!2026"}


def test_missing_seed_passwords_fail_fast(tmp_path, monkeypatch) -> None:
    for role in ("ADMIN", "ANALYST", "VIEWER"):
        monkeypatch.delenv(f"FINTECH_{role}_PASSWORD", raising=False)
    settings = Settings.from_env(root=ROOT, db_path=tmp_path / "nocreds.db")
    with pytest.raises(RuntimeError, match="Missing required environment"):
        settings.require_seed_passwords()
    with pytest.raises(RuntimeError, match="Missing required environment"):
        create_app(settings)


def test_session_expiry_enforced(tmp_path) -> None:
    settings = Settings.from_env(root=ROOT, db_path=tmp_path / "expiry.db",
                                 seed_passwords=_remediation_passwords())
    app = create_app(settings)
    client = TestClient(app)
    login = client.post("/api/auth/login", json={"username": "analyst", "password": "MirageAnalyst!2026"})
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/api/stats", headers=headers).status_code == 200
    app.state.connection.execute(
        "UPDATE sessions SET expires_at = '2000-01-01T00:00:00Z'")
    app.state.connection.commit()
    assert client.get("/api/stats", headers=headers).status_code == 401


def test_login_throttling_locks_out(tmp_path) -> None:
    import time as _time

    settings = Settings.from_env(root=ROOT, db_path=tmp_path / "throttle.db",
                                 seed_passwords=_remediation_passwords(),
                                 login_max_attempts=3, login_lockout_seconds=1)
    client = TestClient(create_app(settings))
    for _ in range(3):
        resp = client.post("/api/auth/login", json={"username": "analyst", "password": "wrong-password"})
        assert resp.status_code == 401
    locked = client.post("/api/auth/login", json={"username": "analyst", "password": "MirageAnalyst!2026"})
    assert locked.status_code == 429
    _time.sleep(1.2)
    ok = client.post("/api/auth/login", json={"username": "analyst", "password": "MirageAnalyst!2026"})
    assert ok.status_code == 200
