# Evaluation

Recorded on December 8, 2026 (IST), using Python 3.12.13 on Windows. Reproduce with `uv run --locked python -m evaluation.run` and `uv run --locked pytest -q`.

| Measure | Observed result |
| --- | --- |
| Static analysis precision | 9 true positives / 9 predicted rule and fixture pairs |
| Static analysis recall | 9 true positives / 9 labeled rule and fixture pairs |
| Retrieval hit rate | 11/11 in the top result and 11/11 in the top three |
| Fallback recommendation validity | 9/9 contained all four required guidance fields |
| Fallback recommendation grounding | 9/9 cited a retrieved passage and matched its four guidance fields |
| Readiness score | 74 flawed, 100 improved |
| Warm local median latency | 10.81 ms |
| Warm local p95 latency | 55.67 ms |
| Live GitHub smoke test | 3,291 ms, 10/10 eligible files read, score 97, report retrieved from SQLite |
| Automated failure handling | Invalid URLs, upstream redirects, GitHub quota and missing snapshots, timeouts, oversized requests, service quotas, invalid model claims, duplicate model items, malformed output, and provider errors exercised |

The latency run measured 50 repetitions per fixture after index initialization and included static analysis, scoring, and fallback retrieval. It excluded GitHub, inference, HTTP, and storage. The live check was one unauthenticated audit of `pypa/sampleproject` at `621e4974ca25ce531773def586ba3ed8e736b3fc` from the local app. Timing varies by host, cache, and upstream quota.

The labels in `evaluation/fixtures.json` identify expected rule IDs per fixture. Metrics use rule presence, so duplicate locations for the same rule do not increase the true-positive count. The expected guidance topic is hand-defined for each of the 11 rules. The paired fixtures and retrieval labels were developed with the implementation. These results measure the test cases and do not estimate performance across public repositories. The fixture score change measures the observable changes, including the presence of a test file and deployment and CI definitions. It does not assess whether these configurations would run.

The API tests cover report persistence, sample comparison, and documented HTTP failure responses. Mocked Groq tests cover accepted exact citations and fallback on unsupported output, duplicates, malformed JSON, and provider failure. No live Groq latency or quality claims were measured. The small corpus and exact passage constraint limit the variety of explanations.

## Repository-level checks across languages

The current harness includes both Python and Java fixture pairs. On Python 3.12, the scoring version 2 fixture run detected all 14 labeled rule and fixture pairs with no extra or missed pairs. The expected guidance ranked first for all 12 rule queries, and all 14 built-in recommendations matched their cited passages. The 200 warm local iterations took 1.53 ms median and 8.32 ms p95. This run excludes GitHub, inference, HTTP, and storage.

The Python fixtures scored 74 and 100 across seven assessed categories. The Java fixtures scored 83 and 100 across five assessed categories. Java build, test, CI, and deployment evidence comes from the repository index. The Java scores exclude code quality and error handling because the scanner did not analyze Java source.

A local run against live GitHub snapshots returned a repository-level report for Spring Petclinic with 64 recognized paths and Maven and Gradle files. Express returned 149 recognized paths and a package manifest. JobImpact-AI retained all seven assessed categories and a score of 91. The three runs verify the audit paths, while fixture labels provide the measured rule correctness.
