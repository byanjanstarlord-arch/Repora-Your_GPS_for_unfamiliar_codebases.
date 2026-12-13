"""
Repora Code Search Service
Multi-layered search engine combining keyword matching, structural symbol queries, and intent mappings.
"""
import re
from typing import List, Dict, Any
from apps.analysis.models import RepositoryAnalysis, RepositoryFile, Symbol
from core.security import is_secret_file

INTENT_MAP = {
    'auth': ['auth', 'login', 'logout', 'jwt', 'token', 'session', 'user', 'password', 'oauth', 'credential'],
    'database': ['db', 'database', 'connection', 'model', 'schema', 'entity', 'postgres', 'mysql', 'sqlite', 'mongodb', 'orm', 'migrate'],
    'route': ['route', 'router', 'endpoint', 'url', 'path', 'api', 'handler', 'controller'],
    'email': ['email', 'mail', 'smtp', 'sendgrid', 'mailer', 'notification'],
    'payment': ['pay', 'payment', 'stripe', 'checkout', 'billing', 'invoice', 'card', 'paypal'],
    'registration': ['register', 'signup', 'create_user', 'user_creation', 'onboard'],
    'config': ['config', 'settings', 'env', 'constant', 'option']
}

STOP_WORDS = {
    'where', 'is', 'are', 'the', 'a', 'an', 'in', 'on', 'at', 'to', 'for',
    'of', 'and', 'or', 'how', 'what', 'which', 'do', 'does', 'located',
    'handled', 'created', 'stored', 'defined', 'live', 'lives'
}

class CodeSearchService:
    def search(self, analysis: RepositoryAnalysis, query: str, filters: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        if not query or not query.strip():
            return []

        filters = filters or {}
        cleaned_query = query.strip().lower()
        raw_terms = re.findall(r'\w+', cleaned_query)
        # Filter stop words to prevent common words like 'is' from matching arbitrary substrings
        query_terms = [t for t in raw_terms if t not in STOP_WORDS and len(t) > 1]
        if not query_terms:
            query_terms = raw_terms
        
        # Identify intents
        expanded_terms = set(query_terms)
        for intent, keywords in INTENT_MAP.items():
            if any(term in keywords or term.startswith(intent) for term in raw_terms):
                expanded_terms.update(keywords)

        results = []
        seen_keys = set()

        # 1. Search in Symbols (Functions, Classes, Routes, Models)
        files = RepositoryFile.objects.filter(analysis=analysis)
        for name, field in (('language', 'language__iexact'), ('extension', 'extension__iexact')):
            if filters.get(name):
                files = files.filter(**{field: filters[name]})
        if filters.get('directory'):
            files = files.filter(path__startswith=filters['directory'].strip('/') + '/')
        for flag in ('is_test_file', 'is_config_file'):
            if flag in filters:
                files = files.filter(**{flag: filters[flag]})
        symbols = Symbol.objects.filter(file__in=files).select_related('file').defer('file__indexed_text')

        for sym in symbols.iterator():
            if is_secret_file(sym.file.path):
                continue
            name_lower = sym.name.lower()
            sig_lower = (sym.signature or '').lower()
            file_path_lower = sym.file.path.lower()

            score = 0.0
            reasons = []

            # Exact symbol name match
            routes = sym.metadata.get('routes', [])
            if cleaned_query == name_lower or any(cleaned_query == route.lower() for route in routes):
                score = 2
                reasons.append(f"Exact indexed symbol or route match '{sym.name}'")
            elif cleaned_query in sig_lower or any(term in name_lower for term in query_terms):
                score += 0.8
                reasons.append('Indexed symbol name or signature matches the query')
            elif any(t in name_lower for t in expanded_terms):
                score += 0.65
                reasons.append(f"Symbol related to query intent")

            # Route match
            if sym.symbol_type == 'route' and any(t in ('route', 'router', 'api', 'endpoint') for t in expanded_terms):
                score += 0.3
                reasons.append("API Route definition")

            # File path relevance
            matched_path_term = next((t for t in query_terms if t in file_path_lower), None)
            if matched_path_term:
                score += 0.3
                reasons.append(f"Path contains '{matched_path_term}'")

            if score > 0.5:
                unique_key = f"{sym.file.path}:{sym.line_start}-{sym.line_end}"
                if unique_key not in seen_keys:
                    seen_keys.add(unique_key)
                    gh_url = f"{sym.file.github_url}#L{sym.line_start}"
                    if sym.line_end > sym.line_start:
                        gh_url += f"-L{sym.line_end}"

                    confidence = min(round(score, 2), 0.99)
                    results.append({
                        "file": sym.file.path,
                        "line_start": sym.line_start,
                        "line_end": sym.line_end,
                        "symbol": sym.name,
                        "match_type": sym.symbol_type,
                        "reason": "; ".join(reasons),
                        "confidence": confidence,
                        "signature": sym.signature,
                        "routes": routes,
                        "_rank": score,
                        "github_url": gh_url
                    })

        # 2. Search in File Paths & Entrypoints
        for f in files.defer("indexed_text").iterator():
            if is_secret_file(f.path):
                continue
            path_lower = f.path.lower()
            file_score = 0.0
            file_reasons = []

            matched_file_term = next((t for t in query_terms if t in path_lower), None)
            if cleaned_query == path_lower or cleaned_query == f.name.lower():
                file_score = 3 if cleaned_query == path_lower else 2.5
                file_reasons.append("Exact file path or name match")
            elif matched_file_term:
                file_score += 0.75
                file_reasons.append(f"File path matches term '{matched_file_term}'")
            elif any(term in path_lower for term in expanded_terms):
                file_score += 0.6
                file_reasons.append("File path matches query topic")

            if file_score > 0.5:
                unique_key = f"{f.path}:1"
                if unique_key not in seen_keys:
                    seen_keys.add(unique_key)
                    results.append({
                        "file": f.path,
                        "line_start": None,
                        "line_end": None,
                        "symbol": f.name,
                        "match_type": "file",
                        "reason": "; ".join(file_reasons),
                        "confidence": min(round(file_score, 2), 0.95),
                        "signature": f.path,
                        "_rank": file_score,
                        "github_url": f.github_url
                    })

        if len(cleaned_query) >= 2:
            for source in files.filter(indexed_text__icontains=cleaned_query)[:25]:
                if is_secret_file(source.path):
                    continue
                for number, line in enumerate(source.indexed_text.splitlines(), 1):
                    if cleaned_query in line.lower():
                        results.append({
                            "file": source.path, "symbol": source.name, "match_type": "text",
                            "line_start": number, "line_end": number, "reason": "Exact indexed text match",
                            "confidence": 0.9, "signature": line.strip()[:240],
                            "github_url": f"{source.github_url}#L{number}", "_rank": 1.2,
                        })
                        break
            for edge in analysis.relationships.filter(source_file__in=files.values('path'),
                                                      relationship_type__in=('imports', 'dynamic_imports'),
                                                      target_file__icontains=cleaned_query)[:25]:
                source = files.defer("indexed_text").filter(path=edge.source_file).first()
                if source and not is_secret_file(source.path):
                    results.append({
                        "file": source.path, "symbol": edge.target_file, "match_type": "import",
                        "line_start": None, "line_end": None, "reason": edge.evidence,
                        "confidence": edge.confidence, "signature": "", "github_url": source.github_url,
                        "_rank": 0.72,
                    })

        # Apply optional filters
        if filters and isinstance(filters, dict):
            match_type = filters.get('type') or filters.get('match_type')
            if match_type:
                results = [r for r in results if r.get('match_type') == match_type]

        # Sort by confidence descending
        results.sort(key=lambda row: (-row["_rank"], row["file"], row["line_start"] or 0, row["symbol"]))
        for row in results[:25]:
            row.pop("_rank")
        return results[:25]
