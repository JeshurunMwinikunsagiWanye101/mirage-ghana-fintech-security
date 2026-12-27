# Mirage Ghana Fintech Fraud and Security Monitoring Simulator

[![CI](https://github.com/JeshurunMwinikunsagiWanye101/mirage-ghana-fintech-security/actions/workflows/ci.yml/badge.svg)](https://github.com/JeshurunMwinikunsagiWanye101/mirage-ghana-fintech-security/actions/workflows/ci.yml)

**Mirage — Cybersecurity Analyst | SOC Operations | Digital Forensics | Detection Engineering | DevSecOps | Application Security**

Status: **Complete — tested locally (see Testing)**

## Overview
A fraud-monitoring simulator for synthetic Ghana-cedi (GHS) transactions: validated CSV ingestion, configurable risk scoring (velocity, off-hours, new beneficiary/device/account, high/round values), automatic investigation cases, analyst decisions with audit trail, risk statistics, and exportable investigation reports.

## Problem
Fraud signals are layered — no single field convicts a transaction, but combinations (2 a.m. + new beneficiary + new device + GHS 25,000) demand review. This project demonstrates that detection-and-triage workflow end-to-end.

## Features
- Deterministic synthetic dataset generator (seeded): 48 benign + 6 layered-anomaly scenarios in GHS.
- Strict CSV ingestion (schema/range validation, dedupe by `tx_ref`, size/row caps).
- Configurable scoring rules with per-transaction rule hits, risk bands, and a flag threshold.
- Investigation queue with analyst decisions (cleared/escalated/confirmed), notes, assignee, full audit trail.
- Risk statistics and flagged-value exposure (GHS), live dashboard, Markdown investigation summary.
- RBAC (admin/analyst write; viewer read-only), PBKDF2 auth.

## Technology stack
Python 3.11 · FastAPI · Uvicorn · Pydantic · SQLite · stdlib CSV · pytest/httpx

## Architecture
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/DESIGN.md](docs/DESIGN.md).

## Installation & configuration
```powershell
python -m pip install -r requirements.txt
python scripts/generate_data.py
$env:PYTHONPATH="src"
python -m uvicorn fintech_monitor.app:create_app --factory --host 127.0.0.1 --port 8000
```
See [docs/SETUP.md](docs/SETUP.md), [.env.example](.env.example).

## Usage — reproducible demonstration
```powershell
python scripts/run_demo.py
```
Evidence: [evidence/demo-transcript.txt](evidence/demo-transcript.txt) · [evidence/sample-investigation-report.md](evidence/sample-investigation-report.md)

### Screenshot — transaction risk dashboard (synthetic GHS data)

![Fintech monitoring dashboard — synthetic GHS transactions sorted by risk score with bands and flags](docs/screenshots/dashboard.png)

*Genuine capture from the running application after importing the bundled synthetic dataset (54 transactions; layered anomalies score highest).*

## Testing
`python -m pytest -q` — results in `evidence/test-results.txt` (regenerated at final verification).

## Security considerations
Synthetic data only; no real banking/customer data or payment-system access. See [docs/SECURITY.md](docs/SECURITY.md).

## Skills demonstrated
Fraud-risk scoring · detection rule tuning · CSV ingestion hardening · investigation queue management · analyst decision workflows · audit trails · Ghana-context (GHS) security monitoring

## Limitations & future improvements
See [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

## License & contributions
MIT — see [LICENSE](LICENSE) and [CONTRIBUTING.md](CONTRIBUTING.md).
