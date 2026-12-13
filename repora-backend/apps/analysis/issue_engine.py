"""
Repora Issue-to-Code Analysis Engine (v0.2)
Extracts technical entities from issues and applies multi-signal ranking to locate candidate files.
"""
import re
from typing import Dict, Any, List
from apps.analysis.models import RepositoryAnalysis
from core.security import is_secret_file

# Common error/exception patterns
EXCEPTION_PATTERNS = [
    r'[A-Za-z0-9_]+Error',
    r'[A-Za-z0-9_]+Exception',
    r'[A-Za-z0-9_]+Warning',
    r'HTTP\s*(?:40[0-9]|50[0-9])',
    r'Status\s*(?:40[0-9]|50[0-9])',
    r'(?:NullPointer|TypeError|ValueError|KeyError|IndexError|AttributeError|OperationalError)'
]

class IssueAnalysisEngine:
    """
    Analyzes GitHub issues to pinpoint relevant codebase files and symbols.
    """

    @staticmethod
    def extract_technical_entities(text: str) -> Dict[str, List[str]]:
        """
        Parses text for file paths, symbols, routes, exceptions, and config keys.
        """
        if not text:
            return {"files": [], "symbols": [], "routes": [], "exceptions": [], "env_vars": []}

        # 1. File paths (e.g. src/auth/login.py, components/Button.tsx)
        file_matches = re.findall(r'\b[a-zA-Z0-9_\-\.\/]+\.[a-zA-Z0-9]{1,5}\b', text)
        files = [f for f in file_matches if '/' in f or any(f.endswith(ext) for ext in ['.py', '.js', '.ts', '.tsx', '.jsx', '.go', '.java', '.rs', '.json', '.yml', '.yaml'])]

        # 2. Function calls or symbols inside backticks or text (e.g. `login_user()`, `UserProfile`)
        code_snippets = re.findall(r'`([^`]+)`', text)
        symbols = []
        for s in code_snippets:
            clean = s.strip().rstrip('()')
            if re.match(r'^[a-zA-Z0-9_]+(?:\.[a-zA-Z0-9_]+)*$', clean) and not clean.startswith('http'):
                symbols.append(clean)

        # Also find CamelCase and snake_case candidates outside backticks
        snake_matches = re.findall(r'\b[a-z]+(?:_[a-z0-9]+)+\b', text)
        camel_matches = re.findall(r'\b[A-Z][a-zA-Z0-9]{2,}\b', text)
        symbols.extend(snake_matches[:10])
        symbols.extend(camel_matches[:10])

        # 3. Routes (e.g. /api/v1/auth, /login/callback)
        route_matches = re.findall(r'(?<![\w/])(?:/[A-Za-z0-9_-]+)+/?', text)

        # 4. Exceptions and Error terms
        exceptions = []
        for pat in EXCEPTION_PATTERNS:
            exceptions.extend(re.findall(pat, text))

        # 5. Environment variables (e.g. GOOGLE_CLIENT_ID, DATABASE_URL)
        env_vars = re.findall(r'\b[A-Z][A-Z0-9_]{3,}\b', text)
        # Filter out common SQL words or generic terms
        stop_words = {'SELECT', 'WHERE', 'INSERT', 'UPDATE', 'DELETE', 'FROM', 'TRUE', 'FALSE', 'NULL', 'HTTP', 'JSON', 'POST', 'GET'}
        env_vars = [v for v in env_vars if v not in stop_words and '_' in v]

        return {
            "files": list(dict.fromkeys(files))[:50],
            "symbols": list(dict.fromkeys(symbols))[:50],
            "routes": list(dict.fromkeys(route_matches))[:50],
            "exceptions": list(dict.fromkeys(exceptions))[:50],
            "env_vars": list(dict.fromkeys(env_vars))[:50]
        }

    @staticmethod
    def rank_related_files(analysis: RepositoryAnalysis, issue_title: str, issue_body: str, comments: List[str] = None) -> List[Dict[str, Any]]:
        """
        Ranks repository files against an issue using multi-signal scoring.
        """
        combined_text = (f"{issue_title}\n{issue_body or ''}\n" + "\n".join(comments or []))[:50000]
        entities = IssueAnalysisEngine.extract_technical_entities(combined_text)

        tokens = set(re.findall(r'\w+', combined_text.lower()))
        # Filter stop words
        common_stops = {'the', 'a', 'an', 'and', 'or', 'in', 'on', 'at', 'to', 'for', 'is', 'it', 'not', 'with', 'as', 'be', 'this', 'that', 'from', 'when', 'fails', 'error', 'bug', 'issue'}
        keywords = {t for t in tokens if len(t) > 2 and t not in common_stops}

        all_files = list(analysis.files.prefetch_related('symbols').all())
        file_scores = {}

        for file_obj in all_files:
            if is_secret_file(file_obj.path):
                continue
            score = 0.0
            reasons = []
            matched_symbols = []
            confidence_level = "Low"

            path_clean = file_obj.path.lower()
            name_clean = file_obj.name.lower()

            # Signal 1: Exact file path mentioned in issue
            for ef in entities["files"]:
                if ef.lower() == path_clean or ("/" not in ef and ef.lower() == name_clean):
                    score += 1.0
                    reasons.append(f"File path '{ef}' mentioned in issue text")
                    break

            # Signal 2: Exact symbol matches in this file
            file_symbols = file_obj.symbols.all()
            for sym in file_symbols:
                sym_name_clean = sym.name.lower()
                for es in entities["symbols"]:
                    if es.lower() in (sym_name_clean, sym_name_clean.rsplit('.', 1)[-1]):
                        score += 0.8
                        reasons.append(f"Defines symbol '{sym.name}' ({sym.symbol_type}) referenced in issue")
                        matched_symbols.append({"name": sym.name, "type": sym.symbol_type, "lines": f"{sym.line_start}-{sym.line_end}"})
                        break

            # Signal 3: Route matches
            for rt in entities["routes"]:
                for sym in file_symbols:
                    if any(rt.rstrip('/') == route.rstrip('/') for route in sym.metadata.get('routes', [])):
                        score += 0.85
                        reasons.append(f"Defines route matching '{rt}'")
                        break

            # Signal 4: Keyword frequency in file path / name
            for error in entities["exceptions"]:
                if re.search(r"(?<!\w)" + re.escape(error) + r"(?!\w)", file_obj.indexed_text):
                    score += 0.65
                    reasons.append(f"Indexed source contains the reported error identifier '{error}'.")
                    break

            path_tokens = set(re.findall(r"[a-z0-9]+", path_clean))
            matched_keywords = sorted(keywords & path_tokens)
            if matched_keywords:
                score += min(len(matched_keywords) * 0.15, 0.45)
                reasons.append(f"Path matches relevant issue terms: {', '.join(matched_keywords[:3])}")

            # Signal 5: Test file mapping
            if file_obj.is_test_file and any(r in path_clean for r in ['auth', 'user', 'login', 'test'] if r in keywords):
                score += 0.3
                reasons.append("Relevant test suite for issue area")

            if score > 0.35:
                # Assign explainable confidence
                if score >= 0.9:
                    confidence_level = "High"
                    confidence_reason = "Strong evidence from exact file path or verified symbol match."
                elif score >= 0.6:
                    confidence_level = "Medium"
                    confidence_reason = "Exact indexed entity match or several supporting lexical signals."
                else:
                    confidence_level = "Low"
                    confidence_reason = "Partial keyword association without direct symbol confirmation."

                file_scores[file_obj.path] = {
                    "file": file_obj.path,
                    "relevance_score": min(round(score, 2), 1.0),
                    "confidence": confidence_level,
                    "confidence_reason": confidence_reason,
                    "reasons": reasons,
                    "matched_symbols": matched_symbols,
                    "file_type": file_obj.language or "text",
                    "is_test": file_obj.is_test_file,
                    "github_url": file_obj.github_url
                }

        sorted_results = sorted(file_scores.values(), key=lambda x: (-x["relevance_score"], x["file"]))
        return sorted_results[:20]

def related_references(text, github_url, full_name):
    """Return explicit issue/PR references with provenance from submitted text."""
    result = []
    seen = set()
    pattern = r"https://github\.com/([\w.-]+/[\w.-]+)/(issues|pull)/(\d+)|(?<![\w/#])#(\d+)"
    for match in re.finditer(pattern, text):
        repository, resource, number, shorthand = match.groups()
        if repository:
            kind = "pull_request" if resource == "pull" else "issue"
            url = f"https://github.com/{repository}/{resource}/{number}"
        else:
            kind = "issue_or_pr"
            repository, number = full_name, shorthand
            url = f"{github_url}/issues/{number}"
        key = (repository.lower(), kind, number)
        if key not in seen:
            seen.add(key)
            result.append({"number": number, "type": kind, "repository": repository,
                           "github_url": url, "provenance": "explicit text reference"})
        if len(result) == 20:
            break
    return result


def issue_context(body):
    headings = {
        "expected behavior": "expected_behavior", "actual behavior": "actual_behavior",
        "current behavior": "actual_behavior", "steps to reproduce": "reproduction",
        "reproduction steps": "reproduction", "reproduction": "reproduction",
        "environment": "environment", "error": "error", "error message": "error",
        "affected feature": "affected_feature",
    }
    result = {}
    parts = re.split(r"(?m)^#{1,6}[ 	]+([^\n]+)\n", body)
    for heading, section in zip(parts[1::2], parts[2::2]):
        key = headings.get(heading.strip().lower().rstrip(":"))
        if key and section.strip():
            result[key] = section.strip()[:1600]
    return result
