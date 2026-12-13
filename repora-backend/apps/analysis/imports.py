"""Resolve imports using module syntax and known repository paths."""
import posixpath

JS_EXTENSIONS = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".json")


def resolve_import(source, target, paths, *, module=None, imported_names=()):
    if module is None:
        # Older snapshots only stored normalized guesses. Exact paths are usable.
        return target if target in paths else None
    directory = posixpath.dirname(source)
    if source.endswith(".py"):
        level = len(module) - len(module.lstrip("."))
        name = module.lstrip(".").replace(".", "/")
        if level:
            parts = directory.split("/") if directory else []
            if level > len(parts):
                return None
            root = "/".join(parts[:len(parts) - level + 1])
            names = [name] if name else imported_names
            candidates = [posixpath.join(root, item) for item in names if item and item != "*"]
        else:
            candidates = [name, f"src/{name}"] if name else []
        matches = {f"{candidate}{suffix}" for candidate in candidates for suffix in (".py", "/__init__.py")
                   if f"{candidate}{suffix}" in paths}
        return next(iter(matches)) if len(matches) == 1 else None
    if source.endswith(JS_EXTENSIONS) and module.startswith(("./", "../")):
        base = posixpath.normpath(posixpath.join(directory, module))
        if base in paths:
            return base
        matches = {candidate for extension in JS_EXTENSIONS
                   for candidate in (base + extension, f"{base}/index{extension}") if candidate in paths}
        return next(iter(matches)) if len(matches) == 1 else None
    return None
