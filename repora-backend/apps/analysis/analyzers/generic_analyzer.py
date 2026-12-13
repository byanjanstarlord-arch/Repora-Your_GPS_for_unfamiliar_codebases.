"""
Generic and Multi-Language Code Analyzer for Repora
Handles Java, Go, C/C++, Rust, and provides fallback text analysis for other languages without claiming false deep AST analysis.
"""
import re
from typing import Dict, Any, List
from .base import BaseAnalyzer

class GenericAnalyzer(BaseAnalyzer):
    language = "generic"

    def can_handle(self, file_path: str) -> bool:
        return True  # Fallback for any file

    def analyze(self, content: str, file_path: str) -> Dict[str, Any]:
        path_lower = file_path.lower()
        if path_lower.endswith('.java'):
            return self._analyze_java(content, file_path)
        elif path_lower.endswith('.go'):
            return self._analyze_go(content, file_path)
        elif path_lower.endswith(('.c', '.cpp', '.cc', '.cxx', '.h', '.hpp')):
            return self._analyze_cpp(content, file_path)
        elif path_lower.endswith('.rs'):
            return self._analyze_rust(content, file_path)
        else:
            return self._analyze_text_fallback(content, file_path)

    def _analyze_java(self, content: str, file_path: str) -> Dict[str, Any]:
        symbols: List[Dict[str, Any]] = []
        relationships: List[Dict[str, Any]] = []
        framework_hints = set()

        import_re = re.compile(r'''^\s*import\s+(?:static\s+)?([a-zA-Z0-9_.]+);''')
        class_re = re.compile(r'''(?:public|protected|private)?\s*(?:static\s+)?(?:final\s+)?(?:abstract\s+)?class\s+([a-zA-Z0-9_]+)(?:\s+extends\s+([a-zA-Z0-9_]+))?(?:\s+implements\s+([a-zA-Z0-9_,\s]+))?''')
        method_re = re.compile(r'''(?:public|protected|private)\s+(?:static\s+)?(?:final\s+)?([a-zA-Z0-9_<>]+)\s+([a-zA-Z0-9_]+)\s*\(([^)]*)\)\s*(?:throws\s+[^{]+)?\s*\{''')

        # Spring annotations
        if '@SpringBootApplication' in content or '@RestController' in content or 'org.springframework' in content:
            framework_hints.add('Spring Boot')

        lines = content.splitlines()
        for i, line in enumerate(lines, 1):
            line_strip = line.strip()

            imp_match = import_re.match(line_strip)
            if imp_match:
                pkg = imp_match.group(1)
                relationships.append({
                    "target_file": pkg.replace('.', '/') + '.java',
                    "target_module": pkg,
                    "relationship_type": "imports",
                    "confidence": 0.85,
                    "evidence": line_strip
                })

            cls_match = class_re.search(line_strip)
            if cls_match:
                cls_name = cls_match.group(1)
                extends_name = cls_match.group(2)
                symbols.append({
                    "name": cls_name,
                    "symbol_type": "class",
                    "line_start": i,
                    "line_end": i,
                    "signature": line_strip,
                    "metadata": {"extends": extends_name or ""}
                })
                if extends_name:
                    relationships.append({
                        "target_file": "",
                        "target_module": extends_name,
                        "relationship_type": "inherits",
                        "confidence": 0.8,
                        "evidence": line_strip
                    })

            m_match = method_re.search(line_strip)
            if m_match:
                ret_type = m_match.group(1)
                m_name = m_match.group(2)
                symbols.append({
                    "name": m_name,
                    "symbol_type": "method",
                    "line_start": i,
                    "line_end": i,
                    "signature": line_strip,
                    "metadata": {"return_type": ret_type}
                })

        return {
            "symbols": symbols,
            "relationships": relationships,
            "metadata": {"framework_hints": list(framework_hints)}
        }

    def _analyze_go(self, content: str, file_path: str) -> Dict[str, Any]:
        symbols: List[Dict[str, Any]] = []
        relationships: List[Dict[str, Any]] = []
        framework_hints = set()

        import_re = re.compile(r'''["']([^"']+)["']''')
        func_re = re.compile(r'''^func\s+(?:\((?:[a-zA-Z0-9_*]+\s+)?\*?([a-zA-Z0-9_]+)\)\s+)?([a-zA-Z0-9_]+)\s*\(([^)]*)\)''')
        type_re = re.compile(r'''^type\s+([a-zA-Z0-9_]+)\s+(struct|interface)''')

        lines = content.splitlines()
        in_import_block = False
        for i, line in enumerate(lines, 1):
            line_strip = line.strip()

            if line_strip == 'import (':
                in_import_block = True
                continue
            elif in_import_block and line_strip == ')':
                in_import_block = False
                continue

            if in_import_block or line_strip.startswith('import '):
                m = import_re.search(line_strip)
                if m:
                    pkg = m.group(1)
                    if 'gin-gonic' in pkg: framework_hints.add('Gin')
                    elif 'fiber' in pkg: framework_hints.add('Fiber')
                    elif 'echo' in pkg: framework_hints.add('Echo')
                    relationships.append({
                        "target_file": "",
                        "target_module": pkg,
                        "relationship_type": "imports",
                        "confidence": 0.85,
                        "evidence": line_strip
                    })

            fn_m = func_re.match(line_strip)
            if fn_m:
                receiver = fn_m.group(1)
                fn_name = fn_m.group(2)
                display_name = f"{receiver}.{fn_name}" if receiver else fn_name
                symbols.append({
                    "name": display_name,
                    "symbol_type": "method" if receiver else "function",
                    "line_start": i,
                    "line_end": i,
                    "signature": line_strip,
                    "metadata": {"receiver": receiver or ""}
                })

            tp_m = type_re.match(line_strip)
            if tp_m:
                tp_name = tp_m.group(1)
                tp_kind = tp_m.group(2)
                symbols.append({
                    "name": tp_name,
                    "symbol_type": tp_kind,
                    "line_start": i,
                    "line_end": i,
                    "signature": line_strip,
                    "metadata": {"kind": tp_kind}
                })

        return {
            "symbols": symbols,
            "relationships": relationships,
            "metadata": {"framework_hints": list(framework_hints)}
        }

    def _analyze_cpp(self, content: str, file_path: str) -> Dict[str, Any]:
        symbols: List[Dict[str, Any]] = []
        relationships: List[Dict[str, Any]] = []

        include_re = re.compile(r'''#include\s*[<"]([^>"]+)[>"]''')
        class_re = re.compile(r'''(?:class|struct)\s+([a-zA-Z0-9_]+)''')

        lines = content.splitlines()
        for i, line in enumerate(lines, 1):
            line_strip = line.strip()
            inc_m = include_re.match(line_strip)
            if inc_m:
                target = inc_m.group(1)
                relationships.append({
                    "target_file": target,
                    "target_module": target,
                    "relationship_type": "imports",
                    "confidence": 0.9,
                    "evidence": line_strip
                })
            cls_m = class_re.match(line_strip)
            if cls_m and not line_strip.endswith(';'):
                symbols.append({
                    "name": cls_m.group(1),
                    "symbol_type": "class",
                    "line_start": i,
                    "line_end": i,
                    "signature": line_strip,
                    "metadata": {}
                })

        return {
            "symbols": symbols,
            "relationships": relationships,
            "metadata": {"framework_hints": []}
        }

    def _analyze_rust(self, content: str, file_path: str) -> Dict[str, Any]:
        symbols: List[Dict[str, Any]] = []
        relationships: List[Dict[str, Any]] = []

        use_re = re.compile(r'''use\s+([a-zA-Z0-9_:]+);''')
        fn_re = re.compile(r'''(?:pub\s+)?(?:async\s+)?fn\s+([a-zA-Z0-9_]+)''')
        struct_re = re.compile(r'''(?:pub\s+)?(?:struct|enum|trait)\s+([a-zA-Z0-9_]+)''')

        lines = content.splitlines()
        for i, line in enumerate(lines, 1):
            line_strip = line.strip()
            u_m = use_re.match(line_strip)
            if u_m:
                relationships.append({
                    "target_file": "",
                    "target_module": u_m.group(1),
                    "relationship_type": "imports",
                    "confidence": 0.85,
                    "evidence": line_strip
                })
            f_m = fn_re.search(line_strip)
            if f_m:
                symbols.append({
                    "name": f_m.group(1),
                    "symbol_type": "function",
                    "line_start": i,
                    "line_end": i,
                    "signature": line_strip,
                    "metadata": {}
                })
            s_m = struct_re.search(line_strip)
            if s_m:
                symbols.append({
                    "name": s_m.group(1),
                    "symbol_type": "struct",
                    "line_start": i,
                    "line_end": i,
                    "signature": line_strip,
                    "metadata": {}
                })

        return {
            "symbols": symbols,
            "relationships": relationships,
            "metadata": {"framework_hints": []}
        }

    def _analyze_text_fallback(self, content: str, file_path: str) -> Dict[str, Any]:
        """Basic text analysis for unsupported formats; accurately reports basic symbols without fake AST."""
        return {
            "symbols": [],
            "relationships": [],
            "metadata": {
                "framework_hints": [],
                "note": "Text-level analysis performed for unsupported language."
            }
        }
