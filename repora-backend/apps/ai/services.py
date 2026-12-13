"""Evidence retrieval and provider execution for Ask Repora and change planning."""
import json
import logging
import re

from django.conf import settings

from apps.search.services import CodeSearchService
from core.exceptions import AIProviderException
from core.security import is_secret_file, redact_secrets, wrap_untrusted_content
from .prompts import SYSTEM_PROMPT, build_issue_plan_prompt, build_pr_impact_prompt
from .providers import DeterministicFallbackProvider, GeminiProvider, OpenRouterProvider
from .validators import validate_ai_response

logger = logging.getLogger(__name__)
PROVIDERS = {"openrouter": ("OPENROUTER_API_KEY", OpenRouterProvider),
             "gemini": ("GEMINI_API_KEY", GeminiProvider)}


class AIChatService:
    def __init__(self):
        self.search_service = CodeSearchService()
        self.providers = []
        for name in dict.fromkeys([settings.AI_PRIMARY_PROVIDER, settings.AI_FALLBACK_PROVIDER]):
            if name in PROVIDERS:
                setting, provider = PROVIDERS[name]
                if getattr(settings, setting, ""):
                    self.providers.append(provider())
        self.providers.append(DeterministicFallbackProvider())

    def _answer(self, analysis, prompt, scope, matches=()):
        context = {"evidence_files": list(scope), "matches": matches}
        if scope:
            for provider in self.providers:
                try:
                    raw = provider.generate_answer(SYSTEM_PROMPT, redact_secrets(prompt), context)
                    if not isinstance(raw, str) or not raw.strip() or len(raw) > 24000:
                        raise AIProviderException("Provider returned an invalid answer.")
                    answer, evidence, valid = validate_ai_response(analysis, raw, scope)
                    if valid:
                        return {
                            "answer": answer, "evidence": evidence, "is_verified": True,
                            "provider": provider.name, "analysis_id": analysis.id,
                            "limitations": [
                                "Validation checks citation paths and line ranges. Review the evidence for each claim.",
                                *analysis.quality.get("limitations", []),
                            ],
                        }
                    logger.info("AI provider %s did not return supported citations.", provider.name)
                except AIProviderException as exc:
                    logger.info("AI provider %s failed: %s", provider.name, exc)
        return {
            "answer": "The indexed repository evidence is insufficient to answer this question.",
            "evidence": [], "is_verified": False, "provider": "deterministic_fallback",
            "analysis_id": analysis.id, "limitations": analysis.quality.get("limitations", []),
        }

    def answer_question(self, analysis, question, conversation=None, resource=None):
        query = question
        if re.search(r"\b(it|that|those|these|there|this|they)\b", question, re.I):
            prior = [turn["content"] for turn in (conversation or []) if turn["role"] == "user"]
            if prior:
                query = f"{question} {prior[-1][:240]}"
        matches = self.search_service.search(analysis, query)[:8]
        overview = bool(re.search(r"\b(overview|architecture|structure|entry point|read first|start)\b", question, re.I)
                        or question.lower().strip("? ") == "how does this project work")
        if overview:
            for entry in analysis.start_here[:5]:
                if not is_secret_file(entry["file"]):
                    matches.append({"file": entry["file"], "reason": entry["reason"]})
        if resource:
            for item in resource.get("related_files", [])[:5]:
                matches.append({"file": item["file"], "reason": "Issue candidate from indexed matching."})
            for item in resource.get("impact", {}).get("categories", {}).get("direct_impact", [])[:5]:
                matches.append({"file": item["identifier"], "reason": "Pull request change target."})

        paths = {row["file"] for row in matches if not is_secret_file(row["file"])}
        files = {file.path: file for file in analysis.files.filter(path__in=paths)}
        scope = {path: [] for path in dict.fromkeys(row["file"] for row in matches) if path in files}
        excerpts = []
        for match in matches[:12]:
            path = match["file"]
            if path not in scope:
                continue
            start, end = match.get("line_start"), match.get("line_end")
            if start and end:
                scope[path].append((start, end))
            lines = files[path].indexed_text.splitlines()
            if lines and len(excerpts) < 4:
                first = max(1, (start or 1) - 3)
                last = min(len(lines), first + 25)
                if first <= last:
                    scope[path].append((first, last))
                    excerpts.append({"path": path, "lines": [
                        [number, lines[number - 1][:300]] for number in range(first, last + 1)
                    ]})

        relationships = list(analysis.relationships.filter(source_file__in=scope, target_file__in=scope)
                             .values("source_file", "target_file", "relationship_type", "evidence", "is_inferred")[:20])
        evidence = {"repository": analysis.repository.full_name, "commit": analysis.commit_sha,
                    "frameworks": analysis.detected_frameworks, "matches": [row for row in matches if row["file"] in scope],
                    "excerpts": excerpts, "relationships": relationships}
        if resource:
            evidence["change_context"] = {key: resource[key] for key in
                                          ("title", "number", "context", "completeness") if key in resource}
        prompt = "\n".join([
            wrap_untrusted_content("repository_evidence", json.dumps(evidence, ensure_ascii=False)),
            wrap_untrusted_content("prior_conversation", json.dumps(conversation or [], ensure_ascii=False)),
            wrap_untrusted_content("user_question", question),
        ])
        result = self._answer(analysis, prompt, scope, evidence["matches"])
        result["question"] = question
        return result

    def plan_issue(self, analysis, issue_data, related_files, suggested_tests):
        scope = {item["file"]: [] for item in related_files[:8] if not is_secret_file(item["file"])}
        scope.update({item["test_file"]: [] for item in suggested_tests[:5] if not is_secret_file(item["test_file"])})
        prompt = build_issue_plan_prompt(analysis.repository.full_name, issue_data, related_files, suggested_tests)
        matches = [{"file": item["file"], "reason": ". ".join(item.get("reasons", [])[:2])}
                   for item in related_files[:5] if item["file"] in scope]
        matches.extend({"file": test["test_file"], "reason": "Suggested test. " + test["reason"]}
                       for test in suggested_tests[:2] if test["test_file"] in scope)
        result = self._answer(analysis, prompt, scope, matches)
        result["issue_number"] = issue_data["github_issue_number"]
        result["plan"] = result.pop("answer")
        return result

    def summarize_pr_impact(self, analysis, pr_data, changed_files, impact_data, risk_data):
        paths = [file["file_path"] for file in changed_files[:20]]
        paths.extend(item["identifier"] for item in impact_data.get("categories", {}).get("dependency_impact", [])[:8])
        scope = {path: [] for path in paths if not is_secret_file(path)}
        prompt = build_pr_impact_prompt(analysis.repository.full_name, pr_data, changed_files, impact_data, risk_data)
        matches = [{"file": file["file_path"], "reason": f"GitHub reports this file as {file['change_type']}."}
                   for file in changed_files[:5] if file["file_path"] in scope]
        result = self._answer(analysis, prompt, scope, matches)
        result["pr_number"] = pr_data["github_pr_number"]
        result["summary"] = result.pop("answer")
        return result
