"""FastAPI application: Ghana fintech fraud monitoring over synthetic data.

All transactions are fabricated training data denominated in Ghana cedis
(GHS). No real customer/banking data, and no connection to any real payment
system, is involved.
"""

# ruff: noqa: B008  # FastAPI Depends() in parameter defaults is the framework idiom

from __future__ import annotations

import html
import time
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field

from .config import Settings
from .db import audit, connect, expiry_timestamp, utc_now
from .domain import DEFAULT_RULES, DomainError, parse_csv, score_transaction, summarize
from .security import new_session_token, seed_users, token_digest, verify_password

WRITE_ROLES = {"admin", "analyst"}
DECISIONS = {"cleared", "escalated", "confirmed_suspicious"}


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class ImportCsvIn(BaseModel):
    csv_text: str = Field(min_length=1)


class DecisionIn(BaseModel):
    decision: str = Field(min_length=1, max_length=32)
    notes: str = Field(default="", max_length=2000)
    assignee: str | None = Field(default=None, max_length=64)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    seed_passwords = settings.require_seed_passwords()  # fail fast before opening the DB
    conn = connect(settings.db_path)
    seed_users(conn, seed_passwords)
    app = FastAPI(title="Mirage Ghana Fintech Security Monitor")
    app.state.connection = conn

    def current_user(request: Request) -> dict[str, Any]:
        header = request.headers.get("Authorization", "")
        if not header.lower().startswith("bearer "):
            raise HTTPException(status_code=401, detail="Missing bearer token")
        row = conn.execute(
            "SELECT u.username, u.role FROM sessions s JOIN users u ON u.username = s.username "
            "WHERE s.token_digest = ? AND s.expires_at > ?", (token_digest(header[7:].strip()), utc_now())).fetchone()
        if row is None:
            raise HTTPException(status_code=401, detail="Invalid or expired session")
        return dict(row)

    def require_write(user: dict[str, Any]) -> None:
        if user["role"] not in WRITE_ROLES:
            raise HTTPException(status_code=403, detail="Role may not modify cases")

    _login_failures: dict[str, tuple[int, float]] = {}

    def _login_locked(username: str) -> bool:
        _count, locked_until = _login_failures.get(username, (0, 0.0))
        return locked_until > time.monotonic()

    def _record_failed_login(username: str) -> None:
        count, _locked_until = _login_failures.get(username, (0, 0.0))
        count += 1
        locked_until = time.monotonic() + settings.login_lockout_seconds if count >= settings.login_max_attempts else 0.0
        _login_failures[username] = (count, locked_until)

    @app.post("/api/auth/login")
    def login(payload: LoginIn) -> dict[str, Any]:
        if _login_locked(payload.username):
            raise HTTPException(status_code=429, detail="Too many failed login attempts; try again later")
        row = conn.execute("SELECT username, role, password_hash FROM users WHERE username = ?",
                           (payload.username,)).fetchone()
        if row is None or not verify_password(payload.password, row["password_hash"]):
            _record_failed_login(payload.username)
            raise HTTPException(status_code=401, detail="Invalid username or password")
        _login_failures.pop(payload.username, None)
        token = new_session_token()
        conn.execute("INSERT INTO sessions(token_digest, username, created_at, expires_at) VALUES (?, ?, ?, ?)",
                     (token_digest(token), row["username"], utc_now(), expiry_timestamp(settings.session_ttl_seconds)))
        conn.commit()
        audit(conn, row["username"], "LOGIN", "user", row["username"])
        return {"access_token": token, "token_type": "bearer",  # nosec B105
                "user": {"username": row["username"], "role": row["role"]}}

    @app.post("/api/transactions/import-csv")
    def import_csv(payload: ImportCsvIn,
                   user: dict[str, Any] = Depends(current_user)) -> dict[str, Any]:
        require_write(user)
        if len(payload.csv_text.encode()) > settings.max_csv_bytes:
            raise HTTPException(status_code=413, detail="CSV exceeds size limit")
        try:
            parsed = parse_csv(payload.csv_text, max_rows=settings.max_rows)
            scored = [score_transaction(row) for row in parsed]
        except DomainError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        inserted = 0
        cases_opened = 0
        now = utc_now()
        for txn in scored:
            cur = conn.execute(
                "INSERT OR IGNORE INTO transactions(tx_ref, account_ref, amount_ghs, tx_type, hour,"
                " beneficiary_new, device_new, account_age_days, velocity_last_hour, risk_score,"
                " risk_band, flagged, rule_hits, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (txn["tx_ref"], txn["account_ref"], txn["amount_ghs"], txn["tx_type"], txn["hour"],
                 int(txn["beneficiary_new"]), int(txn["device_new"]), txn["account_age_days"],
                 txn["velocity_last_hour"], txn["risk_score"], txn["risk_band"], int(txn["flagged"]),
                 ",".join(txn["rule_hits"]), now))
            conn.commit()
            if cur.rowcount == 1:
                inserted += 1
                if txn["flagged"]:
                    conn.execute(
                        "INSERT INTO cases(transaction_id, status, created_at, updated_at)"
                        " VALUES (?, 'OPEN', ?, ?)",
                        (int(cur.lastrowid), now, now))
                    conn.commit()
                    cases_opened += 1
        audit(conn, user["username"], "CSV_IMPORTED", "transactions",
              f"inserted={inserted} cases={cases_opened}")
        return {"inserted": inserted, "cases_opened": cases_opened,
                "summary": summarize(scored), "rules": DEFAULT_RULES}

    @app.get("/api/transactions")
    def list_transactions(flagged: bool | None = None, band: str | None = None,
                          user: dict[str, Any] = Depends(current_user)) -> dict[str, Any]:
        clauses, params = [], []
        if flagged is not None:
            clauses.append("flagged = ?")
            params.append(int(flagged))
        if band:
            clauses.append("risk_band = ?")
            params.append(band.upper())
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = conn.execute(
            f"SELECT * FROM transactions {where} ORDER BY risk_score DESC, id DESC LIMIT 200",  # nosec B608
            params).fetchall()
        return {"transactions": [dict(r) for r in rows], "count": len(rows)}

    @app.get("/api/cases")
    def list_cases(status: str | None = None,
                   user: dict[str, Any] = Depends(current_user)) -> dict[str, Any]:
        clauses, params = [], []
        if status:
            clauses.append("c.status = ?")
            params.append(status.upper())
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        # `where` interpolates only constant clause keywords; values stay bound.
        sql = "SELECT c.*, t.tx_ref, t.account_ref, t.amount_ghs, t.risk_score, t.risk_band, t.rule_hits FROM cases c JOIN transactions t ON t.id = c.transaction_id " + where + " ORDER BY t.risk_score DESC, c.id DESC LIMIT 200"  # nosec B608
        rows = conn.execute(sql, params).fetchall()
        return {"cases": [dict(r) for r in rows], "count": len(rows)}

    @app.post("/api/cases/{case_id}/decision")
    def decide_case(case_id: int, payload: DecisionIn,
                    user: dict[str, Any] = Depends(current_user)) -> dict[str, Any]:
        require_write(user)
        decision = payload.decision.strip().lower()
        if decision not in DECISIONS:
            raise HTTPException(status_code=422, detail=f"decision must be one of {sorted(DECISIONS)}")
        row = conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Case not found")
        new_status = {"cleared": "CLEARED", "escalated": "ESCALATED",
                      "confirmed_suspicious": "CONFIRMED"}[decision]
        conn.execute(
            "UPDATE cases SET status = ?, decision = ?, notes = ?, assignee = COALESCE(?, assignee),"
            " updated_at = ? WHERE id = ?",
            (new_status, decision, payload.notes, payload.assignee or user["username"],
             utc_now(), case_id))
        conn.commit()
        audit(conn, user["username"], "CASE_DECISION", f"case:{case_id}", decision)
        updated = conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
        return dict(updated) if updated else {}

    @app.get("/api/stats")
    def stats(user: dict[str, Any] = Depends(current_user)) -> dict[str, Any]:
        total = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
        flagged = conn.execute("SELECT COUNT(*) FROM transactions WHERE flagged = 1").fetchone()[0]
        open_cases = conn.execute("SELECT COUNT(*) FROM cases WHERE status = 'OPEN'").fetchone()[0]
        by_band = {r["risk_band"]: r["n"] for r in conn.execute(
            "SELECT risk_band, COUNT(*) AS n FROM transactions GROUP BY risk_band").fetchall()}
        flagged_value = conn.execute(
            "SELECT COALESCE(SUM(amount_ghs), 0) FROM transactions WHERE flagged = 1").fetchone()[0]
        return {"transactions": total, "flagged": flagged, "open_cases": open_cases,
                "flagged_value_ghs": round(float(flagged_value), 2), "by_band": by_band,
                "currency": "GHS (synthetic)", "flag_threshold": DEFAULT_RULES["flag_threshold"]}

    @app.get("/api/report", response_class=PlainTextResponse)
    def summary_report(user: dict[str, Any] = Depends(current_user)) -> str:
        s = stats(user)
        cases = list_cases(user=user)["cases"]
        lines = [
            "# Ghana Fintech Fraud Monitoring — Investigation Summary (synthetic data)",
            "",
            (f"- Transactions processed: {s['transactions']} | Flagged: {s['flagged']} | "
            f"Open cases: {s['open_cases']}"),
            f"- Flagged value: GHS {s['flagged_value_ghs']:,.2f} | Bands: {s['by_band']}",
            "", "## Flagged transactions in the investigation queue",
        ]
        for case in cases:
            lines.append(
                f"- Case #{case['id']} [{case['risk_band']} score={case['risk_score']}] "
                f"{case['tx_ref']} GHS {case['amount_ghs']:,.2f} rules={case['rule_hits'] or '-'} "
                f"status={case['status']}")
        if not cases:
            lines.append("- (queue empty)")
        lines.append("")
        lines.append("All transactions are synthetic training data in Ghana cedis (GHS). "
                     "No real banking/customer data is represented.")
        return "\n".join(lines) + "\n"

    @app.get("/", response_class=HTMLResponse)
    def dashboard() -> str:
        rows = conn.execute(
            "SELECT tx_ref, account_ref, amount_ghs, risk_score, risk_band, flagged"
            " FROM transactions ORDER BY risk_score DESC LIMIT 25").fetchall()
        body = "".join(
            "<tr>" + "".join(f"<td>{html.escape(str(r[k]))}</td>"
                             for k in ("tx_ref", "account_ref", "amount_ghs", "risk_score", "risk_band", "flagged"))
            + "</tr>" for r in rows) or "<tr><td colspan='6'>No transactions yet — import the synthetic CSV via the API.</td></tr>"
        return (
            "<!doctype html><html><head><meta charset='utf-8'>"
            "<title>Mirage Ghana Fintech Security Monitor</title></head><body>"
            "<h1>Mirage — Ghana Fintech Fraud &amp; Security Monitoring (synthetic GHS data)</h1>"
            "<table border='1' cellspacing='0' cellpadding='4'>"
            "<tr><th>TX ref</th><th>Account</th><th>Amount (GHS)</th><th>Risk score</th><th>Band</th><th>Flagged</th></tr>"
            + body + "</table></body></html>"
        )

    return app
