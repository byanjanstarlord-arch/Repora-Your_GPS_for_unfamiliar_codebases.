# Analysis engine

The repository index resolves the requested ref to a commit, reads its tree, then fetches source by that commit. GitHub links for new snapshots use the same commit. Repository root, issue, and PR URLs use the repository's default branch for the overview. Tree and file URLs can supply a bounded set of ref candidates for branch names containing slashes.

The tree excludes credential paths, symlinks, submodules, common vendor and build directories, and irrelevant binary assets. Generated artifacts such as lockfiles can appear in the tree without consuming the source parse budget. The index samples up to 40 prioritized files and reads at most 250,000 UTF-8 bytes per file. Exact text search uses at most 64,000 redacted characters per sampled file.

Python ASTs extract classes, methods, functions, selected model and route conventions, including literal Django urlpatterns with handler expressions, import statements, and literal dynamic imports. Unresolved dynamic targets can appear as file evidence. JavaScript and TypeScript use pattern extraction, including literal dynamic import candidates. Java, Go, C/C++, and Rust receive limited heuristic extraction. The project layer combines detected imports and manifest declarations from supported dependency and build files. Filename-based entry points remain suggestions. A Python main guard supplies concrete startup evidence.

Canonical file imports are resolved against the snapshot. Python relative imports and conventional project roots are supported, as are explicit JS and TS relative imports. Ambiguous matches are left unresolved. Runtime calls, custom module loaders, alias mappings, and complete framework wiring need additional analysis.

The API records counts for indexed and unindexed files, exclusions, parser methods, unresolved imports, truncated trees, and the commit SHA. The panel uses these fields to distinguish coverage from operation completion.
