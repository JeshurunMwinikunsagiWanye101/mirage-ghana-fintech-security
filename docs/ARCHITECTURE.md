# Architecture — Ghana Fintech Security Monitor (P08)

```mermaid
flowchart LR
    CSV[data/transactions.csv<br/>synthetic GHS] --> ING[POST /api/transactions/import-csv]
    ING --> ENG[domain.py scoring<br/>7 configurable rules]
    ENG --> DB[(SQLite<br/>transactions · cases · users · audit)]
    ENG -->|flagged >= threshold| QUEUE[Investigation queue]
    QUEUE --> DEC[Analyst decision API]
    DB --> ST[Stats + dashboard]
    DB --> REP[Markdown investigation report]
```

## Modules
| Module | Responsibility |
|---|---|
| `domain.py` | Validation, CSV parsing, configurable scoring, summaries |
| `app.py` | Ingestion, queue/decisions, stats, reports, dashboard; RBAC; audit |
| `scripts/generate_data.py` | Deterministic synthetic dataset (seed 42) |
| `db.py` / `security.py` / `config.py` | Schema; PBKDF2/sessions; env config |

## Trust boundaries
- CSV is untrusted input: bounded size/rows, strict column/type checks, deduplication by `tx_ref`.
- No external calls; no real payment rails.
