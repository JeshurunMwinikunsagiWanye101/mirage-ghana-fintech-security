# QA & Security Review — Mirage Ghana Fintech Security Monitor (P08)

**Reviewer:** Portfolio Director (main session) performing the QA checklist directly.
**Delegation limitation:** Independent subagents were unavailable (platform usage limit). Separate post-build verification with claims re-executed; disclosed here and in the master report.
**Date:** 2026-12-25

## Verification executed

| Check | Result |
|---|---|
| `python -m pytest -q` | **10 passed** (each scoring rule, configurable thresholds, band edges, CSV/schema validation, bundled-dataset flagging, import idempotency, queue + decisions, RBAC) |
| `ruff check src tests scripts` | Clean after fixes |
| `bandit -r src -q` | Exit 0 after justified B608 suppression (constant clause keywords only; values bound) and B105 `bearer` false positive |
| Dataset | `python scripts/generate_data.py` → 54 synthetic GHS transactions (48 benign + 6 layered anomalies), deterministic |
| `python scripts/run_demo.py` | Exit 0; re-import inserts 0 (dedupe); 5 cases opened; top case GH-TX-9001 score 80 escalated; stats/report/dashboard verified. Evidence: `evidence/demo-transcript.txt`, `evidence/sample-investigation-report.md` |

## Findings

- **F-01 MEDIUM (fixed):** 14–16 ruff errors (unused noqa directives, B008 FastAPI idiom, implicit string concatenation in the report builder, `datetime.UTC`). Fixed via safe + reviewed unsafe fixes; final lint clean.
- **F-02 MEDIUM (fixed):** Bandit B608 remained after an initial multi-line suppression (nosec must sit on the flagged line). Restructured the cases query into a single-line `sql` assignment with `# nosec B608` and a justification comment; re-scan exit 0. Reviewer verified values remain bound parameters.
- **F-03 Honesty (pass):** Confirmed no real banking/customer data, no external calls, and no compliance/certification claims in code or docs; GHS context and Act 843 / BoG references are framed as "verify current instruments" context only.

## Gates

G1 PASS · G2 PASS · G3 PASS (10 tests) · G4 PASS · G5 PASS · G6 CONDITIONAL (Director QA; subagent unavailable — disclosed) · G7 PASS pending final master verification.

## Decision

**CONDITIONAL PASS** — no CRITICAL/HIGH findings remain.

## Addendum — Post-audit remediation (2026-12-27)

- SEC-01: removed coded default passwords; Settings.from_env now reads FINTECH_*_PASSWORD env vars (or explicit test/demo injection) and require_seed_passwords() fails fast before DB connect. Regression: test_missing_seed_passwords_fail_fast.
- SEC-02: sessions carry expires_at (migration for existing DBs; TTL env-configurable); login throttling with lockout (429). Regressions: test_session_expiry_enforced, test_login_throttling_locks_out.
- Verification: pytest 13 passed (10 original + 3 new); ruff clean (src tests scripts); bandit -r src clean; demo runs green. Evidence refreshed under evidence/.

