"""Collect and analyze GitHub pull requests against their diff revisions."""
import re
from time import monotonic

from django.db import transaction
from django.utils import timezone

from core.exceptions import GitHubApiException, ReporaException
from core.security import is_secret_file, redact_secrets
from .diff_parser import CONFIG_FILE_PATTERNS, GENERATED_FILE_PATTERNS, TEST_FILE_PATTERNS, is_pattern_match
from .impact_engine import ImpactEngine
from .issue_engine import related_references
from .models import ChangedFile, ChangedSymbol, PullRequest, RiskAssessment
from .risk_engine import RiskEngine
from .services import RepositoryAnalysisService

HUNK = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def changed_lines(patch):
    old_lines, new_lines = set(), set()
    old = new = None
    for line in patch.splitlines():
        match = HUNK.match(line)
        if match:
            old, new = map(int, match.groups())
        elif old is not None:
            if line.startswith("-"):
                old_lines.add(old)
                old += 1
            elif line.startswith("+"):
                new_lines.add(new)
                new += 1
            elif line.startswith(" "):
                old += 1
                new += 1
    return old_lines, new_lines


def compare_symbols(before, after, old_lines, new_lines):
    def group(symbols):
        result = {}
        for symbol in symbols:
            key = (symbol["name"], symbol["symbol_type"])
            result.setdefault(key, []).append(symbol)
        return result

    def intersects(symbol, lines):
        return any(symbol["line_start"] <= line <= symbol["line_end"] for line in lines)

    previous, current = group(before), group(after)
    results = []
    for key in dict.fromkeys([*previous, *current]):
        old, new = previous.get(key, []), current.get(key, [])
        if len(old) > 1 or len(new) > 1:
            # Duplicate declarations cannot be paired confidently.
            continue
        old = old[0] if old else None
        new = new[0] if new else None
        touched_before = bool(old and intersects(old, old_lines))
        touched_after = bool(new and intersects(new, new_lines))
        if not (touched_before or touched_after):
            continue
        symbol = new or old
        results.append({
            "symbol_name": symbol["name"], "symbol_type": symbol["symbol_type"],
            "start_line": symbol["line_start"], "end_line": symbol["line_end"],
            "change_type": "modified" if old and new else ("added" if new else "removed"),
            "signature": redact_secrets(symbol.get("signature") or ""),
            "previous_signature": redact_secrets(old.get("signature") or "") if old else "",
            "line_side": "head" if new else "merge_base",
            "confidence": 0.95,
            "evidence": "Changed patch lines intersect the Python AST declaration on "
                        + ("both revisions." if touched_before and touched_after else
                           "the head revision." if touched_after else "the merge base."),
        })
    return results


def pr_fields(data):
    return {
        "title": data.get("title", ""), "body": data.get("body") or "",
        "state": data.get("state", "open"), "author": (data.get("user") or {}).get("login", ""),
        "base_branch": data.get("base", {}).get("ref", ""),
        "head_branch": data.get("head", {}).get("ref", ""),
        "mergeable_status": data.get("mergeable_state") or "unknown",
        "commit_count": data.get("commits", 0), "additions": data.get("additions", 0),
        "deletions": data.get("deletions", 0), "changed_file_count": data.get("changed_files", 0),
        "raw_metadata": data,
    }


def analyze_pull_request(repo, number, client):
    coordinates = (repo.owner, repo.name, number)
    data = client.get_pull_request(*coordinates)
    base = data.get("base", {}).get("sha")
    head = data.get("head", {}).get("sha")
    if not base or not head:
        raise ReporaException("GitHub omitted the pull request revisions.", status_code=502)

    files = client.get_pr_files(*coordinates)
    collection_warnings = []
    def collect(label, fetch):
        try:
            return fetch(*coordinates)
        except GitHubApiException:
            collection_warnings.append(f"GitHub did not return {label}.")
            return []

    commits = collect("commits", client.get_pr_commits) if data.get("commits") else []
    reviews = collect("reviews", client.get_pr_reviews)
    review_comments = collect("review comments", client.get_pr_review_comments) if data.get("review_comments") else []
    latest = client.get_pull_request(*coordinates)
    if (latest.get("base", {}).get("sha"), latest.get("head", {}).get("sha")) != (base, head):
        raise ReporaException("The pull request changed during collection. Retry analysis.", status_code=409)

    service = RepositoryAnalysisService(client)
    analysis = None
    try:
        merge_base = client.get_merge_base(repo.owner, repo.name, base, head)
        if merge_base:
            analysis = service.get_or_run_analysis(repo, data["base"]["ref"], commit_sha=merge_base)
    except GitHubApiException as exc:
        if exc.status_code == 401:
            raise
        merge_base = None
    warnings = list(collection_warnings)
    if analysis:
        warnings.extend(analysis.quality.get("limitations", []))
    else:
        warnings.append("The merge-base index is unavailable. Import impact and test recommendations are unavailable.")
    unavailable = unsupported = missing_patches = sensitive = 0
    rows = []
    budget = 20
    deadline = monotonic() + 55
    targets = []
    head_repo = data.get("head", {}).get("repo") or {}
    head_owner = repo.owner
    head_name = repo.name
    if not head_repo.get("private") and head_repo.get("visibility") not in ("private", "internal"):
        head_owner = (head_repo.get("owner") or {}).get("login", repo.owner)
        head_name = head_repo.get("name", repo.name)

    for entry in files:
        path = entry["filename"]
        previous = entry.get("previous_filename")
        kind = {"removed": "deleted", "changed": "modified"}.get(entry["status"], entry["status"])
        patch = entry.get("patch") or ""
        additions, deletions = entry["additions"], entry["deletions"]
        excluded = is_secret_file(path) or bool(previous and is_secret_file(previous))
        generated = is_pattern_match(path, GENERATED_FILE_PATTERNS)
        status = "excluded" if excluded else "metadata_only"
        symbols = []
        if excluded:
            sensitive += 1
        else:
            if previous or kind != "added":
                targets.append(previous or path)
            else:
                targets.append(path)
            if not patch and kind == "modified" and additions == deletions == 0:
                missing_patches += 1
                status = "metadata_only"
            if additions or deletions:
                old_lines, new_lines = changed_lines(patch)
                if not patch or len(old_lines) != deletions or len(new_lines) != additions:
                    missing_patches += 1
                    status = "partial"
                elif merge_base and not generated and (previous or path).endswith(".py") and path.endswith(".py") and budget and monotonic() < deadline:
                    budget -= 1
                    try:
                        before = "" if kind == "added" else client.get_file_content(
                            repo.owner, repo.name, previous or path, ref=merge_base)
                        after = "" if kind == "deleted" else client.get_file_content(head_owner, head_name, path, ref=head)
                    except GitHubApiException:
                        before = after = None
                        budget = 0
                    if before is not None and after is not None and max(len(before), len(after)) <= 250000:
                        old = service.python_analyzer.analyze(before, previous or path)
                        new = service.python_analyzer.analyze(after, path)
                        if all(side["metadata"]["parser"] == "python_ast" for side in (old, new)):
                            symbols = compare_symbols(old["symbols"], new["symbols"], old_lines, new_lines)
                            status = "completed"
                    if status != "completed":
                        unavailable += 1
                        status = "partial"
                elif not generated:
                    unsupported += 1
        rows.append((ChangedFile(
            file_path=path, previous_path=previous, change_type=kind, additions=additions,
            deletions=deletions, is_generated=generated, is_test=is_pattern_match(path, TEST_FILE_PATTERNS),
            is_config=is_pattern_match(path, CONFIG_FILE_PATTERNS), analysis_status=status,
            patch=redact_secrets(patch)[:5000] if patch and not excluded else None,
        ), symbols))

    files_complete = len(files) == data.get("changed_files", len(files))
    if not files_complete:
        warnings.append(f"GitHub listed {len(files)} of {data['changed_files']} changed files.")
    if missing_patches:
        warnings.append(f"{missing_patches} changed files have missing or incomplete patches, including possible binary files.")
    if unavailable or unsupported:
        warnings.append(f"Symbol comparison unavailable for {unavailable + unsupported} files due to language, source availability, or the Python parse budget.")
    if sensitive:
        warnings.append(f"Excluded patch content for {sensitive} sensitive paths.")
    if len(commits) < data.get("commits", 0):
        warnings.append("GitHub returned only part of the commit list.")
    if len(review_comments) < data.get("review_comments", 0) or len(reviews) >= 200:
        warnings.append("Review context reached the collection limit or was incomplete.")

    names = [symbol["symbol_name"] for _, symbols in rows for symbol in symbols]
    impact = ImpactEngine.calculate_impact(analysis, targets, names) if analysis else {
        "categories": {"direct_impact": [
            {"identifier": target, "reason": "Changed path from GitHub PR metadata."} for target in targets
        ]},
        "counts": {"direct": len(targets)}, "graph": {"nodes": [], "edges": []},
        "suggested_tests": [], "limited": False, "depth": 2,
    }
    if impact["limited"]:
        warnings.append("Impact traversal reached the result limit.")
    risk = RiskEngine.assess_risk(
        [{"file_path": f.file_path, "is_test": f.is_test} for f, _ in rows],
        impact, impact["suggested_tests"], data.get("additions", 0), data.get("deletions", 0),
    )
    if warnings:
        risk["confidence"] = "low"
    if not rows:
        risk["risk_level"] = "unknown"
    risk["limitations"] = warnings
    snapshot = {
        "analysis_id": analysis.id if analysis else None, "base_sha": base, "head_sha": head, "merge_base_sha": merge_base,
        "completeness": "partial" if warnings else "complete", "limitations": warnings,
        "impact": impact, "suggested_tests": impact["suggested_tests"],
        "commits": [{"sha": commit.get("sha"), "subject": redact_secrets(
            commit.get("commit", {}).get("message", "").split("\n", 1)[0])[:300]} for commit in commits],
        "reviews": [{"state": review.get("state"), "url": review.get("html_url")} for review in reviews],
        "review_comments": [{"path": comment.get("path"), "url": comment.get("html_url")} for comment in review_comments],
        "labels": [label["name"] for label in data.get("labels", []) if isinstance(label, dict) and "name" in label],
        "related_items": related_references(data.get("body") or "", repo.github_url, repo.full_name),
    }

    with transaction.atomic():
        pr, _ = PullRequest.objects.update_or_create(
            repository=repo, github_pr_number=number,
            defaults={**pr_fields(data), "last_analyzed_date": timezone.now(), "analysis_snapshot": snapshot},
        )
        pr.changed_files.all().delete()
        for file, _ in rows:
            file.pull_request = pr
        ChangedFile.objects.bulk_create([file for file, _ in rows])
        ChangedSymbol.objects.bulk_create([
            ChangedSymbol(changed_file=file, **symbol) for file, symbols in rows for symbol in symbols
        ])
        RiskAssessment.objects.update_or_create(pull_request=pr, defaults={
            "risk_level": risk["risk_level"], "confidence": risk["confidence"],
            "signals": {**risk["signals"], "reasons": risk["reasons"]},
            "explanation": "\n".join(risk["reasons"]), "limitations": risk["disclaimer"],
        })
    return pr
