# Product requirements

SafeShip helps students assess visible engineering practices in a public GitHub repository and choose their next improvement. A student submits the repository root URL, reviews the score and evidence, follows the roadmap, and reruns the assessment after making changes.

The report covers security, code quality, testing, deployment, documentation, dependencies, and error handling. It discloses scan limits and uses a numerical educational heuristic. The audit must work without an inference key. The report identifies the origin of each recommendation.

Success means improved Python and Java fixtures score higher, the analysis can be reproduced, and a non-Python repository can receive a report. The repository baseline covers supported file conventions across languages. Python receives source-level analysis. Authentication, private repositories, exploit reproduction, link crawling, and code execution are outside the MVP.
