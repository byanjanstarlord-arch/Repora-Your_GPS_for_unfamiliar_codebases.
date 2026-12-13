"""
Repora Test Intelligence Engine (v0.2)
Discovers test files and intelligently matches them to changed files, symbols, routes, or issues.
"""
from collections import defaultdict
from pathlib import PurePosixPath
from typing import List, Dict, Any
from apps.analysis.models import RepositoryAnalysis, RepositoryFile

class TestEngine:
    @staticmethod
    def find_suggested_tests(analysis: RepositoryAnalysis, target_files: List[str], target_symbols: List[str] = None, *, relationships=None) -> List[Dict[str, Any]]:
        """
        Discovers and ranks suggested tests covering the target files and symbols.
        """
        suggested = []
        target_symbols = target_symbols or []

        # Find all test files in repository
        test_files = list(RepositoryFile.objects.filter(
            analysis=analysis,
            is_test_file=True
        ).defer("indexed_text").prefetch_related('symbols'))

        if relationships is None:
            relationships = defaultdict(list)
            for rel in analysis.relationships.filter(relationship_type__in=('imports', 'dynamic_imports')):
                relationships[rel.source_file].append((rel.target_file, rel))
        targets = set(target_files)

        for t_file in test_files:
            t_path = t_file.path
            t_name_lower = t_file.name.lower()
            reasons = []
            confidence = "Low"
            match_type = "naming_convention"

            # 1. Direct import signal: test file imports one of target files
            imported_by_test = relationships.get(t_path, [])
            for target, edge in imported_by_test:
                if target in targets:
                    reasons.append(f"Indexed import of '{target}'. {edge.evidence}")
                    confidence = "Medium" if edge.is_inferred else "High"
                    match_type = "inferred_import" if edge.is_inferred else "direct_import"
                    if confidence == "High":
                        break
            if not reasons:
                for dependency, edge in imported_by_test:
                    matches = sorted({path for path, _ in relationships.get(dependency, [])} & targets)
                    if matches:
                        reasons.append(f"Import chain from this test through '{dependency}' to '{matches[0]}'.")
                        confidence = "Medium"
                        match_type = "indirect_import"
                        break

            # 2. File naming convention (e.g. accounts/views.py -> test_views.py or test_accounts.py)
            for target in target_files:
                parts = target.replace('\\', '/').split('/')
                stem = parts[-1].split('.')[0] # e.g. 'views' or 'auth'
                parent = parts[-2] if len(parts) > 1 else '' # e.g. 'accounts'

                test_stem = PurePosixPath(t_name_lower).stem
                if test_stem in (f"test_{stem}", f"{stem}_test", f"{stem}.test", f"{stem}.spec"):
                    reasons.append(f"Test name matches target module '{stem}'")
                    if confidence == "Low":
                        confidence = "Medium"
                        match_type = "name_convention"
                elif parent and (f"test_{parent}" in t_name_lower or f"{parent}_test" in t_name_lower):
                    reasons.append(f"Test suite matches target component directory '{parent}'")
                    if confidence == "Low":
                        confidence = "Medium"
                        match_type = "module_convention"

            # 3. Symbol match in test functions
            test_symbols = [s.name for s in t_file.symbols.all()]
            for ts in target_symbols:
                for test_sym in test_symbols:
                    if ts.lower() in test_sym.lower():
                        reasons.append(f"Test symbol name '{test_sym}' contains '{ts}'")
                        if confidence == "Low":
                            confidence = "Medium"
                            match_type = "symbol_match"
                        break

            if reasons:
                suggested.append({
                    "test_file": t_path,
                    "reason": "; ".join(reasons),
                    "confidence": confidence,
                    "match_type": match_type,
                    "status": "Suggested test",
                    "github_url": t_file.github_url
                })

        # Sort High confidence first
        confidence_order = {"High": 0, "Medium": 1, "Low": 2}
        suggested.sort(key=lambda x: confidence_order.get(x["confidence"], 3))
        return suggested[:15]
