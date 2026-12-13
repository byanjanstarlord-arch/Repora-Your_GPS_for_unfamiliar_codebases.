"""
TypeScript Code Analyzer for Repora
Builds upon JavaScript analysis, adding interfaces, types, enums, and TypeScript generics.
"""
import re
from typing import Dict, Any, List
from .javascript_analyzer import JavaScriptAnalyzer

class TypeScriptAnalyzer(JavaScriptAnalyzer):
    language = "typescript"

    def can_handle(self, file_path: str) -> bool:
        path = file_path.lower()
        return path.endswith('.ts') or path.endswith('.tsx') or path.endswith('.mts') or path.endswith('.cts')

    def analyze(self, content: str, file_path: str) -> Dict[str, Any]:
        # Perform base JavaScript analysis
        base_result = super().analyze(content, file_path)
        symbols = base_result["symbols"]
        relationships = base_result["relationships"]
        metadata = base_result["metadata"]
        metadata["framework_hints"] = set(metadata["framework_hints"])
        metadata["framework_hints"].add("TypeScript")

        lines = content.splitlines()

        # TypeScript-specific regexes
        interface_re = re.compile(r'''(?:export\s+)?interface\s+([a-zA-Z0-9_$]+)(?:<[^>]+>)?(?:\s+extends\s+([a-zA-Z0-9_$,\s]+))?''')
        type_alias_re = re.compile(r'''(?:export\s+)?type\s+([a-zA-Z0-9_$]+)(?:<[^>]+>)?\s*=''')
        enum_re = re.compile(r'''(?:export\s+)?enum\s+([a-zA-Z0-9_$]+)''')

        for i, line in enumerate(lines, 1):
            line_strip = line.strip()

            # Interface check
            iface_match = interface_re.search(line_strip)
            if iface_match:
                iface_name = iface_match.group(1)
                extends_clause = iface_match.group(2)
                symbols.append({
                    "name": iface_name,
                    "symbol_type": "interface",
                    "line_start": i,
                    "line_end": i,
                    "signature": line_strip,
                    "metadata": {"extends": extends_clause or ""}
                })
                if extends_clause:
                    for parent in extends_clause.split(','):
                        relationships.append({
                            "target_file": "",
                            "target_module": parent.strip(),
                            "relationship_type": "inherits",
                            "confidence": 0.8,
                            "evidence": line_strip
                        })

            # Type alias check
            type_match = type_alias_re.search(line_strip)
            if type_match:
                type_name = type_match.group(1)
                symbols.append({
                    "name": type_name,
                    "symbol_type": "type",
                    "line_start": i,
                    "line_end": i,
                    "signature": line_strip,
                    "metadata": {}
                })

            # Enum check
            enum_match = enum_re.search(line_strip)
            if enum_match:
                enum_name = enum_match.group(1)
                symbols.append({
                    "name": enum_name,
                    "symbol_type": "enum",
                    "line_start": i,
                    "line_end": i,
                    "signature": line_strip,
                    "metadata": {}
                })

        metadata["framework_hints"] = list(metadata["framework_hints"])
        return {
            "symbols": symbols,
            "relationships": relationships,
            "metadata": metadata
        }
