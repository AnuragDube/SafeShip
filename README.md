# SafeShip

**From localhost to production.**

SafeShip is a production readiness auditor for students building with Python. Paste a public GitHub repository URL to see observable engineering gaps, the evidence behind each deduction, and a prioritized learning roadmap. Built for the ATRISI ML/AI internship builder challenge.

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
2. Python AST and file checks assess security, quality, testing, deployment, documentation, dependency practices, and error handling. Findings carry rule IDs, source locations, and redacted observations.
3. Deterministic scoring applies severity deductions per distinct rule and file, combines weighted categories, and reports the limits of the scan.
4. A scikit-learn index fits TF-IDF and a low-dimensional latent semantic representation over curated guidance. It retrieves passages from trusted rule descriptions. Groq selects cited text for up to five prioritized rules. The server verifies each selection against the retrieved passage and uses a deterministic fallback for the rest.
5. The React and TypeScript dashboard displays scores, findings, and recommendations. SQLite stores recent derived reports.

The project uses FastAPI, HTTPX, Pydantic, scikit-learn, React, Vite, TypeScript, CSS, SQLite, pytest, GitHub Actions, and Docker. [Architecture diagram](docs/ARCHITECTURE.md) · [Scoring methodology](docs/SCORING.md) · [Security model](docs/SECURITY.md)

## Results

The synthetic fixture pair scored **74 → 100**. The labeled fixture run detected all nine expected rule and fixture pairs with zero extra pairs. Guidance retrieval returned the expected top result for all 11 rule queries. All nine fallback recommendations matched their cited passages. These are small, implementation-aligned checks. A live smoke test scanned 10 eligible files from `pypa/sampleproject`, persisted the report, and returned a score of 97. [Evaluation methods and results](docs/EVALUATION.md)

```sh
uv run --locked ruff check backend tests evaluation
uv run --locked ruff format --check backend tests evaluation
uv run --locked pytest -q
uv run --locked python -m evaluation.run
npm --prefix frontend run build
```

## Scope and deployment

SafeShip analyzes selected public Python repository files. It never runs audited code. Runtime behavior, dependency advisories, private repositories, and deployment health are outside the MVP. The score is an educational estimate based on the observed snapshot. Coverage notes explain which files and checks could contribute.

The Docker image serves the UI and API together. A public deployment needs a Docker-capable hosting account. [Deployment guide](docs/DEPLOYMENT.md) · [Demo script](docs/DEMO.md) · [Roadmap](docs/ROADMAP.md) · [Learning reflection](docs/REFLECTION.md)

AI assisted with implementation, test development, and documentation. The evaluation reports observations from executed checks. The product’s optional inference step selects curated guidance and has no input into scoring.
