# Architecture

```mermaid
flowchart LR
    UI["React dashboard"] --> API["FastAPI audit endpoint"]
    API --> GH["Bounded GitHub REST client"]
    GH --> RULES["Static rules and coverage"]
    RULES --> SCORE["Deterministic score"]
    RULES --> RAG["Semantic guidance retrieval"]
    KB["Curated engineering guidance"] --> RAG
    RAG --> AI["Groq or deterministic explanation"]
    SCORE --> REPORT["Audit report"]
    AI --> REPORT
    REPORT --> DB["SQLite reports"]
    REPORT --> UI
```

Commit and blob identifiers pin a scan to a snapshot. The Git tree supplies repository-level evidence across languages. The ingestion service fetches bounded blobs for Python source and requirements checks and keeps them in memory. The scoring engine consumes findings and assessed categories. The recommendation service receives trusted rule descriptions and guidance, then the report joins the results locally.
