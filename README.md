# SafeShip

**From localhost to production.**

SafeShip helps students audit production readiness for public GitHub repositories. Paste a repository URL to see observable engineering gaps, the evidence behind each deduction, and a prioritized learning roadmap. Built for the ATRISI ML/AI internship builder challenge.

[Try SafeShip on Render](https://safeship.onrender.com/). Choose **Explore sample report** or audit [JobImpact-AI](https://github.com/AnuragDube/JobImpact-AI). A first visit after inactivity may take about a minute. [Render Free limits](https://render.com/docs/free)

## Run locally

Install Python 3.12 via uv and use Node.js 22.12 or newer.

```sh
uv sync --locked --python 3.12
npm --prefix frontend ci --no-audit --no-fund
npm --prefix frontend run build
uv run --locked uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000), select **Explore sample report**, or audit `https://github.com/pypa/sampleproject`. For Vite development, leave the backend on port 8000 and run `npm --prefix frontend run dev` in another terminal.

Configuration is optional. Copy `.env.example` to `.env` for local overrides. `GITHUB_TOKEN` raises GitHub request quota. `GROQ_API_KEY` enables AI-selected guidance, and `GROQ_MODEL` overrides the default model. `SAFESHIP_DB` changes the SQLite path. The app supports keyless operation through GitHub’s public API and built-in guidance.

## How it works

1. FastAPI validates the root GitHub URL and fetches an eligible, bounded snapshot from the GitHub REST API.
2. Repository-level checks assess test paths, CI, build and dependency files, deployment definitions, documentation, and tracked environment files across languages. Python projects also receive source-level checks for hardcoded credentials, debug settings, maintainability, and exception handling. Findings carry rule IDs, locations, and redacted observations.
3. Deterministic scoring applies severity deductions per distinct rule and file, combines weighted categories, and reports the limits of the scan.
4. A scikit-learn index fits TF-IDF and a low-dimensional latent semantic representation over curated guidance. It retrieves passages from trusted rule descriptions. Groq selects cited text for up to five prioritized rules. The server verifies each selection against the retrieved passage and uses a deterministic fallback for the rest.
5. The React and TypeScript dashboard displays scores, findings, and recommendations. SQLite stores recent derived reports.

The project uses FastAPI, HTTPX, Pydantic, scikit-learn, React, Vite, TypeScript, CSS, SQLite, pytest, GitHub Actions, and Docker. [Architecture diagram](docs/ARCHITECTURE.md) · [Security model](docs/SECURITY.md)

### Readiness scoring

Every assessed category starts at 100. High severity findings deduct 36 points for potential exposure. Medium findings deduct 20 for engineering gaps with meaningful impact. Low findings deduct 9 for narrower maintainability or reproducibility issues. Each rule deducts at most once per file, and each repository-wide rule deducts once. Category scores floor at zero.

| Category | Weight |
| --- | ---: |
| Security | 24% |
| Code quality | 16% |
| Testing | 18% |
| Deployment | 14% |
| Documentation | 9% |
| Dependencies | 11% |
| Error handling | 8% |

The overall score uses only assessed categories and normalizes their base weights. The weighted mean rounds to the nearest integer, with half points rounded up. The report shows up to 200 findings and scores all observations. Truncated GitHub indexes suppress repository-wide absence checks. Compare results with similar scan coverage and scoring versions.

## Results

The paired fixtures scored **74 → 100** for Python and **83 → 100** for Java. The Java score covers repository-level checks. The labeled fixtures and guidance checks can be reproduced locally. These small fixtures were designed alongside the rule catalog. [Evaluation methods and results](docs/EVALUATION.md)

```sh
uv run --locked ruff check backend tests evaluation
uv run --locked ruff format --check backend tests evaluation
uv run --locked pytest -q
uv run --locked python -m evaluation.run
npm --prefix frontend run build
```

## Scope and deployment

SafeShip accepts any public GitHub repository with a readable snapshot. Test, build, and deployment conventions are inferred from filenames and paths. The report shows detected languages, recognized files, and unassessed categories. Source parsing is currently available for Python, and requirements files receive a version-constraint check. Runtime behavior, dependency advisories, private repositories, and deployment health are outside the scan. The auditor never runs repository code.

The Docker image serves the UI and API from one origin. These commands build and start it locally.

```sh
docker build -t safeship .
docker run --rm -p 127.0.0.1:8000:8000 safeship
```

On Render, create a **Web Service** from `main`, select **Docker**, choose the **Free** instance type, and set the health check to `/api/health`. Add a read-only `GITHUB_TOKEN` under **Environment** for live audits. Set `GROQ_API_KEY` there to enable optional model-selected guidance. Use one instance with one worker. Render Free clears the SQLite report store when the service restarts or sleeps. [Render web service setup](https://render.com/docs/web-services) · [Roadmap](docs/ROADMAP.md)

AI assisted with implementation, test development, and documentation. The evaluation reports observations from executed checks. The product’s optional inference step selects curated guidance and has no input into scoring.
