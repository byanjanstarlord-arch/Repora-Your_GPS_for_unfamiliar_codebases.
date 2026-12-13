"""
JavaScript Code Analyzer for Repora
Extracts functions, arrow functions, classes, methods, imports, routes, and framework hints.
"""
import re
from typing import Dict, Any, List
from .base import BaseAnalyzer

class JavaScriptAnalyzer(BaseAnalyzer):
    language = "javascript"

    def can_handle(self, file_path: str) -> bool:
        path = file_path.lower()
        return path.endswith('.js') or path.endswith('.jsx') or path.endswith('.mjs') or path.endswith('.cjs')

    def analyze(self, content: str, file_path: str) -> Dict[str, Any]:
        symbols: List[Dict[str, Any]] = []
        relationships: List[Dict[str, Any]] = []
        framework_hints = set()
        imports = []

        if not content:
            return {"symbols": symbols, "relationships": relationships, "metadata": {"framework_hints": []}}

        lines = content.splitlines()

        # Regex patterns
        # 1. Imports: import ... from '...'; or const ... = require('...');
        import_es_re = re.compile(r'''import\s+(?:(?:(?:\*\s+as\s+\w+|[\w\s{},]+)\s+from\s+)?['"]([^'"]+)['"])''')
        require_re = re.compile(r'''require\s*\(\s*['"]([^'"]+)['"]\s*\)''')

        dynamic_re = re.compile(r"""\bimport\s*\(\s*(['"])([^'"]+)\1\s*\)""")
        dynamic_call_re = re.compile(r"\b(?:import|require)\s*\(")

        # 2. Functions: function name(...), async function name(...)
        func_decl_re = re.compile(r'''(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*([a-zA-Z0-9_$]+)\s*\(([^)]*)\)''')

        # 3. Arrow / assigned functions: const/let/var name = (async)? (...) => or function(...)
        func_assign_re = re.compile(r'''(?:export\s+)?(?:const|let|var)\s+([a-zA-Z0-9_$]+)\s*=\s*(?:async\s*)?(?:\(([^)]*)\)|[a-zA-Z0-9_$]+)\s*=>''')

        # 4. Classes: class Name extends Base
        class_re = re.compile(r'''(?:export\s+)?(?:default\s+)?class\s+([a-zA-Z0-9_$]+)(?:\s+extends\s+([a-zA-Z0-9_$.]+))?''')

        # 5. Express/HTTP routes: app.get('/...', ...), router.post('/...', ...)
        route_re = re.compile(r'''(?:app|router|server)\.(get|post|put|delete|patch|options)\s*\(\s*['"]([^'"]+)['"]''', re.IGNORECASE)

        # 6. React component hints
        react_re = re.compile(r'''(?:useState|useEffect|useContext|useMemo|useCallback|React\.createElement|<[A-Z][a-zA-Z0-9]+)''')
        if react_re.search(content):
            framework_hints.add('React')

        for i, line in enumerate(lines, 1):
            line_strip = line.strip()

            # Skip pure comments
            if line_strip.startswith('//') or line_strip.startswith('/*') or line_strip.startswith('*'):
                continue

            # Check imports
            es_match = import_es_re.search(line_strip)
            if es_match:
                target_mod = es_match.group(1)
                imports.append(target_mod)
                self._check_js_frameworks(target_mod, framework_hints)
                target_file = self._resolve_js_path(target_mod)
                relationships.append({
                    "target_file": target_file,
                    "target_module": target_mod,
                    "relationship_type": "imports",
                    "confidence": 0.9,
                    "evidence": line_strip
                })

            req_match = require_re.search(line_strip)
            if req_match:
                target_mod = req_match.group(1)
                imports.append(target_mod)
                self._check_js_frameworks(target_mod, framework_hints)
                target_file = self._resolve_js_path(target_mod)
                relationships.append({
                    "target_file": target_file,
                    "target_module": target_mod,
                    "relationship_type": "imports",
                    "confidence": 0.85,
                    "evidence": line_strip
                })

            dynamic_match = dynamic_re.search(line_strip)
            if dynamic_match or (not req_match and dynamic_call_re.search(line_strip)):
                module = dynamic_match.group(2) if dynamic_match else ""
                relationships.append({
                    "target_module": module, "relationship_type": "dynamic_imports",
                    "confidence": 0.5, "is_inferred": True,
                    "evidence": f"Line {i}: literal dynamic import of {module!r}." if module
                                else f"Line {i}: dynamic import target is unknown.",
                })

            # Check routes
            route_match = route_re.search(line_strip)
            if route_match:
                method = route_match.group(1).upper()
                route_path = route_match.group(2)
                symbols.append({
                    "name": f"{method} {route_path}",
                    "symbol_type": "route",
                    "line_start": i,
                    "line_end": i,
                    "signature": line_strip,
                    "metadata": {"method": method, "path": route_path, "routes": [route_path]}
                })
                framework_hints.add("Express/Node")

            # Check classes
            class_match = class_re.search(line_strip)
            if class_match:
                class_name = class_match.group(1)
                base_name = class_match.group(2)
                symbols.append({
                    "name": class_name,
                    "symbol_type": "class",
                    "line_start": i,
                    "line_end": i,
                    "signature": line_strip,
                    "metadata": {"base": base_name or ""}
                })
                if base_name:
                    relationships.append({
                        "target_file": "",
                        "target_module": base_name,
                        "relationship_type": "inherits",
                        "confidence": 0.8,
                        "evidence": line_strip
                    })

            # Check function declarations
            fn_match = func_decl_re.search(line_strip)
            if fn_match:
                fn_name = fn_match.group(1)
                params = fn_match.group(2)
                # Check if it looks like a React component (starts with uppercase)
                sym_type = "component" if (fn_name[0].isupper() and "React" in framework_hints) else "function"
                symbols.append({
                    "name": fn_name,
                    "symbol_type": sym_type,
                    "line_start": i,
                    "line_end": i,
                    "signature": f"function {fn_name}({params})",
                    "metadata": {"is_component": sym_type == "component"}
                })

            # Check assigned functions
            fa_match = func_assign_re.search(line_strip)
            if fa_match:
                fn_name = fa_match.group(1)
                params = fa_match.group(2) or ""
                sym_type = "component" if (fn_name[0].isupper() and "React" in framework_hints) else "function"
                symbols.append({
                    "name": fn_name,
                    "symbol_type": sym_type,
                    "line_start": i,
                    "line_end": i,
                    "signature": f"const {fn_name} = ({params}) =>",
                    "metadata": {"is_component": sym_type == "component"}
                })

        return {
            "symbols": symbols,
            "relationships": relationships,
            "metadata": {
                "framework_hints": list(framework_hints),
                "imports": imports
            }
        }

    def _resolve_js_path(self, target_mod: str) -> str:
        if target_mod.startswith('.'):
            # Local import
            cleaned = target_mod.lstrip('./')
            if not any(cleaned.endswith(ext) for ext in ['.js', '.jsx', '.ts', '.tsx', '.json']):
                return cleaned + '.js'
            return cleaned
        return ""

    def _check_js_frameworks(self, mod: str, hints: set):
        m = mod.lower()
        if m in ('react', 'react-dom'):
            hints.add('React')
        elif m in ('next', 'next/router', 'next/navigation'):
            hints.add('Next.js')
        elif m == 'express':
            hints.add('Express/Node')
        elif m == 'fastify':
            hints.add('Fastify')
        elif m in ('vue', '@vue/runtime-core'):
            hints.add('Vue')
        elif m in ('@nestjs/core', '@nestjs/common'):
            hints.add('NestJS')
        elif m in ('jest', 'mocha', 'chai', 'vitest', 'cypress'):
            hints.add('Testing Framework')
