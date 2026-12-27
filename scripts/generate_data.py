"""Generate the deterministic synthetic Ghana-cedi transaction dataset.

All account references, amounts, and patterns are fabricated for training.
The generator is seeded, so re-running reproduces data/transactions.csv
byte-for-byte (except final newline handling).
"""

from __future__ import annotations

import csv
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "transactions.csv"
COLUMNS = ["tx_ref", "account_ref", "amount_ghs", "tx_type", "hour",
           "beneficiary_new", "device_new", "account_age_days", "velocity_last_hour"]



import os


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
    rng = random.Random(42)  # nosec B311 - seeded RNG for deterministic synthetic demo data
    rows: list[dict[str, object]] = []
    types = ["transfer", "payment", "bill_payment", "deposit", "cashout"]

    # 48 benign transactions: daytime, established accounts/devices, modest amounts.
    for i in range(48):
        rows.append({
            "tx_ref": f"GH-TX-{1001 + i}",
            "account_ref": f"GH-ACC-{rng.randint(1, 12):03d}",
            "amount_ghs": round(rng.uniform(20, 4500), 2),
            "tx_type": rng.choice(types),
            "hour": rng.randint(7, 20),
            "beneficiary_new": "false",
            "device_new": "false",
            "account_age_days": rng.randint(120, 3000),
            "velocity_last_hour": rng.randint(0, 3),
        })

    # 6 explicitly anomalous synthetic scenarios (should flag/score high):
    anomalous = [
        # Off-hours, new beneficiary, high value, new device (account takeover pattern)
        {"tx_ref": "GH-TX-9001", "account_ref": "GH-ACC-007", "amount_ghs": 25000.00,
         "tx_type": "transfer", "hour": 2, "beneficiary_new": "true", "device_new": "true",
         "account_age_days": 400, "velocity_last_hour": 1},
        # Velocity burst from a new account
        {"tx_ref": "GH-TX-9002", "account_ref": "GH-ACC-099", "amount_ghs": 1800.00,
         "tx_type": "cashout", "hour": 15, "beneficiary_new": "false", "device_new": "true",
         "account_age_days": 5, "velocity_last_hour": 9},
        # Round high-value transfer to new beneficiary at night
        {"tx_ref": "GH-TX-9003", "account_ref": "GH-ACC-003", "amount_ghs": 50000.00,
         "tx_type": "transfer", "hour": 3, "beneficiary_new": "true", "device_new": "false",
         "account_age_days": 900, "velocity_last_hour": 2},
        # Structuring-like burst just under the high-value threshold
        {"tx_ref": "GH-TX-9004", "account_ref": "GH-ACC-021", "amount_ghs": 9500.00,
         "tx_type": "transfer", "hour": 11, "beneficiary_new": "true", "device_new": "true",
         "account_age_days": 12, "velocity_last_hour": 7},
        # Off-hours moderate payment from new device
        {"tx_ref": "GH-TX-9005", "account_ref": "GH-ACC-015", "amount_ghs": 3200.00,
         "tx_type": "payment", "hour": 1, "beneficiary_new": "false", "device_new": "true",
         "account_age_days": 60, "velocity_last_hour": 0},
        # New account, large round amount, velocity
        {"tx_ref": "GH-TX-9006", "account_ref": "GH-ACC-077", "amount_ghs": 20000.00,
         "tx_type": "cashout", "hour": 23, "beneficiary_new": "false", "device_new": "false",
         "account_age_days": 3, "velocity_last_hour": 6},
    ]
    rows.extend(anomalous)
    rng.shuffle(rows)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} synthetic transactions to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
