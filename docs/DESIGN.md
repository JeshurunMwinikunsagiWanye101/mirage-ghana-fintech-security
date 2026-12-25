# Design — Ghana Fintech Fraud and Security Monitoring Simulator (P08)

## Problem
Fintech fraud teams must spot anomalous transactions fast — layered signals like off-hours timing, new beneficiaries/devices, velocity bursts, and high values — without drowning in false positives. This simulator demonstrates the ingestion → scoring → queue → decision workflow on fully synthetic Ghana-cedi (GHS) data.

## Intended users
Fraud/security analysts triaging flagged transactions; reviewers assessing detection-engineering skill.

## Functional requirements
1. CSV ingestion with strict schema validation, size/row bounds, and tx_ref deduplication.
2. Configurable point-based risk scoring (`DEFAULT_RULES`): HIGH_VALUE, VELOCITY, NEW_BENEFICIARY, OFF_HOURS, NEW_DEVICE, NEW_ACCOUNT, ROUND_AMOUNT; flag threshold configurable.
3. Automatic investigation cases for flagged transactions; analyst decisions (cleared / escalated / confirmed_suspicious) with notes, assignee, audit trail.
4. Transaction history views, investigation queue, risk statistics (bands, flagged value in GHS), dashboard, Markdown investigation summary report.
5. RBAC (analyst/admin write, viewer read); deterministic synthetic dataset generator (seeded).

## Ghana context (honest scope)
Amounts are Ghana cedis (GHS); account references are fabricated (`GH-ACC-…`). Relevant public frameworks to consult for real deployments include the Bank of Ghana's cybersecurity directives for regulated institutions and Ghana's Data Protection Act, 2012 (Act 843) — **verify the current instruments and dates before relying on them**; this simulator models their spirit (monitoring, accountability) and claims no regulatory compliance. No real banking/customer data or payment-system access exists anywhere in this project.

## Non-functional requirements
Offline/local SQLite; PBKDF2 auth; parameterized SQL; HTML escaping; stdlib CSV parsing (no heavy dependencies required).

## Acceptance criteria
- `python scripts/run_demo.py` ingests the bundled dataset, opens cases for layered anomalies, records decisions, and writes evidence.
- Each scoring rule has a unit test; idempotent re-import verified; `python -m pytest -q` passes.
