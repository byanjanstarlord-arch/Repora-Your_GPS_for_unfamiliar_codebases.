"""
Repora Analysis Pipeline Service
Coordinates GitHub tree fetching, file filtering, AST code parsing, framework detection, and Start Here generation.
"""
import fnmatch
import hashlib
from time import monotonic
from urllib.parse import quote
from django.db import transaction
from django.core.cache import cache
from core.security import is_secret_file, redact_secrets
from core.exceptions import GitHubApiException, RepositoryNotFoundException, ReporaException
from typing import Dict, Any, List, Optional
from django.utils import timezone
from core.github_client import GitHubClient
from core.caching import is_analysis_fresh, CURRENT_ANALYSIS_VERSION
from apps.repositories.models import Repository
from .models import RepositoryAnalysis, RepositoryFile, Symbol, Relationship
from .analyzers.python_analyzer import PythonAnalyzer
from .analyzers.javascript_analyzer import JavaScriptAnalyzer
from .analyzers.typescript_analyzer import TypeScriptAnalyzer
from .analyzers.generic_analyzer import GenericAnalyzer
from .diff_parser import GENERATED_FILE_PATTERNS, TEST_FILE_PATTERNS, is_pattern_match
from .repository_insights import manifest_frameworks
from .imports import resolve_import

IGNORED_DIRECTORIES = {
    '.git', 'node_modules', 'venv', '.venv', 'env', '__pycache__',
    'dist', 'build', 'coverage', '.cache', '.next', 'target', 'vendor',
    '.idea', '.vscode', '.gradle', 'bin', 'obj'
}

IGNORED_PATTERNS = [
    '*.lock', '*.min.js', '*.min.css', '*.map', '*.png', '*.jpg',
    '*.jpeg', '*.gif', '*.svg', '*.ico', '*.webp', '*.mp4', '*.mp3',
    '*.zip', '*.tar', '*.gz', '*.rar', '*.7z', '*.pdf', '*.exe',
    '*.dll', '*.so', '*.dylib', '*.class', '*.pyc', '*.woff', '*.woff2'
]

ENTRY_POINT_FILENAMES = {
    'main.py', 'app.py', 'server.py', 'manage.py', 'wsgi.py', 'asgi.py',
    'index.js', 'main.js', 'app.js', 'server.js',
    'index.ts', 'main.ts', 'app.ts', 'server.ts',
    'index.tsx', 'main.tsx', 'App.tsx',
    'main.go', 'main.rs', 'Application.java'
}

CONFIG_FILENAMES = {
    'package.json', 'requirements.txt', 'pyproject.toml', 'Pipfile',
    'Dockerfile', 'docker-compose.yml', 'docker-compose.yaml',
    'Makefile', 'pom.xml', 'build.gradle', 'go.mod', 'Cargo.toml',
    'tsconfig.json', 'vite.config.js', 'vite.config.ts', 'next.config.js',
    'composer.json', 'Gemfile', 'build.gradle.kts', 'manifest.json'
}


class RepositoryAnalysisService:
    def __init__(self, client: Optional[GitHubClient] = None):
        self.client = client or GitHubClient()
        self.python_analyzer = PythonAnalyzer()
        self.js_analyzer = JavaScriptAnalyzer()
        self.ts_analyzer = TypeScriptAnalyzer()
        self.generic_analyzer = GenericAnalyzer()

    def get_or_run_analysis(self, repository: Repository, branch: str = None, *,
                            force: bool = False, commit_sha: str = None, ref_candidates=None) -> RepositoryAnalysis:
        if repository.is_private:
            raise RepositoryNotFoundException()
        branch = branch or repository.default_branch or 'main'
        if ref_candidates:
            branch, commit = self.client.resolve_ref(repository.owner, repository.name, ref_candidates)
        else:
            commit = self.client.get_commit(repository.owner, repository.name, commit_sha or branch)
        commit_sha = commit.get('sha')
        tree_sha = commit.get('commit', {}).get('tree', {}).get('sha')
        if not commit_sha or not tree_sha:
            raise ReporaException("GitHub did not return a commit and tree for this ref.", status_code=502)

        snapshot = dict(repository=repository, branch=branch, commit_sha=commit_sha,
                        analysis_version=CURRENT_ANALYSIS_VERSION)
        existing = RepositoryAnalysis.objects.filter(**snapshot).first()
        if not force and existing and is_analysis_fresh(existing, tree_sha):
            return existing

        tree = self.client.get_tree(repository.owner, repository.name, tree_sha)
        if tree.get('sha') != tree_sha or not isinstance(tree.get('tree'), list):
            raise ReporaException("GitHub did not return the requested tree.", status_code=502)

        analysis = RepositoryAnalysis(**snapshot, tree_sha=tree_sha)
        file_rows, symbols, relationships = self._prepare_snapshot(analysis, tree, force=force)

        # Network and parsing finish before replacing persisted results.
        with transaction.atomic():
            stored, created = RepositoryAnalysis.objects.select_for_update().get_or_create(
                **snapshot, defaults={'tree_sha': tree_sha}
            )
            if not created and not force and is_analysis_fresh(stored, tree_sha):
                return stored
            stored.files.all().delete()
            stored.relationships.all().delete()
            for file in file_rows:
                file.analysis = stored
            RepositoryFile.objects.bulk_create(file_rows)
            Symbol.objects.bulk_create(symbols)
            for relationship in relationships:
                relationship.analysis = stored
            Relationship.objects.bulk_create(relationships)
            for field in ('file_count', 'folder_count', 'symbol_count', 'relationship_count',
                          'detected_frameworks', 'detected_project_type', 'package_manager',
                          'entry_points', 'language_distribution', 'start_here', 'quality'):
                setattr(stored, field, getattr(analysis, field))
            stored.status = 'completed'
            stored.completed_at = timezone.now()
            stored.error_message = None
            stored.save()
        return stored

    def _prepare_snapshot(self, analysis: RepositoryAnalysis, tree: dict, *, force=False):
        tree_items = tree['tree']
        commit = analysis.commit_sha
        # 1. Filter files
        filtered_files = []
        folder_paths = set()
        language_counts = {}
        excluded_count = 0
        entry_point_findings = []
        framework_evidence = {}
        parsers = {}
        unavailable_files = 0
        unresolved_relationships = 0

        for item in tree_items:
            path = item.get('path', '')
            item_type = item.get('type')  # 'blob' or 'tree'

            if item_type == 'tree':
                folder_paths.add(path)
                continue

            if item_type != 'blob' or item.get('mode') == '120000' or not path or is_secret_file(path):
                excluded_count += 1
                continue

            # Check if inside ignored directories
            parts = path.split('/')
            if any(part in IGNORED_DIRECTORIES for part in parts[:-1]):
                excluded_count += 1
                continue

            # Check ignored file patterns
            filename = parts[-1]
            if any(fnmatch.fnmatch(filename.lower(), pat.lower()) for pat in IGNORED_PATTERNS) and not is_pattern_match(path, GENERATED_FILE_PATTERNS):
                excluded_count += 1
                continue

            ext = filename.split('.')[-1].lower() if '.' in filename else ''
            lang = self._detect_language(filename, ext)
            if lang:
                language_counts[lang] = language_counts.get(lang, 0) + 1

            filtered_files.append({
                "path": path,
                "name": filename,
                "extension": ext,
                "language": lang,
                "size": item.get('size', 0),
                "is_entry_point": filename in ENTRY_POINT_FILENAMES,
                "is_test_file": is_pattern_match(path, TEST_FILE_PATTERNS),
                "is_generated": is_pattern_match(path, GENERATED_FILE_PATTERNS),
                "blob_sha": item.get("sha", ""),
                "is_config_file": filename in CONFIG_FILENAMES or path.startswith(".github/workflows/"),
                "github_url": f"{analysis.repository.github_url}/blob/{commit}/{quote(path)}"
            })

        # Calculate language distribution percentages
        total_lang_files = sum(language_counts.values()) or 1
        lang_distribution = {
            lang: round((count / total_lang_files) * 100, 1)
            for lang, count in sorted(language_counts.items(), key=lambda x: x[1], reverse=True)
        }

        # 2. Select priority files to fetch content and parse deeply
        priority_files = self._select_priority_files(filtered_files)

        all_symbols = []
        all_relationships = []
        framework_hints = set()
        package_manager = None

        # Persist File records and parse contents
        file_models_to_create = []

        for f_data in filtered_files:
            file_obj = RepositoryFile(
                analysis=analysis,
                path=f_data['path'],
                name=f_data['name'],
                extension=f_data['extension'],
                language=f_data['language'],
                size=f_data['size'],
                is_directory=False,
                is_entry_point=f_data['is_entry_point'],
                is_test_file=f_data['is_test_file'],
                is_config_file=f_data['is_config_file'],
                metadata={'generated': f_data['is_generated'], 'parser': 'not_indexed'},
                content_hash=f_data['blob_sha'],
                github_url=f_data['github_url']
            )
            file_models_to_create.append(file_obj)

        file_by_path = {f.path: f for f in file_models_to_create}

        # Bound source work so large repositories still return a usable file index.
        deadline = monotonic() + 70
        source_interrupted = False
        for f_data in priority_files:
            if monotonic() >= deadline:
                source_interrupted = True
                break
            path = f_data['path']
            # Limit individual file size to 250KB for parsing
            if f_data['size'] > 250000:
                continue

            try:
                indexed = self._index_source(analysis, f_data, force)
            except GitHubApiException as exc:
                if exc.status_code == 401:
                    raise
                source_interrupted = True
                break
            if indexed is None:
                unavailable_files += 1
                continue

            parsed_res, frameworks, redacted_source, line_count, text_limited = indexed
            file_model = file_by_path[path]
            # Detect package managers from configs
            if f_data['name'] == 'package.json':
                package_manager = 'npm/yarn/pnpm'
            elif f_data['name'] in ('requirements.txt', 'pyproject.toml', 'Pipfile'):
                package_manager = 'pip/poetry'
            elif f_data['name'] == 'Cargo.toml':
                package_manager = 'cargo'
            elif f_data['name'] == 'go.mod':
                package_manager = 'go modules'
            elif f_data['name'] == 'pom.xml':
                package_manager = 'maven'

            metadata = parsed_res.get('metadata', {})
            parser = metadata.get('parser', 'metadata_only' if f_data['is_config_file'] or not f_data['language'] else 'heuristic')
            parsers[parser] = parsers.get(parser, 0) + 1
            file_model.metadata.update(parser=parser, line_count=line_count, text_index_limited=text_limited)
            file_model.indexed_text = redacted_source
            for hint, evidence in frameworks.items():
                framework_evidence.setdefault(hint, []).append({"file": path, "evidence": evidence, "method": "manifest"})
            for hint in sorted(metadata.get('framework_hints', [])):
                framework_evidence.setdefault(hint, []).append({"file": path, "evidence": "Parser detected a framework import or construct.", "method": parser})
            framework_hints.update(framework_evidence)

            if metadata.get('has_main') and parser == 'python_ast':
                file_model.is_entry_point = True
                f_data['is_entry_point'] = True
                f_data['entry_evidence'] = metadata.get('main_evidence', "Parser detected a startup construct.")

            # Collect symbols
            for sym in parsed_res.get('symbols', []):
                all_symbols.append(Symbol(
                    file=file_model,
                    name=sym['name'],
                    symbol_type=sym['symbol_type'],
                    line_start=sym['line_start'],
                    line_end=sym['line_end'],
                    signature=redact_secrets(sym.get('signature') or ''),
                    metadata=sym.get('metadata', {})
                ))

            # Collect relationships
            for rel in parsed_res.get('relationships', []):
                target = rel.get('target_module') or rel.get('target_file', '')
                resolved = None
                if rel['relationship_type'] in ('imports', 'dynamic_imports'):
                    resolved = resolve_import(path, target, file_by_path, module=target,
                                              imported_names=rel.get('imported_names', []))
                if resolved:
                    all_relationships.append(Relationship(
                        analysis=analysis,
                        source_file=path,
                        target_file=resolved,
                        relationship_type=rel['relationship_type'],
                        confidence=rel.get('confidence', 0.9),
                        is_inferred=rel.get('is_inferred', parser != 'python_ast'),
                        evidence=redact_secrets(rel.get('evidence', '')),
                    ))
                elif rel['relationship_type'] in ('imports', 'dynamic_imports'):
                    unresolved_relationships += 1
                    if rel['relationship_type'] == 'dynamic_imports':
                        file_model.metadata.setdefault('unresolved_dynamic_imports', []).append(
                            redact_secrets(rel.get('evidence', 'Dynamic import target is unknown.'))
                        )

        # Detect high-level project type
        detected_project_type = self._classify_project_type(
            analysis.repository.primary_language,
            list(framework_hints),
            [f['name'] for f in filtered_files]
        )

        # Collect entry points
        for f in filtered_files:
            if f['is_entry_point']:
                entry_point_findings.append({
                    "file": f['path'], "github_url": f['github_url'],
                    "confidence": "Detected" if f.get("entry_evidence") else "Suggested",
                    "evidence": f.get("entry_evidence", "Filename matches a common startup convention."),
                })
        entry_points_list = [item['file'] for item in entry_point_findings]

        # 3. Generate Start Here recommendations
        start_here = self._generate_start_here(filtered_files)

        # Update analysis summary
        analysis.file_count = len(filtered_files)
        analysis.folder_count = len(folder_paths)
        analysis.symbol_count = len(all_symbols)
        analysis.relationship_count = len(all_relationships)
        analysis.detected_frameworks = sorted(list(framework_hints))
        analysis.detected_project_type = detected_project_type
        analysis.package_manager = package_manager
        analysis.entry_points = entry_points_list
        analysis.language_distribution = lang_distribution
        analysis.start_here = start_here
        limitations = []
        if tree.get('truncated'):
            limitations.append("GitHub returned a truncated repository tree.")
        indexed = sum(parsers.values())
        if indexed < len(filtered_files):
            limitations.append("Source indexing is sampled. Files outside the parse budget can appear in path search only.")
        if unavailable_files:
            limitations.append(f"GitHub did not return supported text for {unavailable_files} selected files.")
        if source_interrupted:
            limitations.append("Source indexing stopped at the time budget or a GitHub request failure. Refresh to retry.")
        if any(file.metadata.get("text_index_limited") for file in file_models_to_create):
            limitations.append("Exact text search indexes only the first 64,000 characters of large sampled files.")
        if parsers.get('heuristic'):
            limitations.append("Heuristic parsers have limited syntax and relationship coverage.")
        analysis.quality = {
            "completeness": "partial" if limitations else "complete",
            "limitations": limitations,
            "tree_truncated": bool(tree.get("truncated")),
            "source_interrupted": source_interrupted,
            "indexed_files": indexed,
            "unindexed_files": len(filtered_files) - indexed,
            "excluded_entries": excluded_count,
            "parsers": parsers,
            "unresolved_imports": unresolved_relationships,
            "framework_evidence": framework_evidence,
            "entry_points": entry_point_findings,
        }
        return file_models_to_create, all_symbols, all_relationships

    def _index_source(self, analysis, file, force):
        path = file["path"]
        blob = file["blob_sha"]
        digest = hashlib.sha256(f"{analysis.repository_id}:{path}:{blob}".encode()).hexdigest()
        key = f"repora:index:{CURRENT_ANALYSIS_VERSION}:{digest}"
        if blob and not force:
            indexed = cache.get(key)
            if indexed is not None:
                return indexed

        content = self.client.get_file_content(
            analysis.repository.owner, analysis.repository.name, path, ref=analysis.commit_sha
        )
        if content is None:
            return None
        parsed = self._run_analyzer(content, path)
        for symbol in parsed.get("symbols", []):
            for field, value in symbol.get("metadata", {}).items():
                if isinstance(value, str):
                    symbol["metadata"][field] = redact_secrets(value)[:4000]
                elif isinstance(value, list):
                    symbol["metadata"][field] = [redact_secrets(item) if isinstance(item, str) else item
                                                   for item in value[:50]]
        redacted = redact_secrets(content, preserve_lines=True).replace("\x00", "")
        text_limited = len(redacted) > 64000
        if text_limited:
            redacted = redacted[:64000].rpartition("\n")[0]
        indexed = (parsed, manifest_frameworks(path, content), redacted, len(content.splitlines()), text_limited)
        if blob:
            cache.set(key, indexed, timeout=3600)
        return indexed

    def _select_priority_files(self, files: List[Dict]) -> List[Dict]:
        """
        Prioritizes the most informative source files for deep parsing (README, configs, entrypoints, routers, services).
        """
        priorities = []
        others = []

        for f in files:
            if f['is_generated'] or f['size'] > 250000:
                continue
            name = f['name'].lower()
            path = f['path'].lower()

            if name.startswith('readme') or f['is_config_file'] or f['is_entry_point']:
                priorities.append(f)
            elif any(k in path for k in ['src/', 'app/', 'server/', 'backend/', 'api/', 'routes/', 'controllers/', 'models/', 'views/']):
                priorities.append(f)
            else:
                others.append(f)

        # Cap total parsed files per analysis at 40 files in v0.1 to stay fast and responsive
        return (priorities + others)[:40]

    def _run_analyzer(self, content: str, file_path: str) -> Dict[str, Any]:
        if self.python_analyzer.can_handle(file_path):
            return self.python_analyzer.analyze(content, file_path)
        elif self.ts_analyzer.can_handle(file_path):
            return self.ts_analyzer.analyze(content, file_path)
        elif self.js_analyzer.can_handle(file_path):
            return self.js_analyzer.analyze(content, file_path)
        else:
            return self.generic_analyzer.analyze(content, file_path)

    def _detect_language(self, filename: str, ext: str) -> str:
        ext_map = {
            'py': 'Python',
            'js': 'JavaScript',
            'jsx': 'JavaScript',
            'mjs': 'JavaScript',
            'ts': 'TypeScript',
            'tsx': 'TypeScript',
            'java': 'Java',
            'go': 'Go',
            'rs': 'Rust',
            'c': 'C',
            'cpp': 'C++',
            'cc': 'C++',
            'h': 'C/C++',
            'hpp': 'C++',
            'html': 'HTML',
            'css': 'CSS',
            'scss': 'SCSS',
            'json': 'JSON',
            'md': 'Markdown',
            'sh': 'Shell',
            'sql': 'SQL'
        }
        return ext_map.get(ext, '')

    def _classify_project_type(self, primary_lang: str, frameworks: List[str], file_names: List[str]) -> str:
        fw_set = set(frameworks)
        if 'Django' in fw_set:
            return 'Python Django Application'
        if 'FastAPI' in fw_set:
            return 'Python FastAPI Application'
        if 'Flask' in fw_set:
            return 'Python Flask Application'
        if 'Next.js' in fw_set:
            return 'Next.js Application'
        if 'React' in fw_set and 'Express/Node' in fw_set:
            return 'Full-Stack React & Node.js Application'
        if 'React' in fw_set:
            return 'React Application'
        if 'Express/Node' in fw_set:
            return 'Node.js Backend Application'
        if 'Spring Boot' in fw_set:
            return 'Java Spring Boot Application'
        if 'Gin' in fw_set or 'Fiber' in fw_set or 'Echo' in fw_set:
            return 'Go Web Service'
        if 'manifest.json' in file_names:
            return 'Chrome Extension'

        if primary_lang == 'Python':
            return 'Python Application / Library'
        if primary_lang in ('JavaScript', 'TypeScript'):
            return 'JavaScript/TypeScript Project'
        if primary_lang == 'Go':
            return 'Go Service / CLI'
        if primary_lang == 'Rust':
            return 'Rust Application / Crate'
        if primary_lang in ('C', 'C++'):
            return 'C/C++ Project'
        return f"{primary_lang} Project" if primary_lang else "Multi-language Project"

    def _generate_start_here(self, files: List[Dict]) -> List[Dict[str, Any]]:
        """
        Dynamically computes a prioritized reading sequence based on actual files.
        """
        recommendations = []
        files_by_name = {f['name'].lower(): f for f in files}

        # 1. README
        readme_file = next((f for f in files if f['name'].lower().startswith('readme')), None)
        if readme_file:
            recommendations.append({
                "file": readme_file['path'],
                "importance": "high",
                "reason": "Start here to understand the repository's purpose, setup steps, and architecture overview.",
                "estimated_reading_time": "3 min",
                "related_files": [],
                "github_url": readme_file["github_url"]
            })

        # 2. Dependency / Package configuration
        dep_names = ['package.json', 'requirements.txt', 'pyproject.toml', 'cargo.toml', 'go.mod', 'pom.xml']
        for dname in dep_names:
            if dname in files_by_name:
                dep_f = files_by_name[dname]
                recommendations.append({
                    "file": dep_f['path'],
                    "importance": "high",
                    "reason": f"Inspect {dep_f['name']} to see external dependencies, available scripts, and runtime requirements.",
                    "estimated_reading_time": "2 min",
                    "related_files": [],
                    "github_url": dep_f["github_url"]
                })
                break

        # 3. Application Entry Points
        for f in files:
            if f['is_entry_point'] and len(recommendations) < 5:
                recommendations.append({
                    "file": f['path'],
                    "importance": "high",
                    "reason": f.get("entry_evidence", "Possible application entry point based on its filename."),
                    "estimated_reading_time": "4 min",
                    "related_files": [],
                    "github_url": f["github_url"]
                })

        # 4. Routing / API Layer
        for f in files:
            path_l = f['path'].lower()
            if any(k in path_l for k in ['urls.py', 'routes', 'router', 'api/', 'endpoints']) and len(recommendations) < 6:
                if not any(r['file'] == f['path'] for r in recommendations):
                    recommendations.append({
                        "file": f['path'],
                        "importance": "medium",
                        "reason": "Examine this file to understand the URL routing and API surface.",
                        "estimated_reading_time": "3 min",
                        "related_files": [],
                        "github_url": f["github_url"]
                    })

        # 5. Core Data Models / State
        for f in files:
            path_l = f['path'].lower()
            if any(k in path_l for k in ['models.py', 'schema', 'entity', 'state']) and len(recommendations) < 7:
                if not any(r['file'] == f['path'] for r in recommendations):
                    recommendations.append({
                        "file": f['path'],
                        "importance": "medium",
                        "reason": "Core data models that define how information is structured in this repository.",
                        "estimated_reading_time": "4 min",
                        "related_files": [],
                        "github_url": f["github_url"]
                    })

        # Assign ranks
        for idx, item in enumerate(recommendations, 1):
            item["rank"] = idx

        return recommendations
