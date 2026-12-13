# API

Use application/json for request and response bodies. Analysis IDs identify a snapshot. Repository IDs identify a GitHub repository across snapshots.

| Method and route | Contract |
| --- | --- |
| POST /api/repositories/resolve/ | Resolve a public GitHub URL and return repository metadata. |
| POST /api/repositories/analyze/ | Send owner, repository, optional branch, optional ref_candidates, and optional force. Returns repository_id, analysis_id, and summary. The default branch is resolved when branch is omitted. |
| GET /api/repositories/{analysis_id}/status/ | Compare the analyzed commit with the current ref. State is ready, partial, or stale. |
| GET /api/repositories/{analysis_id}/overview/ | Repository and technical summary, commit, branch and quality. |
| GET /api/repositories/{analysis_id}/tree/ | Hierarchical indexed file paths with symbol counts. |
| GET /api/repositories/{analysis_id}/architecture/ | Graph nodes and indexed relationships with evidence. |
| GET /api/repositories/{analysis_id}/start-here/ | Reading recommendations and evidence. |
| GET /api/repositories/{analysis_id}/files/{file_path}/ | File metadata, symbols, relationships and suggested tests. |
| GET /api/repositories/{analysis_id}/dependencies/ | Indexed imports, representative cycles and fan-in/fan-out. |
| GET /api/repositories/{analysis_id}/impact/?file={path}&depth=2 | Bounded impact categories, import trace and graph. Depth ranges from 1 to 4. |
| POST /api/repositories/{analysis_id}/search/ | Send query and optional filters. Supports language, directory, extension, type, is_test_file and is_config_file. Returns up to 25 results. |
| POST /api/repositories/{analysis_id}/ask/ | Send question, optional conversation turns with role and content, and optional issue_number or pr_number. Returns answer, evidence, provider and limitations. |
| POST /api/repositories/{repository_id}/issues/{number}/analyze/ | Issue context, snapshot, candidate files, tests, explicit links, and coverage. |
| POST /api/repositories/{repository_id}/pull-requests/{number}/analyze/ | PR metadata, changed files and symbols, coverage, impact, tests and risk. |
| POST /api/ai/issue-plan/ | Send analysis_id and issue_id or issue_number. |
| POST /api/ai/pr-impact-summary/ | Send analysis_id and pr_id or pr_number. |

A redacted PR patch preview is available from GET /api/repositories/{repository_id}/pull-requests/{number}/changed-files/{file_id}/patch/ when the file reports has_patch. The panel fetches it on demand.

Issue detail, related-files, and related-tests routes use GET. PR detail, changed-files, changed-symbols, impact, risk, and tests routes also use GET. Pull request detail can flag the stored revision as stale. Most data endpoints refer to the last successful persisted analysis.

Coverage is reported independently of operation status. GitHub and domain errors include an error message and HTTP status. Invalid inputs use DRF validation responses. A moving PR revision or mismatched AI investigation snapshot returns HTTP 409. GitHub throttling returns HTTP 429. Hosted API clients use the Authorization header with a DRF token.
