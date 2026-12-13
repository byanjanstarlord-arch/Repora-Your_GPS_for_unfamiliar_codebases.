"""Evidence from supported dependency manifests."""
import json
import re
import tomllib
from pathlib import PurePosixPath

FRAMEWORKS = {
    "django": "Django", "flask": "Flask", "fastapi": "FastAPI",
    "express": "Express/Node", "fastify": "Fastify", "@nestjs/core": "NestJS",
    "react": "React", "next": "Next.js", "vue": "Vue", "@angular/core": "Angular",
    "github.com/gin-gonic/gin": "Gin", "rails": "Rails", "laravel/framework": "Laravel",
}


def manifest_frameworks(path, content):
    name = PurePosixPath(path).name
    dependencies = set()
    try:
        if name in ("package.json", "composer.json"):
            manifest = json.loads(content)
            if isinstance(manifest, dict):
                for key in ("dependencies", "devDependencies", "peerDependencies", "require", "require-dev"):
                    group = manifest.get(key)
                    if isinstance(group, dict):
                        dependencies.update(group)
        elif name == "pyproject.toml":
            manifest = tomllib.loads(content)
            declarations = manifest.get("project", {}).get("dependencies", [])
            if isinstance(declarations, list):
                dependencies.update(match.group() for line in declarations if isinstance(line, str)
                                    if (match := re.match(r"[\w.-]+", line)))
            poetry = manifest.get("tool", {}).get("poetry", {}).get("dependencies", {})
            if isinstance(poetry, dict):
                dependencies.update(poetry)
        elif name.startswith("requirements") and name.endswith(".txt"):
            dependencies.update(match.group() for line in content.splitlines()
                                if (match := re.match(r"[\w.-]+", line.strip())))
        elif name == "go.mod":
            dependencies.update(re.findall(r"(?m)^\s*(?:require\s+)?([\w./-]+)\s+v\d", content))
        elif name == "Gemfile":
            dependencies.update(re.findall(r"(?m)^\s*gem\s+['\"]([^'\"]+)", content))
        elif name in ("pom.xml", "build.gradle", "build.gradle.kts") and "org.springframework.boot" in content:
            return {"Spring Boot": "Build manifest references org.springframework.boot."}
    except (ValueError, TypeError, AttributeError):
        return {}
    return {FRAMEWORKS[name.lower()]: f"Manifest declares {name}." for name in sorted(dependencies)
            if name.lower() in FRAMEWORKS}
