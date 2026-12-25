# Contributing

1. Branch from `main`; add tests for new rules/behaviour.
2. Run `python -m pytest -q` and `ruff check src tests scripts`.
3. Run `python scripts/run_demo.py`; commit only genuine generated evidence.
4. Synthetic data only — never real customer, account, or banking data; never claim access to real payment systems.
