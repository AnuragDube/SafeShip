# SafeShip

From localhost to production.

SafeShip is an educational production-readiness auditor for public Python repositories. It aims to identify observable engineering gaps and translate them into prioritized, evidence-backed learning recommendations.

## MVP
- Bounded, read-only GitHub repository ingestion; never execute repository code.
- Static checks for security, testing, maintainability and deployment configuration.
- Transparent heuristic scoring, with coverage and limitations reported.
- Retrieval-grounded AI explanations with deterministic fallback.
- Web dashboard and reproducible evaluation fixtures.

## Status
Development in progress. No production certification, deployment or benchmark results are claimed yet.

## Security
Never commit credentials. Treat repository contents as untrusted input; do not send raw secrets or source files to external AI services. Findings are educational indicators, not guarantees of security or deployability.
