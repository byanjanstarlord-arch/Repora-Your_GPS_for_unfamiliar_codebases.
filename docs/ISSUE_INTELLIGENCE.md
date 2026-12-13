# Issue intelligence

Opening an issue runs deterministic matching against the repository's current default-branch snapshot. Repora reads issue metadata and up to 250 comments, using the issue's reported count to flag incomplete collection. Recognized Markdown headings produce optional fields such as reproduction steps, actual and expected behavior, environment, or error.

Candidate files are ranked using explicit paths, indexed identifiers and routes, error names, and path keywords. Every result supplies matching reasons and available symbols. Tests are suggested from indexed imports, import chains, and naming conventions. Issue and PR links are extracted from explicit GitHub URLs or issue-style shorthand. A shorthand reference may point to either an issue or a PR.

File inspection connects a candidate to its indexed symbols, imports, tests, and Ask Repora. Change plans and issue questions use the saved analysis identifier. If the analysis is stale relative to a requested investigation snapshot, the API returns a conflict. Related-file and test endpoints return the snapshot associated with the issue when present.
