# Repora product audit

Baseline checked against the Django routes, models, migrations, services, provider adapters, manifest, browser scripts, and side-panel views. The full Django test label ran 24 tests. The standalone runner ran only 13. The Node suite passed 40 URL, validator, and formatter assertions. Browser and provider workflows require separate verification.

| Capability | Baseline classification | Evidence and gaps |
| --- | --- | --- |
| MV3 repository, issue and PR detection | Working but incomplete | URL tests cover ordinary GitHub URLs. Branch cache is keyed only by repository, navigation responses can arrive out of order, and ref names containing slashes are ambiguous. |
| Repository fetch, overview and tree | Implemented but unreliable | The extension defaults all repositories to main. Branch reads can cross commits, refresh does not bypass cache, rebuilds overwrite earlier rows, and the 40-file parse budget and truncated trees are unreported. |
| Language, framework and entry points | Working but incomplete | Extension and import hints work on sampled files. Manifest dependencies are mostly unused and filename candidates are presented as confirmed startup files. |
| Symbol indexing | Working but incomplete | Python AST and JS/TS and other language heuristics have fixture coverage. Unsupported syntax, sampled files and parser provenance are unclear. |
| Find Code and file inspection | Working but incomplete | Deterministic searches are connected. File matches estimate line numbers from file size, filter coverage is limited and file details are disconnected from several views. |
| Architecture and Start Here | Working but incomplete | File graph and recommendations are rendered. Graph resolution guesses by suffix and disagrees with the dependency and impact endpoints. |
| Dependency Explorer | Implemented but unreliable | Counts and cycle fixtures pass. Suffix matches can resolve to the wrong module and recursive DFS can exceed Python's stack limit. |
| Issue to Code and tests | Working but incomplete | The API ranks indexed files and finds candidate tests. Comments are fetched from the first page with failures swallowed. Related resources are always empty. Follow-up endpoints assume a single completed analysis. |
| PR collection and analysis | Implemented but unreliable | Unified diff drives file collection. Patches and output can be incomplete. Symbol ranges use the current default branch and drop deleted lines. Replacement writes are not atomic. |
| Impact and test recommendations | Implemented but unreliable | Heuristics and graph UI are connected. The graph links every changed file to each selected impact item. Test paths are frequently inferred from substrings and imports are inconsistently resolved. |
| Explainable risk | Working but incomplete | Deterministic signals work on fixtures. Missing diff evidence does not reduce confidence. PR summary reads signals as if they contained the risk level. |
| Ask Repora and provider fallback | Implemented but unreliable | Provider adapters and a deterministic fallback exist. Conversation is ignored, generic symbols are included, file-only validation accepts fabricated lines, and zero citations can appear verified. |
| Issue planner and PR summary | Broken through the panel | The panel sends database IDs under keys the API does not consume. |
| Refresh, cache and snapshot lifecycle | Partially implemented | Local IDs and tree SHA caching exist. There is no immutable commit snapshot, job queue, incremental parser reuse, or explicit partial coverage. |
| Investigation workspace and export | Missing | No context-bound evidence collection or report export. |
| Security and privacy | Implemented but unreliable | AI text redaction exists, yet repository ingestion can fetch secret files, token-authorized private repository metadata can enter public storage, and permissive CORS and unvalidated analysis coordinates widen access. |
| Data management and deployment | Working but incomplete | Local migrations and SQLite checks pass. PostgreSQL is listed as a production dependency but settings only configure SQLite. No durable worker is configured. |
| Frontend and integration coverage | Partially implemented | Main screens are wired but Node tests cover utilities only. Django service tests do not cover the extension/API contract, failure paths, or narrow Chrome rendering. |

Prioritize public-scope enforcement, input and evidence validation, snapshot integrity, route contracts, and accurate PR/impact output. Then improve manifest and symbol evidence, issue and test discovery, cache and rendering behavior, and investigation workflows. Keep asynchronous workers, full graph semantics, and comprehensive multi-language analysis separate from the existing synchronous deployment unless the data warrants the infrastructure.

## Upgrade outcome

The repository, issue, PR, impact, search, and AI paths now share explicit snapshot identifiers. The upgrade adds commit and coverage metadata, paginated change collection, Python two-revision symbol comparison, exact text and route search, direct and indirect import traces, test evidence, and a local investigation workspace with Markdown export. See the [feature guide](docs/FEATURES.md) for current behavior.

The Django integration suite exercises mocked upstream GitHub and provider responses. The browser smoke test runs the unpacked extension with a temporary Chrome profile and fixture responses. Live provider behavior and a hosted PostgreSQL deployment need separate verification.

Remaining work includes durable job processing, long-term snapshot retention, structured parsing for more languages, symbol-level call resolution, and broader framework-specific route and model wiring. Indexing and PR symbol comparison are intentionally bounded, and deployment-scale concurrency has not been benchmarked.

Validation also used the public octocat/Hello-World repository with unauthenticated GitHub requests and an in-memory database. The default branch resolved to master, search found README, issue 11707 returned complete coverage, and PR 11703 returned one changed file with partial coverage.
