# Repora

**Your GPS for unfamiliar codebases.** Explore a public GitHub repository, trace change impact, or investigate an issue or pull request directly from the Chrome Side Panel.

Repora pairs a Manifest V3 Chrome extension with a Django REST backend that builds commit-pinned repository snapshots. Every search result, dependency trace, issue match, PR symbol diff, and AI answer stays anchored to indexed repository evidence, explicit coverage boundaries, and commit-pinned GitHub links.

[Screenshots](#screenshots) · [Key Features](#key-features) · [Getting Started](#getting-started) · [How It Works](#how-it-works) · [API Overview](#api-overview) · [Testing](#testing--verification)

---

## Screenshots

### Repository Overview in the Chrome Side Panel

![Repora Side Panel showing repository overview alongside a public GitHub repository](docs/screenshots/overview-sidepanel.jpg)

*Repora running beside a public GitHub repository—displaying the commit-pinned snapshot (`branch · commit`), explicit partial-coverage notice, project blueprint, file/symbol totals, and detected technologies & entry points.*

### Architecture, Dependencies & Evidence-Grounded AI

| Architecture Dependency Graph | Dependencies & Hub Metrics | Ask Repora AI |
| :---: | :---: | :---: |
| <img src="docs/screenshots/architecture-dependency-graph.png" alt="Repora Architecture tab showing an interactive SVG dependency graph" width="260" /> | <img src="docs/screenshots/dependencies-metrics.png" alt="Repora Dependencies tab showing cycle checks and high fan-in core hubs" width="260" /> | <img src="docs/screenshots/ask-repora-ai.png" alt="Ask Repora AI tab returning an evidence-backed codebase answer" width="260" /> |
| Interactive pure-SVG module graph with pan/zoom, layer views, module filtering, and connection counts. | Circular import checks paired with high fan-in core hubs and high fan-out coupled modules. | Evidence-grounded answers citing indexed files and line ranges with pre-query secret redaction. |

---

## Key Features

- **Overview & Start Here**: Builds a commit-pinned file tree, language distribution, manifest-backed framework and package-manager detection (`package.json`, `pyproject.toml`, `requirements*.txt`, `go.mod`, `Gemfile`, `pom.xml`, `build.gradle*`), startup entry-point candidates (distinguishing Python `__main__` guards from filename conventions), and explicit snapshot coverage metrics.
- **Find Code & File Inspection**: Deterministic search across indexed symbols, literal routes, imports, file paths, and redacted source text (up to 64,000 characters per sampled file), with filters for `language`, `directory`, `extension`, `type`, `is_test_file`, and `is_config_file`. Opening a file shows signatures, line numbers, commit-pinned GitHub links, incoming/outgoing imports, and suggested tests.
- **Architecture & Dependency Explorer**: Renders an interactive pure-SVG file architecture graph grouped by inferred layers alongside DFS circular-dependency cycle detection and fan-in / fan-out hub analysis with edge provenance.
- **Impact Analysis**: Traces bounded upstream and downstream static imports (depth `1`–`4`, capped at `100` results per direction) with hop-by-hop import traces, runtime/deployment path conventions, and an interactive blast-radius graph.
- **Issue Intelligence**: Extracts structured issue sections, stack traces, file paths, identifiers, routes, and explicit `#number` / GitHub URL links from issue bodies and up to `250` comments; ranks candidate files and candidate test files with matching reasons; and supports evidence-grounded AI change plans.
- **Pull Request Intelligence & Explainable Risk**: Collects paginated changed-file metadata (preserving rename paths), commits, reviews, and redacted patch previews (capped at `5,000` characters); compares Python AST declarations between the merge base and PR head (up to `20` Python files within a wall-clock budget); computes impact and candidate tests; and assigns heuristic risk levels (`low`, `medium`, `high`, `critical`, or `unknown`) with explicit signals and caveats.
- **Ask Repora (Evidence-Grounded AI)**: Retrieves ranked evidence snippets, import edges, and active issue/PR context into escaped, secret-redacted prompts; calls OpenRouter or Gemini with configured failover; validates cited paths and line ranges against retrieved evidence; and falls back to deterministic indexed findings when no provider key is set or citations fail validation.
- **Local Investigation Workspace & Export**: Pin files (preserving their original commit-pinned GitHub revision URLs), keep per-context notes in Chrome local storage (`chrome.storage.local`), and copy or download issue and PR investigation reports as Markdown.

---

## Tech Stack

- **Browser Extension (`repora-extension/`)**: Chrome Manifest V3 (v`0.3.0`), pure vanilla HTML5, CSS, and ES6 modules (zero frontend frameworks or bundlers), Chrome Side Panel API, `chrome.storage.local`, and a content script listening to GitHub Turbo/PJAX navigation events.
- **Backend API (`repora-backend/`)**: Python `3.12`, Django (`>=5.0,<5.2`), Django REST Framework (`>=3.14.0`), `django-cors-headers`, `requests`, `python-dotenv`.
- **Database**: SQLite (`db.sqlite3`) by default for local development; PostgreSQL (`psycopg2-binary`) supported via environment variables.
- **Production Runtime**: Gunicorn WSGI (`requirements/production.txt`).
- **Code Analysis**: Python standard-library `ast` module; regex/pattern analyzers for JavaScript, TypeScript, Java, Go, C/C++, and Rust; manifest parsers using `json`, `tomllib`, and regex.
- **AI Providers (Optional)**: OpenRouter (default `anthropic/claude-3.5-sonnet`), Google Gemini (default `gemini-1.5-pro`), and a built-in deterministic fallback provider.

---

## Prerequisites

- **Python 3.12** (uses `tomllib` and Django 5.x)
- **Google Chrome** (or Chromium) with Side Panel support and Developer Mode enabled
- **Node.js 22+** *(optional)* — required only for running the extension unit tests and headless Chrome smoke test
- **GitHub Personal Access Token** *(optional, recommended)* — raises the GitHub REST API rate limit from `60` requests/hour (unauthenticated) to `5,000` requests/hour
- **OpenRouter / Gemini API Key** *(optional)* — enables LLM synthesis in **Ask AI** and AI planning endpoints; without keys, Repora uses its deterministic fallback

---

## Getting Started

### 1. Start the Backend (`repora-backend`)

#### Windows (PowerShell)

```powershell
Set-Location repora-backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env   # Only for a new local configuration
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

#### macOS / Linux (bash/zsh)

```bash
cd repora-backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env   # Only for a new local configuration
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

Verify the backend is healthy by opening `http://127.0.0.1:8000/api/health/`.

> **Tip:** Add `GITHUB_TOKEN=<your-token>` to `repora-backend/.env` if you plan to analyze medium/large repositories or inspect multiple issues and PRs, as unauthenticated GitHub API requests are capped at 60/hour. Keep all GitHub and AI keys strictly in the backend environment.

### 2. Load the Chrome Extension (`repora-extension`)

1. Open `chrome://extensions` in Google Chrome.
2. Enable **Developer mode** (top-right toggle).
3. Click **Load unpacked** and select the `repora-extension/` directory.

### 3. Explore a Repository

1. Open any **public** GitHub repository, issue (`/issues/<number>`), or pull request (`/pull/<number>`).
2. Click the **Repora** icon in the Chrome toolbar to open the Side Panel.
3. Click **Analyze** to create or load the commit-pinned snapshot.
4. Navigate across the panel tabs (`Issue`, `PR Impact`, `Overview`, `Impact`, `Dependencies`, `Tests`, `Architecture`, `Start Here`, `Find Code`, `Investigation`, `Ask AI`).
5. Use the header refresh button (`🔄`) to force a rebuild and bypass cached snapshots/blobs.

---

## Project Structure

```text
Repora/
├── docs/                                # Detailed technical specifications, screenshots, and guides
│   ├── screenshots/                     # Side Panel screenshots embedded in README.md
│   │   ├── architecture-dependency-graph.png
│   │   ├── ask-repora-ai.png
│   │   ├── dependencies-metrics.png
│   │   └── overview-sidepanel.jpg
│   ├── AI_SYSTEM.md
│   ├── ANALYSIS_ENGINE.md
│   ├── API.md
│   ├── ARCHITECTURE.md
│   ├── CHANGELOG.md
│   ├── CONTRIBUTING.md
│   ├── FEATURES.md
│   ├── IMPACT_ANALYSIS.md
│   ├── ISSUE_INTELLIGENCE.md
│   ├── PERFORMANCE.md
│   ├── PR_INTELLIGENCE.md
│   ├── RISK_SCORING.md
│   ├── SECURITY.md
│   └── TESTING.md
├── repora-backend/
│   ├── apps/
│   │   ├── ai/                          # Prompt builders, OpenRouter/Gemini/fallback providers, citation validator
│   │   ├── analysis/                    # Models, repository indexer, dependency/impact/issue/PR/risk/test engines
│   │   │   ├── analyzers/               # Python AST, JS, TS, and generic (Java/Go/C/C++/Rust) analyzers
│   │   │   └── migrations/
│   │   ├── repositories/                # Repository model, GitHub URL parser/validator, health & resolve views
│   │   └── search/                      # Multi-layered symbol, route, path, and redacted-text search
│   ├── config/                          # Django settings, root URL routing, WSGI/ASGI entry points
│   ├── core/                            # GitHub REST client, caching/versioning, exception handler, security/redaction
│   ├── requirements/                    # base.txt, development.txt, production.txt (gunicorn + psycopg2-binary)
│   ├── tests/                           # Service, v0.2 change intelligence, and REST integration test suites
│   ├── .env.example
│   ├── manage.py
│   ├── README.md
│   └── requirements.txt
├── repora-extension/
│   ├── assets/                          # Extension SVG logo
│   ├── icons/                           # PNG icons (16, 32, 48, 128)
│   ├── src/
│   │   ├── api/                         # Backend REST client (defaults to http://localhost:8000) and GitHub helpers
│   │   ├── background/                  # MV3 service worker (sidePanel behavior & tab URL broadcasts)
│   │   ├── content/                     # GitHub Turbo/PJAX navigation observer
│   │   ├── sidepanel/                   # Panel shell, app controller, loading/error components, and 11 view modules
│   │   ├── styles/                      # CSS reset, design variables, shared utilities
│   │   └── utils/                       # URL parser, validators, HTML/URL escaping, formatters, Chrome storage wrapper
│   ├── tests/                           # Node unit tests and headless Chrome DevTools smoke test
│   ├── generate_icons.py
│   ├── manifest.json
│   └── README.md
├── LICENSE                              # MIT License
├── PRODUCT_AUDIT.md                     # Baseline product audit and v0.3 upgrade summary
└── README.md
```

---

## How It Works

```text
GitHub Tab (github.com)
  │  Turbo / PJAX navigation events
  ▼
content/github-detector.js ──▶ background/service-worker.js ──▶ sidepanel/app.js
                                                                     │
  Chrome local storage ◀── Investigation Pins & Notes                │ REST JSON
  (chrome.storage.local)                                             ▼
                                                           Django REST Backend
                                                         (repora-backend/config/urls.py)
                                                                     │
                             ┌───────────────────────────────────────┼───────────────────────────────────────┐
                             ▼                                       ▼                                       ▼
                   GitHub REST Client                      Analysis & Search                       AI Provider Chain
                  (core/github_client.py)                (apps/analysis & search)               (OpenRouter → Gemini → Fallback)
                             │                                       │                                       │
                             └───────────────▶ Atomic Commit-Pinned Snapshot ◀───────────────────────────────┘
                                              (SQLite / PostgreSQL models)
```

1. **Context Detection**: The content script and service worker broadcast GitHub tab updates to the Side Panel, which parses the URL into `repo`, `issue`, or `pull_request` context (including bounded `ref_candidates` for branch names containing slashes).
2. **Snapshot Resolution & Reuse**: The backend validates repository visibility (public only), resolves the ref to a `commit_sha` and `tree_sha`, and reuses an existing completed snapshot for `(repository, branch, commit_sha, analysis_version)` unless `force=true` or the tree SHA changed. Unchanged blobs also leverage a 1-hour in-process parser cache.
3. **Outside-Transaction Indexing**: Tree filtering, priority file selection, AST/heuristic parsing, secret redaction, and import resolution run before opening an atomic database transaction to publish `RepositoryFile`, `Symbol`, and `Relationship` rows.
4. **Investigation Continuity**: Issue and PR analyses record `analysis_snapshot` provenance; mismatches between a saved investigation snapshot and a requested AI action return HTTP `409`.

---

## Coverage, Limits & Security Boundaries

Repora separates **operation completion** from **analysis coverage** so gaps are always visible in the UI and API responses:

| Dimension | Behavior & Limits |
| --- | --- |
| **Repository Scope** | Public `github.com` repositories only; private and internal repositories are rejected (`404`) and revalidated on status/refresh checks. |
| **Language Parsers** | **Python** (`.py`) uses native `ast` parsing (symbols, imports, literal dynamic imports, Django `urlpatterns` routes, `__main__` guards). **JavaScript / TypeScript** (`.js`, `.jsx`, `.mjs`, `.cjs`, `.ts`, `.tsx`, `.mts`, `.cts`) use regex/pattern extraction. **Java, Go, C/C++, and Rust** receive limited heuristic extraction; other text files use fallback handling. |
| **Indexing Budgets** | Samples up to **40** prioritized source/config/entry-point files per snapshot (`>250,000` bytes skipped; **70s** source deadline). Exact text search indexes up to **64,000** redacted characters per sampled file (`25` max search results). |
| **Issue & PR Budgets** | Issue collection fetches up to **250** comments. PR symbol comparison uses two-revision Python AST diffing at the merge base and head, bounded to **20** Python files and a **55s** wall-clock budget; stored patch previews are redacted and capped at **5,000** characters. |
| **Impact Traversal** | Static import BFS bounded to depth `1`–`4` (default `2`) and `100` results per direction. Test suggestions and runtime/deployment groupings are investigation signals, not test execution results. |
| **Secret & XSS Protection** | Excludes `.env*`, `*.pem`, `*.key`, `id_rsa*`, `credentials.*`, `secrets.*`, `service-account.json`, `.aws/credentials`, `.npmrc`, symlinks, and vendor/build folders (`node_modules`, `.venv`, `dist`, `build`, `target`, etc.). Redacts common secret patterns before storing excerpts/patches or calling AI providers, wraps untrusted content in XML isolation tags, and restricts panel-generated links to GitHub HTTPS. |

---

## Environment Variables

Configure these in `repora-backend/.env` (see [repora-backend/.env.example](repora-backend/.env.example)):

| Variable | Default | Description |
| --- | --- | --- |
| `DEBUG` | `True` | Enables anonymous development requests, local CORS regex for `chrome-extension://*`, and dev fallback `SECRET_KEY`. Set `False` in production. |
| `DJANGO_SECRET_KEY` | Dev key when `DEBUG=True` | Required whenever `DEBUG=False`; raises `ImproperlyConfigured` if missing outside development. |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated hostnames (wildcard `*` is ignored). |
| `CORS_ALLOWED_ORIGINS` | *(empty)* | Comma-separated allowed origins for hosted extension/API clients (applies to `/api/*`). |
| `REPORA_ANON_RATE` | `180/min` | DRF `AnonRateThrottle` rate limit. |
| `REPORA_USER_RATE` | `300/min` | DRF `UserRateThrottle` rate limit. |
| `POSTGRES_DB` | *(empty)* | PostgreSQL database name. When empty, SQLite (`db.sqlite3`) is used. |
| `POSTGRES_USER` | *(empty)* | PostgreSQL username. |
| `POSTGRES_PASSWORD` | *(empty)* | PostgreSQL password. |
| `POSTGRES_HOST` | `localhost` | PostgreSQL hostname. |
| `POSTGRES_PORT` | `5432` | PostgreSQL port. |
| `GITHUB_TOKEN` | *(empty)* | Optional GitHub PAT for `5,000` req/hr allowance (vs `60` req/hr unauthenticated). |
| `GITHUB_API_BASE_URL` | `https://api.github.com` | Base URL for GitHub REST API requests. |
| `AI_PRIMARY_PROVIDER` | `openrouter` | First external provider in the AI chain (`openrouter` or `gemini`). |
| `AI_FALLBACK_PROVIDER` | `gemini` | Secondary external provider before `deterministic_fallback`. |
| `OPENROUTER_API_KEY` | *(empty)* | Optional OpenRouter API key. |
| `OPENROUTER_MODEL` | `anthropic/claude-3.5-sonnet` | OpenRouter model identifier. |
| `GEMINI_API_KEY` | *(empty)* | Optional Google Gemini API key. |
| `GEMINI_MODEL` | `gemini-1.5-pro` | Gemini model identifier. |

---

## API Overview

All endpoints exchange `application/json`. When `DEBUG=True`, anonymous requests are permitted for local extension development; when `DEBUG=False`, clients must authenticate via DRF `TokenAuthentication` (`Authorization: Token <key>`) or `SessionAuthentication`.

| Group | Primary Endpoints |
| --- | --- |
| **Health & Repository** | `GET /api/health/` · `POST /api/repositories/resolve/` · `GET /api/repositories/{id}/` · `POST /api/repositories/analyze/` |
| **Snapshot Inspection** | `GET /api/repositories/{analysis_id}/status/` · `overview/` · `tree/` · `architecture/` · `start-here/` · `dependencies/` · `impact/?file={path}&depth=2` · `files/{file_path}/` |
| **Code Search** | `POST /api/repositories/{analysis_id}/search/` |
| **Issues** | `POST /api/repositories/{repo_id}/issues/{number}/analyze/` · `GET .../issues/{number}/` · `related-files/` · `related-tests/` |
| **Pull Requests** | `POST /api/repositories/{repo_id}/pull-requests/{number}/analyze/` · `GET .../pull-requests/{number}/` · `changed-files/` · `changed-files/{file_id}/patch/` · `changed-symbols/` · `impact/` · `risk/` · `tests/` |
| **AI & Planning** | `POST /api/repositories/{analysis_id}/ask/` · `POST /api/ai/issue-plan/` · `POST /api/ai/pr-impact-summary/` · `POST /api/ai/change-plan/` · `POST /api/ai/explain-risk/` · `POST /api/ai/suggest-tests/` |

See [docs/API.md](docs/API.md) for full request/response contracts and status codes (`409` on snapshot/revision conflicts, `429` on throttling).

---

## Testing & Verification

### Backend Tests (Django)

From `repora-backend/` (with the virtual environment activated):

```powershell
python manage.py test tests
python manage.py check
python manage.py makemigrations --check --dry-run
```

You can also run the standalone test runner from `repora-backend/`:

```powershell
python tests/run_all_tests.py
```

### Extension Tests (Node 22+ & Chrome)

From the repository root:

```powershell
# Unit tests for GitHub URL parser, validators, and formatters
node repora-extension/tests/extension-tests.js

# Headless Chrome MV3 side-panel smoke test with fixture API responses
node repora-extension/tests/browser-smoke.mjs
```

If Chrome is installed outside the default Windows path (`C:/Program Files/Google/Chrome/Application/chrome.exe`), pass the executable path as the first argument to `browser-smoke.mjs`.

See [docs/TESTING.md](docs/TESTING.md) for live verification steps against public GitHub repositories.

---

## Production Deployment

Repora uses synchronous request handling without a background worker queue. For hosted deployments:

1. Install production dependencies inside `repora-backend/`:
   ```bash
   pip install -r requirements/production.txt
   ```
   This adds `gunicorn` and `psycopg2-binary`.
2. Provision PostgreSQL and set `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, and `POSTGRES_PORT`.
3. Set `DEBUG=False`, a strong `DJANGO_SECRET_KEY`, explicit `ALLOWED_HOSTS`, and explicit `CORS_ALLOWED_ORIGINS`.
4. Run migrations and collect static files:
   ```bash
   python manage.py migrate
   python manage.py collectstatic
   ```
5. Serve `config.wsgi:application` with Gunicorn behind an HTTPS reverse proxy (terminate TLS and enforce edge rate limiting, since Django's default throttle cache is process-local).
6. For a hosted Chrome extension build, update `host_permissions` in [repora-extension/manifest.json](repora-extension/manifest.json), configure the backend base URL (`DEFAULT_BACKEND_URL` in `repora-extension/src/api/backend-api.js`), and implement DRF token authentication (`Authorization: Token <key>`).

---

## Troubleshooting

- **"Cannot connect to Repora backend server"**: Verify `python manage.py runserver 127.0.0.1:8000` is running and `http://localhost:8000/api/health/` returns `"status": "healthy"`.
- **GitHub rate limit exceeded (`429`)**: Unauthenticated GitHub API requests are limited to `60/hour`. Set `GITHUB_TOKEN` in `repora-backend/.env` and restart the server.
- **Repository or PR returns `404` / unavailable**: Repora intentionally rejects private and internal repositories; only public GitHub repositories are supported.
- **Snapshot / PR conflict (`409`)**: Either the PR's base/head commits changed during collection or your Issue/PR investigation refers to an older repository snapshot. Re-run analysis or click the header refresh button.
- **Partial coverage notices**: Expected when a repository exceeds the `40`-file parse budget, files exceed `250,000` bytes, GitHub truncates the tree, or a PR modifies non-Python files or more than `20` Python files.
- **`ImproperlyConfigured: DJANGO_SECRET_KEY is required outside development`**: Set `DJANGO_SECRET_KEY` in your environment whenever `DEBUG=False`.

---

## Documentation

- **Overview & Audit**: [Feature Guide](docs/FEATURES.md) · [Product Audit](PRODUCT_AUDIT.md) · [Changelog](docs/CHANGELOG.md)
- **System & API**: [Architecture](docs/ARCHITECTURE.md) · [API Reference](docs/API.md) · [Analysis Engine](docs/ANALYSIS_ENGINE.md)
- **Change Intelligence**: [Issue Intelligence](docs/ISSUE_INTELLIGENCE.md) · [PR Intelligence](docs/PR_INTELLIGENCE.md) · [Impact Analysis](docs/IMPACT_ANALYSIS.md) · [Risk Scoring](docs/RISK_SCORING.md)
- **AI, Security & Operations**: [AI System](docs/AI_SYSTEM.md) · [Security & Privacy](docs/SECURITY.md) · [Performance](docs/PERFORMANCE.md) · [Testing](docs/TESTING.md)
- **Component Guides & Contributing**: [Backend README](repora-backend/README.md) · [Extension README](repora-extension/README.md) · [Contributing Guide](docs/CONTRIBUTING.md)

---

## License

Repora is released under the [MIT License](LICENSE).
