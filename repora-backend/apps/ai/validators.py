"""Validate citation targets and ranges against the retrieved evidence."""
import re

from django.db.models import Max

from core.security import is_secret_file, redact_secrets

SECTION = re.compile(r"(?im)^\s*(?:#{1,6}\s+)?(?:\*\*)?Evidence:(?:\*\*)?\s*$")
CITATION = re.compile(r"^\s*[-*]\s+\x60?([^\x60]+?)\x60?\s*$")
LINE_RANGE = re.compile(r":([0-9]{1,8})(?:-([0-9]{1,8}))?$")


def extract_citations(text):
    section = SECTION.search(text)
    if not section:
        return []
    citations = []
    for line in text[section.end():].splitlines():
        if not line.strip():
            continue
        match = CITATION.fullmatch(line)
        if not match:
            citations.append({"file": "", "line_start": None, "line_end": None})
            continue
        path = match.group(1)
        bounds = LINE_RANGE.search(path)
        start = end = None
        if bounds:
            path = path[:bounds.start()]
            start = int(bounds.group(1))
            end = int(bounds.group(2) or bounds.group(1))
        citations.append({"file": path.removeprefix("./"), "line_start": start, "line_end": end})
    return citations


def validate_ai_response(analysis, answer, evidence_scope=None):
    citations = extract_citations(answer)
    paths = {citation["file"] for citation in citations if citation["file"] and not is_secret_file(citation["file"])}
    if evidence_scope is not None:
        paths.intersection_update(evidence_scope)
    files = {file.path: file for file in analysis.files.filter(path__in=paths).defer("indexed_text")
             .annotate(last_symbol_line=Max("symbols__line_end"))}
    verified = []
    invalid = False
    seen = set()
    for citation in citations:
        path, start, end = citation["file"], citation["line_start"], citation["line_end"]
        file = files.get(path)
        max_line = (file.metadata.get("line_count", file.last_symbol_line) or 0) if file else 0
        intervals = evidence_scope.get(path, []) if evidence_scope is not None else None
        if not file or (start is not None and (
            not 1 <= start <= end <= max_line
            or (intervals is not None and not any(left <= start <= end <= right for left, right in intervals))
        )):
            invalid = True
            continue
        if (path, start, end) in seen:
            continue
        seen.add((path, start, end))
        url = file.github_url
        if start is not None:
            url += f"#L{start}"
            if end > start:
                url += f"-L{end}"
        verified.append({**citation, "github_url": url})
    answer = redact_secrets(answer)
    if invalid:
        answer += "\n\n> [!WARNING]\n> Some citations fall outside the retrieved evidence."
    return answer, verified, bool(verified) and not invalid
