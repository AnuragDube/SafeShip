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

Commit and blob identifiers pin a scan to a snapshot. The ingestion service keeps bounded files in memory. Rules emit structured evidence and the scoring engine consumes only findings and coverage. The recommendation service receives trusted rule descriptions and guidance, then the report joins the results locally.
