# Ghana Fintech Fraud Monitoring — Investigation Summary (synthetic data)

- Transactions processed: 54 | Flagged: 5 | Open cases: 3
- Flagged value: GHS 106,300.00 | Bands: {'HIGH': 4, 'LOW': 1, 'MEDIUM': 1, 'MINIMAL': 48}

## Flagged transactions in the investigation queue
- Case #1 [HIGH score=80] GH-TX-9001 GHS 25,000.00 rules=HIGH_VALUE,NEW_BENEFICIARY,OFF_HOURS,NEW_DEVICE,ROUND_AMOUNT status=ESCALATED
- Case #4 [HIGH score=70] GH-TX-9003 GHS 50,000.00 rules=HIGH_VALUE,NEW_BENEFICIARY,OFF_HOURS,ROUND_AMOUNT status=OPEN
- Case #3 [HIGH score=70] GH-TX-9006 GHS 20,000.00 rules=HIGH_VALUE,VELOCITY,NEW_ACCOUNT,ROUND_AMOUNT status=OPEN
- Case #5 [HIGH score=65] GH-TX-9004 GHS 9,500.00 rules=VELOCITY,NEW_BENEFICIARY,NEW_DEVICE,NEW_ACCOUNT status=OPEN
- Case #2 [MEDIUM score=45] GH-TX-9002 GHS 1,800.00 rules=VELOCITY,NEW_DEVICE,NEW_ACCOUNT status=CLEARED

All transactions are synthetic training data in Ghana cedis (GHS). No real banking/customer data is represented.
