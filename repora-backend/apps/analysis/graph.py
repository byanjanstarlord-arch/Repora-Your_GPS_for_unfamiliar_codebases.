"""
Repora Architecture Graph Builder
Computes high-level architectural layers and file-level dependency graphs based on actual repository evidence.
"""
from typing import List, Dict, Any
from .imports import resolve_import

def build_architecture_graph(files_data: List[Dict[str, Any]], relationships_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Constructs both High-Level architectural layers and File-Level dependency graph
    with canonical path resolution for all cross-module imports.
    """
    file_map = {f['path']: f for f in files_data}
    path_set = set(file_map.keys())

    # In-degree and out-degree tracking for file level
    incoming_edges = {f['path']: [] for f in files_data}
    outgoing_edges = {f['path']: [] for f in files_data}

    resolved_edges = []
    seen_edges = set()

    for rel in relationships_data:
        src = rel.get('source_file', '')
        raw_tgt = rel.get('target_file') or rel.get('target_module', '')
        tgt = resolve_import(src, raw_tgt, path_set)

        if src in path_set and tgt in path_set and src != tgt:
            edge_key = (src, tgt)
            if edge_key not in seen_edges:
                seen_edges.add(edge_key)
                if tgt not in outgoing_edges[src]:
                    outgoing_edges[src].append(tgt)
                if src not in incoming_edges[tgt]:
                    incoming_edges[tgt].append(src)
                resolved_edges.append({
                    "source": src,
                    "target": tgt,
                    "type": rel.get('relationship_type', 'imports'),
                    "confidence": rel.get('confidence', 0.9),
                    "evidence": rel.get('evidence', ''),
                    "provenance": "statically inferred" if rel.get('is_inferred') else "indexed import",
                })

    # 1. Classify files into architectural layers
    layers = {
        "entry_points": [],
        "application_layer": [],
        "services_logic": [],
        "data_models": [],
        "config_infrastructure": [],
        "tests": []
    }

    nodes = []
    for f in files_data:
        path = f['path'].lower()

        layer_id = "application_layer"
        if f.get('is_entry_point'):
            layer_id = "entry_points"
        elif f.get('is_test_file'):
            layer_id = "tests"
        elif f.get('is_config_file') or any(k in path for k in ['config', 'settings', 'env', 'docker', 'compose']):
            layer_id = "config_infrastructure"
        elif any(k in path for k in ['model', 'schema', 'entity', 'db', 'migration', 'database']):
            layer_id = "data_models"
        elif any(k in path for k in ['service', 'controller', 'api', 'route', 'view', 'handler', 'util', 'lib', 'core', 'context']):
            layer_id = "services_logic"

        node_summary = {
            "id": f['path'],
            "path": f['path'],
            "name": f['name'],
            "label": f['name'],
            "language": f['language'],
            "layer": layer_id,
            "symbols_count": f.get('symbols_count', 0),
            "is_entry_point": f.get('is_entry_point', False),
            "is_test_file": f.get('is_test_file', False),
            "is_config_file": f.get('is_config_file', False),
            "github_url": f.get('github_url', ''),
            "imports": outgoing_edges.get(f['path'], []),
            "imported_by": incoming_edges.get(f['path'], []),
            "imports_count": len(outgoing_edges.get(f['path'], [])),
            "imported_by_count": len(incoming_edges.get(f['path'], []))
        }

        layers[layer_id].append(node_summary)
        nodes.append(node_summary)

    return {
        "high_level": {
            "layers": [
                {"name": "Entry Points", "layer_id": "entry_points", "nodes": layers["entry_points"]},
                {"name": "Application & Routing", "layer_id": "application_layer", "nodes": layers["application_layer"]},
                {"name": "Services & Logic", "layer_id": "services_logic", "nodes": layers["services_logic"]},
                {"name": "Data Models & Storage", "layer_id": "data_models", "nodes": layers["data_models"]},
                {"name": "Configuration & Infrastructure", "layer_id": "config_infrastructure", "nodes": layers["config_infrastructure"]},
                {"name": "Tests & Verification", "layer_id": "tests", "nodes": layers["tests"]}
            ]
        },
        "file_level": {
            "nodes": nodes,
            "edges": resolved_edges
        }
    }
