# Development status

## Phase 1

Cloned the public repository and preserved its initial commit. Added the product requirements, architecture diagram, roadmap, and workspace conventions. No runtime checks apply to this documentation phase.

## Phase 2

Added a fixed-destination GitHub client, commit-pinned snapshots, source and configuration checks, redacted evidence, and deterministic category scoring. The rule catalog uses Python AST and configuration conventions instead of invoking third-party analyzers on repository code.

The first engine check covered URL validation, fixed-host retrieval, blob limits, redaction, and GitHub error classification.

Engine verification passed all 11 tests on Python 3.12.

## Phase 3

Added a curated, cited knowledge base, fitted latent-semantic retrieval with a lexical signal, and optional extractive Groq recommendations. The server validates each answer against the cited passage and falls back per rule when validation fails.

Retrieval and mocked Groq checks passed all six tests.

## Phase 4

Added the FastAPI audit and sample-report endpoints, bounded SQLite storage, request limits, and the React dashboard. The production frontend build passed. The browser workflow covered the sample, location-based evidence, severity filtering, roadmap links, improved sample, invalid input, and a live GitHub audit. At a 375 CSS pixel content width both the landing page and the report fit without horizontal overflow.

## Phase 5

19 automated tests passed. Paired fixtures scored 74 and 100. Retrieval returned the expected first topic for all 11 rule queries. All nine deterministic recommendations matched their citations. A live GitHub smoke test read all 10 eligible files and verified persistence. The model integration was exercised with mocked HTTP responses.

## Phase 6

Added a non-root Docker image, GitHub Actions checks, and a Railway service definition with a readiness route. The verified local run used the production frontend build and FastAPI. The container build and smoke test are configured for GitHub-hosted CI. Public deployment requires a connected hosting project.

The first CI run built the image. A readiness probe hit a connection reset during container startup. The smoke check now retries transient startup errors within a bounded window.

## Phase 7

Completed the README, two-minute demo script, architecture diagram, and engineering reflection draft. The README identifies optional credentials and explains how to reproduce evaluation results.
