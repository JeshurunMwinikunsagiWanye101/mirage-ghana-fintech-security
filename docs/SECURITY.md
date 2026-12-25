# Security — Ghana Fintech Security Monitor (P08)

- **Synthetic data only.** Every transaction, account reference, and amount is fabricated for training. No real customer data, bank credentials, or payment-system access exists in this codebase.
- Input hardening: CSV size/row caps, strict type/range validation per field, `tx_ref` uniqueness/deduplication.
- PBKDF2-HMAC-SHA256 password hashing; session tokens stored as digests; RBAC (viewer read-only); audit trail for imports and decisions.
- Parameterized SQL; HTML escaping in dashboard.
- Regulatory note: Bank of Ghana cybersecurity directives and the Data Protection Act, 2012 (Act 843) are relevant context for real Ghanaian deployments — verify current versions/dates with the regulator; this lab does not claim compliance with them.
- Demo passwords are lab defaults; override via `.env` outside a lab.
