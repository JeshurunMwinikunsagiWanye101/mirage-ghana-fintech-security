# Security — Ghana Fintech Security Monitor (P08)

- **Synthetic data only.** Every transaction, account reference, and amount is fabricated for training. No real customer data, bank credentials, or payment-system access exists in this codebase.
- Input hardening: CSV size/row caps, strict type/range validation per field, `tx_ref` uniqueness/deduplication.
- PBKDF2-HMAC-SHA256 password hashing; session tokens stored as digests; RBAC (viewer read-only); audit trail for imports and decisions.
- Parameterized SQL; HTML escaping in dashboard.
- Regulatory note: Bank of Ghana cybersecurity directives and the Data Protection Act, 2012 (Act 843) are relevant context for real Ghanaian deployments — verify current versions/dates with the regulator; this lab does not claim compliance with them.
- Demo passwords are lab defaults; override via `.env` outside a lab.

## Post-audit hardening (SEC-01/SEC-02)

- No coded default credentials: seed passwords must come from environment variables; create_app fails fast before opening the database if unset.
- Sessions expire (FINTECH_SESSION_TTL_SECONDS, default 28800, bounded 60..604800) and are enforced on every authenticated request; legacy tokens without expiry are rejected.
- Login throttling: FINTECH_LOGIN_MAX_ATTEMPTS consecutive failures (default 5) lock the account for FINTECH_LOGIN_LOCKOUT_SECONDS (default 300) with HTTP 429.


Deployment scope: throttling state is per-process; run a single instance (documented lab scope). Multi-instance deployments would need a shared throttle store.

