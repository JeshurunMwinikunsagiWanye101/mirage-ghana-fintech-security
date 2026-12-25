"""Configurable transaction risk scoring for synthetic Ghana-cedi data.

Rules are transparent point-based heuristics over caller-supplied features.
Thresholds live in DEFAULT_RULES and can be overridden per call — that is the
'configurable detection rules' surface. All data is synthetic; no real
customer or banking data is used anywhere in this project.
"""

from __future__ import annotations

import csv
import io
from collections import Counter
from typing import Any

TX_TYPES = {"transfer", "payment", "cashout", "deposit", "bill_payment"}
CSV_COLUMNS = [
    "tx_ref", "account_ref", "amount_ghs", "tx_type", "hour",
    "beneficiary_new", "device_new", "account_age_days", "velocity_last_hour",
]

DEFAULT_RULES: dict[str, Any] = {
    "high_value_ghs": 10000.0,      # amount >= this earns HIGH_VALUE points
    "high_value_points": 30,
    "velocity_threshold": 5,        # txns in last hour >= this earns VELOCITY
    "velocity_points": 25,
    "new_beneficiary_min_ghs": 2000.0,
    "new_beneficiary_points": 20,
    "off_hours_points": 15,         # 00:00-04:59
    "new_device_points": 10,
    "new_account_days": 30,
    "new_account_points": 10,
    "round_amount_min_ghs": 5000.0,
    "round_amount_points": 5,
    "flag_threshold": 40,           # score >= this -> flagged for investigation
}


class DomainError(ValueError):
    pass


def _as_bool(value: Any, field: str) -> bool:
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y"}:
        return True
    if text in {"0", "false", "no", "n", ""}:
        return False
    raise DomainError(f"{field} must be boolean-like (true/false/1/0), got {value!r}")


def _as_int(value: Any, field: str, *, minimum: int, maximum: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise DomainError(f"{field} must be an integer, got {value!r}") from exc
    if not minimum <= number <= maximum:
        raise DomainError(f"{field} must be in {minimum}..{maximum}, got {number}")
    return number


def _as_amount(value: Any) -> float:
    try:
        amount = float(value)
    except (TypeError, ValueError) as exc:
        raise DomainError(f"amount_ghs must be numeric, got {value!r}") from exc
    if amount <= 0 or amount > 1_000_000:
        raise DomainError(f"amount_ghs out of supported range: {amount}")
    return round(amount, 2)


def validate_transaction(raw: dict[str, Any]) -> dict[str, Any]:
    """Validate/normalise one transaction mapping; return a clean dict."""
    tx_ref = str(raw.get("tx_ref", "")).strip()
    account_ref = str(raw.get("account_ref", "")).strip()
    if not tx_ref or len(tx_ref) > 64:
        raise DomainError("tx_ref is required (max 64 chars)")
    if not account_ref or len(account_ref) > 64:
        raise DomainError("account_ref is required (max 64 chars)")
    tx_type = str(raw.get("tx_type", "")).strip().lower()
    if tx_type not in TX_TYPES:
        raise DomainError(f"tx_type must be one of {sorted(TX_TYPES)}")
    return {
        "tx_ref": tx_ref,
        "account_ref": account_ref,
        "amount_ghs": _as_amount(raw.get("amount_ghs")),
        "tx_type": tx_type,
        "hour": _as_int(raw.get("hour", 12), "hour", minimum=0, maximum=23),
        "beneficiary_new": _as_bool(raw.get("beneficiary_new", False), "beneficiary_new"),
        "device_new": _as_bool(raw.get("device_new", False), "device_new"),
        "account_age_days": _as_int(raw.get("account_age_days", 365), "account_age_days",
                                     minimum=0, maximum=36500),
        "velocity_last_hour": _as_int(raw.get("velocity_last_hour", 0), "velocity_last_hour",
                                      minimum=0, maximum=10000),
    }


def risk_band(score: int) -> str:
    if score >= 60:
        return "HIGH"
    if score >= 40:
        return "MEDIUM"
    if score >= 20:
        return "LOW"
    return "MINIMAL"


def score_transaction(txn: dict[str, Any], rules: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = {**DEFAULT_RULES, **(rules or {})}
    clean = validate_transaction(txn)
    hits: list[str] = []
    score = 0

    def add(rule: str, points: int) -> None:
        nonlocal score
        score += int(points)
        hits.append(rule)

    if clean["amount_ghs"] >= float(cfg["high_value_ghs"]):
        add("HIGH_VALUE", cfg["high_value_points"])
    if clean["velocity_last_hour"] >= int(cfg["velocity_threshold"]):
        add("VELOCITY", cfg["velocity_points"])
    if clean["beneficiary_new"] and clean["amount_ghs"] >= float(cfg["new_beneficiary_min_ghs"]):
        add("NEW_BENEFICIARY", cfg["new_beneficiary_points"])
    if 0 <= clean["hour"] <= 4:
        add("OFF_HOURS", cfg["off_hours_points"])
    if clean["device_new"]:
        add("NEW_DEVICE", cfg["new_device_points"])
    if clean["account_age_days"] < int(cfg["new_account_days"]):
        add("NEW_ACCOUNT", cfg["new_account_points"])
    amount = clean["amount_ghs"]
    if amount >= float(cfg["round_amount_min_ghs"]) and abs(amount % 1000) < 0.005:
        add("ROUND_AMOUNT", cfg["round_amount_points"])

    return {
        **clean,
        "risk_score": score,
        "risk_band": risk_band(score),
        "flagged": score >= int(cfg["flag_threshold"]),
        "rule_hits": hits,
    }


def parse_csv(csv_text: str, *, max_rows: int = 1000) -> list[dict[str, Any]]:
    """Parse + validate a synthetic transactions CSV (bounded)."""
    if not csv_text.strip():
        raise DomainError("CSV text is empty")
    reader = csv.DictReader(io.StringIO(csv_text))
    if reader.fieldnames is None:
        raise DomainError("CSV header row is missing")
    headers = [h.strip() for h in reader.fieldnames if h]
    missing = [c for c in CSV_COLUMNS if c not in headers]
    if missing:
        raise DomainError(f"CSV missing required columns: {missing}")
    rows = [row for row in reader if any((v or "").strip() for v in row.values())]
    if len(rows) > max_rows:
        raise DomainError(f"CSV exceeds max rows ({max_rows})")
    return [validate_transaction(row) for row in rows]


def summarize(scored: list[dict[str, Any]]) -> dict[str, Any]:
    bands = Counter(t["risk_band"] for t in scored)
    hits = Counter(hit for t in scored for hit in t["rule_hits"])
    total_amount = round(sum(t["amount_ghs"] for t in scored), 2)
    flagged_amount = round(sum(t["amount_ghs"] for t in scored if t["flagged"]), 2)
    return {
        "transactions": len(scored),
        "flagged": sum(1 for t in scored if t["flagged"]),
        "total_amount_ghs": total_amount,
        "flagged_amount_ghs": flagged_amount,
        "by_band": dict(bands),
        "rule_hits": dict(hits),
    }
