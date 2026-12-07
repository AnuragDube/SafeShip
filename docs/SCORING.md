# Readiness scoring

SafeShip starts each category at 100 points and applies deductions based on the observed findings. The overall score is the weighted mean rounded to the nearest integer, with half points rounded up.

| Category | Weight |
| --- | ---: |
| Security | 24% |
| Code quality | 16% |
| Testing | 18% |
| Deployment | 14% |
| Documentation | 9% |
| Dependencies | 11% |
| Error handling | 8% |

| Severity | Deduction | Meaning |
| --- | ---: | --- |
| High | 36 | Review first for potential exposure |
| Medium | 20 | An engineering gap that can cause a meaningful development or runtime setback |
| Low | 9 | A narrower maintainability or reproducibility issue |

One rule deducts once per file, even when it flags several lines. A repository-wide rule deducts once. Category scores floor at zero. The report can show up to 200 evidence rows while scoring all observations. Inference has no input into scoring.

An index can be incomplete, and the scanner reads a bounded subset of eligible files. GitHub-truncated indexes suppress repository-wide absence rules. Score comparisons are most informative when audits have similar coverage. A high score means the scanner observed few weighted deductions in scope. The heuristic can miss defects and surface patterns that need human review.
