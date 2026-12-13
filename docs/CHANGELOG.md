# Repora Changelog

## 0.3.0

- Added commit-pinned repository snapshots, analysis coverage, blob-level parser reuse, and stale revision checks.
- Added manifest evidence, exact text and route search, file inspection, and bounded impact traces.
- Reworked PR collection around paginated file metadata, real patch lines, and Python comparison at the merge base and head.
- Added structured issue context, linked references, local investigation notes and pins, and Markdown exports.
- Fixed the issue and PR planning contracts and changed AI citation validation to require retrieved paths and ranges.
- Restricted repository ingestion to public sources, added token authentication in production, and configured PostgreSQL support.
- Added REST integration coverage and an unpacked Chrome smoke test.

## [0.2.0] - 2026-09-13 (Repora v0.2 — Change Intelligence)

### Added
- **Dynamic Page-Type Intelligence:**
  - Automatic URL context switching for repository root, issues (`/issues/{id}`), and pull requests (`/pull/{id}`).
  - Dynamic navigation tabs in Chrome Side Panel displaying contextual analysis tools.

- **Issue to Code Analysis (`apps/analysis/issue_engine.py`):**
  - Multi-signal entity extraction parsing stack traces, backticked code identifiers, and file paths from issue bodies and comments.
  - Multi-signal file relevance ranking with explainable confidence tiers (`High`, `Medium`, `Low`, `Insufficient evidence`).
  - Candidate test discovery matching issue symbols.

- **Pull Request Impact Engine (`apps/analysis/diff_parser.py` & `impact_engine.py`):**
  - Git unified diff parsing with chunk line range extraction.
  - AST symbol intersection detecting changed classes, functions, and methods.
  - 6-Tier Blast Radius calculation:
    - Direct Changes
    - Dependencies (Forward Imports)
    - Reverse Dependencies (Downstream Dependents — What May Break)
    - Runtime Entry Points
    - Associated Tests
    - Deployment & Configuration Files.

- **Change Impact Explorer View (`src/sidepanel/views/impact-view.js`):**
  - Interactive pure SVG blast radius graph with color-coded tiered nodes.
  - Interactive node click inspector flyout with direct actions ("Set as Target", "Ask AI").
  - Target file focus selector.

- **Dependency & Cycle Explorer (`apps/analysis/dependency_engine.py` & `dependency-view.js`):**
  - Tarjan / DFS cycle detection flagging circular dependency loops (`A -> B -> C -> A`).
  - High Fan-In (architectural cores / highest blast radius) and High Fan-Out (high coupling) metrics.

- **Explainable Change Risk Engine (`apps/analysis/risk_engine.py` & `pr-view.js`):**
  - Heuristic risk levels (`Low`, `Medium`, `High`, `Critical`) with explicit verifiable reasons.
  - Rejecting pseudo-scientific percentage scores.
  - Mandatory limitations disclaimer.

- **Test Intelligence & Gap Discovery (`apps/analysis/test_engine.py` & `test-view.js`):**
  - Automated mapping from modified source files to candidate test suites.
  - Detection of test gaps on modified architectural core files.

- **AI Change Planner & Prompt Injection Safeguards (`apps/ai/`):**
  - Structured step-by-step change planning.
  - `wrap_untrusted_content` prompt injection protection enclosing untrusted issue/PR content in strict XML isolation tags.

- **Data Models Migration (`0002_issue_pullrequest_...`):**
  - Models: `Issue`, `PullRequest`, `ChangedFile`, `ChangedSymbol`, `ImpactResult`, `SuggestedTest`, `RiskAssessment`.
  - Added `is_inferred` flag to `Relationship`.

### Changed
- `manifest.json`: Upgraded version to `0.2.0` with updated Change Intelligence description.
- `README.md`: Upgraded overview and tech stack to reflect Repora v0.2.
- `docs/api.md`: Added all v0.2 endpoints.

---

## [0.1.0] - 2026-09-12 (Repora v0.1 — Initial Release)
- Initial release of Repora Codebase GPS.
- Chrome Side Panel API integration.
- Public GitHub repository resolution and tree analysis.
- AST symbol extraction and architecture layer detection.
- Interactive file tree and pure SVG architecture graph.
- "Start Here" reading guide for unfamiliar repositories.
- Code search and evidence-grounded AI Q&A.
