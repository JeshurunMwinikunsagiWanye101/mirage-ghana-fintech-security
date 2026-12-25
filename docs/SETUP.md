# Setup — Ghana Fintech Security Monitor (P08)

```powershell
python -m pip install -r requirements.txt
python scripts/generate_data.py          # (re)create data/transactions.csv if needed
$env:PYTHONPATH="src"
python -m uvicorn fintech_monitor.app:create_app --factory --host 127.0.0.1 --port 8000
```

Demo accounts: see `.env.example` (override outside a lab).

## Demonstration
```powershell
python scripts/run_demo.py
```
Writes `evidence/demo-transcript.txt` and `evidence/sample-investigation-report.md`.

## Tests
```powershell
python -m pytest -q
```

## CSV format
Columns: `tx_ref,account_ref,amount_ghs,tx_type,hour,beneficiary_new,device_new,account_age_days,velocity_last_hour`
