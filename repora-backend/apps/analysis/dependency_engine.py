"""
Repora Dependency & Cycle Detection Engine (v0.2)
Computes file/symbol dependencies, reverse imports, circular dependency cycles, and fan-in/fan-out metrics.
"""
from typing import Dict, Any, List, Set, Tuple
from collections import defaultdict
from apps.analysis.models import RepositoryAnalysis, Relationship, RepositoryFile

class DependencyEngine:
    @staticmethod
    def analyze_dependencies(analysis: RepositoryAnalysis) -> Dict[str, Any]:
        """
        Builds complete dependency graph, detects circular imports, and identifies critical hub files.
        """
        relationships = list(analysis.relationships.all())
        files = {f.path: f for f in analysis.files.defer("indexed_text")}

        # Adjacency maps
        forward_deps = defaultdict(list) # file -> list of targets
        reverse_deps = defaultdict(list) # target -> list of sources
        dep_details = defaultdict(list)

        for rel in relationships:
            src = rel.source_file
            tgt = rel.target_file

            if tgt not in files or src not in files or rel.relationship_type not in ('imports', 'dynamic_imports'):
                continue
            target_id = tgt
            forward_deps[src].append(target_id)
            reverse_deps[target_id].append(src)

            dep_details[src].append({
                "target": target_id,
                "relationship_type": rel.relationship_type,
                "confidence": rel.confidence,
                "evidence": rel.evidence,
                "is_inferred": rel.is_inferred
            })

        # 1. Circular Dependency Detection using DFS
        cycles = DependencyEngine._find_cycles(forward_deps)

        # 2. Fan-In (incoming dependencies - how many files depend on this file)
        fan_in = [
            {
                "file": f_path,
                "count": len(set(reverse_deps[f_path])),
                "dependents": sorted(set(reverse_deps[f_path]))[:10]
            }
            for f_path in files if len(reverse_deps[f_path]) > 0
        ]
        fan_in.sort(key=lambda x: x["count"], reverse=True)

        # 3. Fan-Out (outgoing dependencies - how many files this file imports)
        fan_out = [
            {
                "file": f_path,
                "count": len(set(forward_deps[f_path])),
                "dependencies": sorted(set(forward_deps[f_path]))[:10]
            }
            for f_path in files if len(forward_deps[f_path]) > 0
        ]
        fan_out.sort(key=lambda x: x["count"], reverse=True)

        return {
            "total_dependencies": sum(len(entries) for entries in dep_details.values()),
            "cycles_detected": len(cycles),
            "cycles": cycles,
            "high_fan_in": fan_in[:10],
            "high_fan_out": fan_out[:10],
            "file_dependencies": dict(dep_details)
        }

    @staticmethod
    def _find_cycles(adj_map: Dict[str, List[str]]) -> List[Dict[str, Any]]:
        """Report representative cycle paths without recursing on long chains."""
        visited = set()
        cycles = []
        seen_cycles = set()
        for root in adj_map:
            if root in visited:
                continue
            visited.add(root)
            path = [root]
            active = {root: 0}
            stack = [iter(adj_map[root])]
            while stack:
                neighbor = next(stack[-1], None)
                if neighbor is None:
                    stack.pop()
                    del active[path.pop()]
                elif neighbor in active:
                    cycle = path[active[neighbor]:]
                    key = frozenset(cycle)
                    if len(cycle) > 1 and key not in seen_cycles:
                        seen_cycles.add(key)
                        closed = [*cycle, neighbor]
                        display = " -> ".join(closed)
                        cycles.append({
                            "path": closed, "display": display, "files_count": len(cycle),
                            "severity": "high" if len(cycle) == 2 else "medium",
                            "is_confirmed": False,
                            "explanation": f"Static import cycle: {display}.",
                        })
                        if len(cycles) == 10:
                            return cycles
                elif neighbor in adj_map and neighbor not in visited:
                    visited.add(neighbor)
                    active[neighbor] = len(path)
                    path.append(neighbor)
                    stack.append(iter(adj_map[neighbor]))
        return cycles
