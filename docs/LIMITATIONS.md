# Limitations & Future Improvements — P08

- Heuristic point scoring only: no ML models, entity-graph features, or peer-group baselines; thresholds are demonstrably tunable but not calibrated on real fraud data (none may be used here).
- Batch CSV ingestion only (no streaming/event-driven pipeline).
- Single-currency (GHS) synthetic modelling; no FX, fees, or settlement logic.
- Cases are per-transaction; multi-transaction ring/structuring case linkage is future work.
- Single-node SQLite; minimal dashboard.
- Future: pandas-based feature engineering, case-linking/graph views, configurable rule-set persistence via API, export to case-management formats.
