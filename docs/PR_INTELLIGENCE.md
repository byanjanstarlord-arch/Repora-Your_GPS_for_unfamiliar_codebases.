# Pull request intelligence

Repora collects PR metadata and paginates changed files using GitHub's REST endpoint. It compares the collected count with GitHub's reported count, which matters because GitHub caps the changed-file endpoint at 3,000 files. It also collects bounded commit and review metadata and extracts explicit related references. [GitHub pull request endpoints](https://docs.github.com/en/rest/pulls/pulls#list-pull-requests-files)

The PR engine verifies the base and head revisions after collecting mutable PR data. It resolves the merge base and uses that repository snapshot for downstream impact. Changed-file metadata preserves added, modified, deleted and renamed states, plus the previous path where provided. PR impact follows the old path for renames and can include changed paths outside the indexed graph as change targets.

Python comparison maps added and removed patch lines to declarations from the merge base and head. Results contain the declaration, change type, previous and current signatures, and the revision for the reported lines. Repora skips ambiguous duplicate declarations. A budget of 20 Python files and a wall-clock source budget bound additional content reads. Missing or incomplete patches, excluded sensitive paths, unavailable source, and unsupported languages appear in coverage limits. Stored patch previews are redacted and capped at 5,000 characters.

The risk view reports a level, confidence, heuristic signals, and caveats. PR Markdown reports include changed files, indexed symbols, downstream paths, test suggestions, risk, and limitations. Review state and reported test relationships remain evidence for a human investigation.
