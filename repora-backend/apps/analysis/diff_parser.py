"""
Repora Diff Parser (v0.2)
Parses unified git diffs, extracts line numbers, identifies changed symbols, and classifies files.
"""
import re
from typing import List, Dict, Any, Optional

GENERATED_FILE_PATTERNS = [
    r'.*\.min\.(js|css)$',
    r'.*\.lock$',
    r'.*package-lock\.json$',
    r'.*yarn\.lock$',
    r'.*pnpm-lock\.yaml$',
    r'.*Cargo\.lock$',
    r'.*poetry\.lock$',
    r'.*Pipfile\.lock$',
    r'.*\.bundle\.(js|css)$',
    r'.*\.map$',
    r'.*dist\/.*',
    r'.*build\/.*',
    r'.*out\/.*',
    r'.*coverage\/.*'
]

CONFIG_FILE_PATTERNS = [
    r'.*package\.json$',
    r'.*requirements.*\.txt$',
    r'.*pyproject\.toml$',
    r'.*Cargo\.toml$',
    r'.*go\.mod$',
    r'.*pom\.xml$',
    r'.*build\.gradle.*',
    r'.*Dockerfile.*',
    r'.*docker-compose.*\.ya?ml$',
    r'.*\.env.*',
    r'.*tsconfig.*\.json$',
    r'.*vite\.config\..*',
    r'.*webpack\.config\..*',
    r'.*next\.config\..*',
    r'.*\.github\/workflows\/.*\.ya?ml$'
]

TEST_FILE_PATTERNS = [
    r"(?:.*/)?(?:tests?|__tests__|spec)/.*",
    r"(?:.*/)?test_[^/]+\.py$",
    r"(?:.*/)?tests\.py$",
    r".*(?:_test|\.test|\.spec)\.[^/]+$",
    r".*(?:Test|Tests)\.java$",
]


def is_pattern_match(path: str, patterns: List[str]) -> bool:
    for pat in patterns:
        if re.match(pat, path, re.IGNORECASE):
            return True
    return False

class DiffParser:
    """
    Parses unified git diffs and maps changes to line ranges and symbols.
    """

    @staticmethod
    def parse_unified_diff(diff_text: str) -> List[Dict[str, Any]]:
        """
        Parses unified diff into structured file change items.
        """
        files = []
        if not diff_text:
            return files

        # Split diff by "diff --git"
        chunks = re.split(r'(^diff --git )', diff_text, flags=re.MULTILINE)
        if len(chunks) <= 1:
            # Try splitting by "--- "
            chunks = re.split(r'(^--- )', diff_text, flags=re.MULTILINE)
            if len(chunks) <= 1:
                return files

        current_text = ""
        for i in range(1, len(chunks), 2):
            header = chunks[i]
            body = chunks[i+1] if i+1 < len(chunks) else ""
            file_diff = header + body
            parsed = DiffParser._parse_single_file_diff(file_diff)
            if parsed:
                files.append(parsed)

        return files

    @staticmethod
    def _parse_single_file_diff(file_diff: str) -> Optional[Dict[str, Any]]:
        lines = file_diff.splitlines()
        file_path = None
        prev_path = None
        change_type = 'modified'
        additions = 0
        deletions = 0
        changed_line_ranges = []  # List of (start_line, end_line)

        for line in lines:
            if line.startswith('--- a/'):
                prev_path = line[6:].strip()
            elif line.startswith('--- /dev/null'):
                change_type = 'added'
            elif line.startswith('+++ b/'):
                file_path = line[6:].strip()
            elif line.startswith('+++ /dev/null'):
                change_type = 'deleted'
                file_path = prev_path

            # Detect git hunk header @@ -old_start,old_count +new_start,new_count @@
            if line.startswith('@@'):
                m = re.search(r'@@ -(\d+)(?:,\d+)? \+(\d+)(?:,(\d+))? @@', line)
                if m:
                    new_start = int(m.group(2))
                    new_count = int(m.group(3)) if m.group(3) else 1
                    changed_line_ranges.append((new_start, new_start + max(new_count - 1, 0)))

            if line.startswith('+') and not line.startswith('+++'):
                additions += 1
            elif line.startswith('-') and not line.startswith('---'):
                deletions += 1

        if not file_path:
            # Fallback parse from diff --git a/path b/path
            first_line = lines[0] if lines else ''
            m = re.match(r'diff --git a/(.*) b/(.*)', first_line)
            if m:
                file_path = m.group(2)

        if not file_path:
            return None

        # Classify flags
        is_test = is_pattern_match(file_path, TEST_FILE_PATTERNS)
        is_config = is_pattern_match(file_path, CONFIG_FILE_PATTERNS)
        is_generated = is_pattern_match(file_path, GENERATED_FILE_PATTERNS)

        return {
            "file_path": file_path,
            "previous_path": prev_path,
            "change_type": change_type,
            "additions": additions,
            "deletions": deletions,
            "patch": file_diff,
            "is_test": is_test,
            "is_config": is_config,
            "is_generated": is_generated,
            "changed_line_ranges": changed_line_ranges
        }

    @staticmethod
    def identify_changed_symbols(file_symbols: List[Dict[str, Any]], line_ranges: List[tuple]) -> List[Dict[str, Any]]:
        """
        Intersects file AST symbols with changed line ranges from the diff.
        """
        changed_symbols = []
        seen = set()

        for sym in file_symbols:
            s_start = sym.get('line_start', 1)
            s_end = sym.get('line_end', s_start)
            name = sym.get('name')

            is_modified = False
            for r_start, r_end in line_ranges:
                # Check overlap: max(start1, start2) <= min(end1, end2)
                if max(s_start, r_start) <= min(s_end, r_end):
                    is_modified = True
                    break

            if is_modified and name not in seen:
                seen.add(name)
                changed_symbols.append({
                    "symbol_name": name,
                    "symbol_type": sym.get('symbol_type', 'function'),
                    "start_line": s_start,
                    "end_line": s_end,
                    "change_type": "modified",
                    "signature": sym.get('signature', ''),
                    "confidence": 0.95,
                    "evidence": f"Lines {s_start}-{s_end} intersected with diff ranges"
                })

        return changed_symbols
