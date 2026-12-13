"""Bounded impact traversal over indexed file imports."""
from collections import defaultdict, deque

from .test_engine import TestEngine

DEPLOYMENT_PATHS = ('.github/workflows/', 'dockerfile', 'docker-compose', 'helm/', 'k8s/', 'procfile')
RUNTIME_PATHS = ('urls.py', 'routes/', 'middleware', 'controller', 'models.py', 'schema')


class ImpactEngine:
    @staticmethod
    def calculate_impact(analysis, changed_file_paths, changed_symbols=None, *, depth=2):
        paths = list(dict.fromkeys(changed_file_paths))
        seeds = set(paths)
        files = {f.path: f for f in analysis.files.defer("indexed_text")}
        forward, reverse = defaultdict(list), defaultdict(list)
        for edge in analysis.relationships.filter(relationship_type__in=('imports', 'dynamic_imports')):
            if edge.source_file in files and edge.target_file in files:
                forward[edge.source_file].append((edge.target_file, edge))
                reverse[edge.target_file].append((edge.source_file, edge))

        def item(path, reason, confidence, **extra):
            return {
                "identifier": path, "type": "file", "reason": reason,
                "confidence": confidence, "github_url": files[path].github_url if path in files else "",
                **extra,
            }

        nodes = {}
        graph_edges = {}
        for path in paths[:30]:
            nodes[path] = {"id": path, "label": path.rsplit('/', 1)[-1], "category": "direct"}

        def walk(adjacency, category, relationship):
            queue = deque((path, [path]) for path in paths)
            visited = set(seeds)
            results = []
            while queue:
                origin, chain = queue.popleft()
                if len(chain) > depth:
                    continue
                for neighbor, edge in adjacency[origin]:
                    if neighbor in visited:
                        continue
                    if len(results) >= 100:
                        return results, True
                    visited.add(neighbor)
                    trace = [*chain, neighbor]
                    distance = len(trace) - 1
                    queue.append((neighbor, trace))
                    results.append(item(
                        neighbor, f"Import path from {trace[0]} ({distance} hop{'s' if distance != 1 else ''}).",
                        edge.confidence, source=trace[0], depth=distance, trace=trace,
                        evidence=edge.evidence,
                        provenance="statically inferred" if edge.is_inferred or distance > 1 else "indexed import",
                    ))
                    if origin in nodes and len(nodes) < 60:
                        nodes.setdefault(neighbor, {"id": neighbor, "label": neighbor.rsplit('/', 1)[-1],
                                                    "category": category})
                        graph_edges[(origin, neighbor, relationship)] = {
                            "source": origin, "target": neighbor, "relationship": relationship,
                            "evidence": edge.evidence,
                        }
            return results, False

        downstream, down_limit = walk(reverse, "dependency", "imported_by")
        upstream, up_limit = walk(forward, "reverse_dependency", "imports")
        direct = [item(path, "Selected change target.", 1.0, provenance="input") for path in paths]
        tests = TestEngine.find_suggested_tests(analysis, paths, changed_symbols, relationships=forward)
        test_items = [item(test["test_file"], test["reason"], 0.9 if test["confidence"] == "High" else 0.6,
                           provenance="suggested") for test in tests]
        runtime = [item(path, "Path matches a routing, middleware, or model convention.", 0.6,
                        provenance="path convention") for path in paths
                   if any(token in path.lower() for token in RUNTIME_PATHS)]
        deployment = [item(path, "Path matches a deployment configuration convention.", 0.6,
                           provenance="path convention") for path in paths
                      if any(token in path.lower() for token in DEPLOYMENT_PATHS)]
        return {
            "categories": {
                "direct_impact": direct, "dependency_impact": downstream,
                "reverse_dependency_impact": upstream, "runtime_impact": runtime,
                "test_impact": test_items, "deployment_impact": deployment,
            },
            "counts": {
                "direct": len(direct), "dependency": len(downstream), "reverse": len(upstream),
                "runtime": len(runtime), "test": len(tests), "deployment": len(deployment),
            },
            "graph": {"nodes": list(nodes.values()), "edges": list(graph_edges.values())},
            "depth": depth,
            "limited": down_limit or up_limit,
            "suggested_tests": tests,
        }
