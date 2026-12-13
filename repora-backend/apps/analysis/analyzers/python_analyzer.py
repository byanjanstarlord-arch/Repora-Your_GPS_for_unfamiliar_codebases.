"""
Python AST Analyzer for Repora
Uses Python's native AST parser to extract symbols, classes, functions, imports, routes, and models.
"""
import ast
from typing import Dict, Any, List
from .base import BaseAnalyzer

class PythonAnalyzer(BaseAnalyzer):
    language = "python"

    def can_handle(self, file_path: str) -> bool:
        return file_path.lower().endswith('.py')

    def analyze(self, content: str, file_path: str) -> Dict[str, Any]:
        symbols: List[Dict[str, Any]] = []
        relationships: List[Dict[str, Any]] = []
        metadata: Dict[str, Any] = {
            "has_main": False,
            "parser": "python_ast",
            "framework_hints": set(),
            "imports": []
        }

        if not content:
            return {"symbols": symbols, "relationships": relationships, "metadata": metadata}

        try:
            tree = ast.parse(content, filename=file_path)
        except (SyntaxError, ValueError, RecursionError):
            # Fallback to line-based parsing if file has syntax errors
            return self._fallback_analyze(content, file_path)

        lines = content.splitlines()
        dynamic_names = {"__import__", "importlib.import_module"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                dynamic_names.update(f"{alias.asname}.import_module" for alias in node.names
                                     if alias.name == "importlib" and alias.asname)
            elif isinstance(node, ast.ImportFrom) and node.module == "importlib" and not node.level:
                dynamic_names.update(alias.asname or alias.name for alias in node.names
                                     if alias.name == "import_module")
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and self._get_name(node.func) in dynamic_names:
                argument = node.args[0] if node.args else None
                module = argument.value if isinstance(argument, ast.Constant) and isinstance(argument.value, str) else ""
                relationships.append({
                    "target_module": module,
                    "relationship_type": "dynamic_imports",
                    "is_inferred": True,
                    "confidence": 0.6,
                    "evidence": f"Line {node.lineno}: {self._get_name(node.func)}({module!r})" if module
                                else f"Line {node.lineno}: dynamic import target is unknown.",
                })

        for node in ast.iter_child_nodes(tree):
            # 1. Imports
            if isinstance(node, ast.Import):
                for alias in node.names:
                    target_mod = alias.name
                    evidence = lines[node.lineno - 1] if node.lineno <= len(lines) else f"import {target_mod}"
                    relationships.append({
                        "target_file": target_mod.replace('.', '/') + '.py',
                        "target_module": target_mod,
                        "relationship_type": "imports",
                        "confidence": 0.9,
                        "evidence": evidence.strip()
                    })
                    metadata["imports"].append(target_mod)
                    self._check_framework_hints(target_mod, metadata["framework_hints"])

            elif isinstance(node, ast.ImportFrom):
                target_mod = node.module or ''
                evidence = lines[node.lineno - 1] if node.lineno <= len(lines) else f"from {target_mod} import ..."
                # Convert module path to likely file path
                target_file = target_mod.replace('.', '/') + '.py' if target_mod else ''
                relationships.append({
                    "target_file": target_file,
                    "target_module": "." * node.level + target_mod,
                    "imported_names": [alias.name for alias in node.names] if not target_mod else [],
                    "relationship_type": "imports",
                    "confidence": 0.9,
                    "evidence": evidence.strip()
                })
                metadata["imports"].append(target_mod)
                self._check_framework_hints(target_mod, metadata["framework_hints"])

            # 2. Classes
            elif isinstance(node, ast.ClassDef):
                base_names = [self._get_name(b) for b in node.bases if self._get_name(b)]
                end_lineno = getattr(node, 'end_lineno', node.lineno)
                
                # Check for Django models or Pydantic models
                symbol_type = "class"
                if any(b.rsplit('.', 1)[-1] == 'Model' for b in base_names):
                    symbol_type = "model"
                    metadata["framework_hints"].add("django_or_orm")
                elif any('BaseModel' in b for b in base_names):
                    symbol_type = "model"
                    metadata["framework_hints"].add("pydantic")

                symbols.append({
                    "name": node.name,
                    "symbol_type": symbol_type,
                    "line_start": node.lineno,
                    "line_end": end_lineno,
                    "signature": f"class {node.name}({', '.join(base_names)})",
                    "metadata": {
                        "bases": base_names,
                        "docstring": ast.get_docstring(node) or ""
                    }
                })

                for base in base_names:
                    relationships.append({
                        "target_file": "",
                        "target_module": base,
                        "relationship_type": "inherits",
                        "confidence": 0.85,
                        "evidence": f"class {node.name}({base})"
                    })

                # Methods inside class
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        method_end = getattr(item, 'end_lineno', item.lineno)
                        symbols.append({
                            "name": f"{node.name}.{item.name}",
                            "symbol_type": "method",
                            "line_start": item.lineno,
                            "line_end": method_end,
                            "signature": self._build_func_signature(item),
                            "metadata": {
                                "class": node.name,
                                "is_async": isinstance(item, ast.AsyncFunctionDef),
                                "docstring": ast.get_docstring(item) or ""
                            }
                        })

            # 3. Functions
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                end_lineno = getattr(node, 'end_lineno', node.lineno)
                route_paths = [
                    d.args[0].value for d in node.decorator_list
                    if isinstance(d, ast.Call) and d.args and isinstance(d.args[0], ast.Constant)
                    and isinstance(d.args[0].value, str)
                    and self._get_name(d.func).rsplit('.', 1)[-1] in {'route', 'get', 'post', 'put', 'patch', 'delete', 'websocket'}
                ]
                decorators = [self._get_name(d) for d in node.decorator_list if self._get_name(d)]
                
                # Check if it's a route (e.g. @app.get, @router.post, @api_view)
                symbol_type = "function"
                if any(any(k in d.lower() for k in ['route', 'get', 'post', 'put', 'delete', 'api_view']) for d in decorators):
                    symbol_type = "route"

                symbols.append({
                    "name": node.name,
                    "symbol_type": symbol_type,
                    "line_start": min((d.lineno for d in node.decorator_list), default=node.lineno),
                    "line_end": end_lineno,
                    "signature": self._build_func_signature(node),
                    "metadata": {
                        "decorators": decorators,
                        "routes": route_paths,
                        "is_async": isinstance(node, ast.AsyncFunctionDef),
                        "docstring": ast.get_docstring(node) or ""
                    }
                })

            # 4. Check for `if __name__ == '__main__':`
            elif isinstance(node, ast.If):
                test = node.test
                if isinstance(test, ast.Compare):
                    if (isinstance(test.left, ast.Name) and test.left.id == '__name__'
                            and len(test.ops) == 1 and isinstance(test.ops[0], ast.Eq)
                            and isinstance(test.comparators[0], ast.Constant)
                            and test.comparators[0].value == '__main__'):
                        metadata["has_main"] = True
                        metadata["main_evidence"] = f"Python main guard at line {node.lineno}."

        self._inspect_framework_bindings(tree, metadata, symbols)
        metadata["framework_hints"] = sorted(metadata["framework_hints"])
        return {
            "symbols": symbols,
            "relationships": relationships,
            "metadata": metadata
        }

    def _inspect_framework_bindings(self, tree, metadata, symbols):
        route_names = set()
        application_names = {}
        for node in tree.body:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    binding = alias.asname or alias.name
                    if alias.name == "django.urls":
                        route_names.update(f"{binding}.{name}" for name in ("path", "re_path"))
                    if alias.name in ("fastapi", "flask"):
                        framework = "FastAPI" if alias.name == "fastapi" else "Flask"
                        application_names[f"{binding}.{framework}"] = framework
            elif isinstance(node, ast.ImportFrom) and not node.level:
                for alias in node.names:
                    if node.module == "django.urls" and alias.name in ("path", "re_path"):
                        route_names.add(alias.asname or alias.name)
                    if (node.module, alias.name) in (("fastapi", "FastAPI"), ("flask", "Flask")):
                        application_names[alias.asname or alias.name] = alias.name
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                if isinstance(node.value, ast.Call):
                    framework = application_names.get(self._get_name(node.value.func))
                    if framework and not metadata.get("has_main"):
                        metadata["has_main"] = True
                        metadata["main_evidence"] = f"{framework} application initialization at line {node.lineno}."
                if not isinstance(node.value, (ast.List, ast.Tuple)):
                    continue
                if not any(isinstance(target, ast.Name) and target.id == "urlpatterns" for target in targets):
                    continue
                for call in node.value.elts:
                    if not isinstance(call, ast.Call) or self._get_name(call.func) not in route_names or len(call.args) < 2:
                        continue
                    route, view = call.args[:2]
                    if not isinstance(route, ast.Constant) or not isinstance(route.value, str):
                        continue
                    handler = self._get_name(view)
                    symbols.append({
                        "name": "/" + route.value.lstrip("/"),
                        "symbol_type": "route",
                        "line_start": call.lineno, "line_end": call.end_lineno,
                        "signature": ast.unparse(call),
                        "metadata": {"routes": ["/" + route.value.lstrip("/")], "handler_expression": handler},
                    })

    def _check_framework_hints(self, mod_name: str, hints: set):
        mod_lower = mod_name.lower()
        if 'django' in mod_lower:
            hints.add('Django')
        elif 'fastapi' in mod_lower:
            hints.add('FastAPI')
        elif 'flask' in mod_lower:
            hints.add('Flask')
        elif 'tornado' in mod_lower:
            hints.add('Tornado')
        elif 'celery' in mod_lower:
            hints.add('Celery')
        elif 'pytest' in mod_lower or 'unittest' in mod_lower:
            hints.add('pytest/unittest')

    def _get_name(self, node) -> str:
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            val = self._get_name(node.value)
            return f"{val}.{node.attr}" if val else node.attr
        elif isinstance(node, ast.Call):
            return self._get_name(node.func)
        return ""

    def _build_func_signature(self, node: ast.FunctionDef) -> str:
        args = ast.unparse(node.args)
        prefix = "async def " if isinstance(node, ast.AsyncFunctionDef) else "def "
        return f"{prefix}{node.name}({args})"

    def _fallback_analyze(self, content: str, file_path: str) -> Dict[str, Any]:
        """Simple regex fallback if syntax error occurred."""
        import re
        symbols = []
        lines = content.splitlines()
        for i, line in enumerate(lines, 1):
            func_match = re.match(r'^\s*(?:async\s+)?def\s+([a-zA-Z0-9_]+)\s*\(', line)
            if func_match:
                symbols.append({
                    "name": func_match.group(1),
                    "symbol_type": "function",
                    "line_start": i,
                    "line_end": i,
                    "signature": line.strip(),
                    "metadata": {}
                })
            class_match = re.match(r'^\s*class\s+([a-zA-Z0-9_]+)', line)
            if class_match:
                symbols.append({
                    "name": class_match.group(1),
                    "symbol_type": "class",
                    "line_start": i,
                    "line_end": i,
                    "signature": line.strip(),
                    "metadata": {}
                })
        return {
            "symbols": symbols,
            "relationships": [],
            "metadata": {"has_main": False, "framework_hints": [], "parser": "heuristic"}
        }
