"""
Repora Analysis Views (v0.2 Change Intelligence)
"""
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from core.exceptions import GitHubApiException, ReporaException
from core.github_client import GitHubClient
from core.security import is_secret_file, redact_secrets
from apps.repositories.models import Repository
from apps.repositories.services import require_public_repository, sync_repository_metadata
from .models import (
    RepositoryAnalysis,
    RepositoryFile,
    Symbol,
    Issue,
    PullRequest,
    ChangedSymbol,
    ChangedFile,
)
from .serializers import (
    RepositoryAnalysisSerializer,
    RepositoryFileSerializer,
    AnalyzeRequestSerializer,
    IssueSerializer,
    PullRequestSerializer,
    ChangedFileSerializer,
    ChangedSymbolSerializer,
    RiskAssessmentSerializer
)
from .services import RepositoryAnalysisService
from .graph import build_architecture_graph
from .pr_service import analyze_pull_request, pr_fields
from .issue_engine import IssueAnalysisEngine, issue_context, related_references
from .dependency_engine import DependencyEngine
from .test_engine import TestEngine
from .impact_engine import ImpactEngine

# --- Existing v0.1 Analysis Views ---

class AnalyzeRepositoryView(APIView):
    def post(self, request):
        serializer = AnalyzeRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        owner = serializer.validated_data['owner']
        repo_name = serializer.validated_data['repository']
        branch = serializer.validated_data.get('branch')

        try:
            repo = sync_repository_metadata(owner, repo_name)
            service = RepositoryAnalysisService(GitHubClient())
            analysis = service.get_or_run_analysis(
                repo, branch, force=serializer.validated_data["force"],
                ref_candidates=serializer.validated_data.get("ref_candidates"),
            )

            return Response({
                "analysis_id": analysis.id,
                "repository_id": repo.id,
                "status": analysis.status,
                "summary": RepositoryAnalysisSerializer(analysis).data
            })
        except ReporaException as e:
            return Response({"error": str(e)}, status=e.status_code)


class AnalysisOverviewView(APIView):
    def get(self, request, pk):
        analysis = get_object_or_404(RepositoryAnalysis, pk=pk, status='completed', repository__is_private=False)
        repo = analysis.repository

        return Response({
            "repository": {
                "id": repo.id,
                "owner": repo.owner,
                "name": repo.name,
                "full_name": repo.full_name,
                "description": repo.description,
                "github_url": repo.github_url,
                "default_branch": repo.default_branch,
                "license": repo.license,
                "created_at": repo.created_at,
                "updated_at": repo.updated_at,
                "is_private": repo.is_private,
                "is_archived": repo.is_archived,
                "statistics": {
                    "stars": repo.stars,
                    "forks": repo.forks,
                    "open_issues": repo.open_issues,
                    "files_analyzed": analysis.file_count,
                    "folders_analyzed": analysis.folder_count,
                    "symbols_detected": analysis.symbol_count,
                    "relationships_detected": analysis.relationship_count
                }
            },
            "technical": {
                "primary_language": repo.primary_language,
                "language_distribution": analysis.language_distribution,
                "detected_frameworks": analysis.detected_frameworks,
                "detected_project_type": analysis.detected_project_type,
                "package_manager": analysis.package_manager,
                "entry_points": analysis.entry_points
            },
            "status": analysis.status,
            "analysis_id": analysis.id,
            "branch": analysis.branch,
            "commit_sha": analysis.commit_sha,
            "analysis_version": analysis.analysis_version,
            "quality": analysis.quality or {
                "completeness": "unknown",
                "limitations": ["This snapshot predates coverage reporting. Refresh to build a commit-pinned index."],
            },
        })


class AnalysisStatusView(APIView):
    def get(self, request, pk):
        analysis = get_object_or_404(RepositoryAnalysis, pk=pk, status="completed", repository__is_private=False)
        repo = analysis.repository
        client = GitHubClient()
        require_public_repository(client.get_repository(repo.owner, repo.name), repo.owner, repo.name)
        latest = client.get_commit(repo.owner, repo.name, analysis.branch).get("sha")
        if not latest:
            raise GitHubApiException("GitHub did not return the latest commit.")
        return Response({
            "analysis_id": analysis.id, "branch": analysis.branch,
            "commit_sha": analysis.commit_sha, "latest_commit_sha": latest,
            "state": "stale" if latest != analysis.commit_sha else
                     "partial" if analysis.quality.get("completeness") == "partial" else "ready",
        })


class AnalysisTreeView(APIView):
    def get(self, request, pk):
        analysis = get_object_or_404(RepositoryAnalysis, pk=pk, status='completed', repository__is_private=False)
        files = analysis.files.defer('indexed_text').annotate(symbol_count=Count('symbols'))

        root_tree = {"name": analysis.repository.name, "type": "directory", "path": "", "children": []}

        def insert_into_tree(root, parts, file_obj):
            current = root
            for i, part in enumerate(parts[:-1]):
                subpath = "/".join(parts[:i + 1])
                found = next((child for child in current["children"] if child["name"] == part and child["type"] == "directory"), None)
                if not found:
                    found = {"name": part, "type": "directory", "path": subpath, "children": []}
                    current["children"].append(found)
                current = found

            filename = parts[-1]
            current["children"].append({
                "id": file_obj.id,
                "name": filename,
                "type": "file",
                "path": file_obj.path,
                "language": file_obj.language,
                "size": file_obj.size,
                "is_entry_point": file_obj.is_entry_point,
                "is_test_file": file_obj.is_test_file,
                "is_config_file": file_obj.is_config_file,
                "symbols_count": file_obj.symbol_count,
                "github_url": file_obj.github_url
            })

        for f in files:
            if is_secret_file(f.path):
                continue
            parts = f.path.split('/')
            insert_into_tree(root_tree, parts, f)

        return Response({
            "analysis_id": analysis.id,
            "file_count": len(files),
            "tree": root_tree
        })


class AnalysisArchitectureView(APIView):
    def get(self, request, pk):
        analysis = get_object_or_404(RepositoryAnalysis, pk=pk, status='completed', repository__is_private=False)
        files = list(analysis.files.all().values(
            'path', 'name', 'language', 'is_entry_point', 'is_test_file', 'is_config_file', 'github_url'
        ))
        symbols_count_map = {}
        for sym in Symbol.objects.filter(file__analysis=analysis).values('file__path'):
            p = sym['file__path']
            symbols_count_map[p] = symbols_count_map.get(p, 0) + 1

        for f in files:
            f['symbols_count'] = symbols_count_map.get(f['path'], 0)

        files = [file for file in files if not is_secret_file(file["path"])]
        relationships = list(analysis.relationships.all().values(
            'source_file', 'target_file', 'relationship_type', 'confidence', 'evidence', 'is_inferred'
        ))

        graph_data = build_architecture_graph(files, relationships)
        return Response({
            "analysis_id": analysis.id,
            "project_type": analysis.detected_project_type,
            "frameworks": analysis.detected_frameworks,
            "graph": graph_data
        })


class AnalysisStartHereView(APIView):
    def get(self, request, pk):
        analysis = get_object_or_404(RepositoryAnalysis, pk=pk, status='completed', repository__is_private=False)
        return Response({
            "analysis_id": analysis.id,
            "project_type": analysis.detected_project_type,
            "recommendations": analysis.start_here
        })


class FileDetailView(APIView):
    def get(self, request, pk, file_path):
        analysis = get_object_or_404(RepositoryAnalysis, pk=pk, status='completed', repository__is_private=False)
        file_obj = get_object_or_404(RepositoryFile, analysis=analysis, path=file_path)
        if is_secret_file(file_obj.path):
            raise Http404()
        relationships = analysis.relationships.filter(
            Q(source_file=file_path) | Q(target_file=file_path),
            relationship_type__in=("imports", "dynamic_imports"),
        ).values("source_file", "target_file", "relationship_type", "confidence", "evidence", "is_inferred")[:100]
        symbols = list(file_obj.symbols.values_list("name", flat=True)[:100])
        return Response({
            **RepositoryFileSerializer(file_obj).data,
            "analysis_id": analysis.id, "commit_sha": analysis.commit_sha,
            "relationships": [edge for edge in relationships if not is_secret_file(edge["source_file"])
                              and not is_secret_file(edge["target_file"])],
            "suggested_tests": TestEngine.find_suggested_tests(analysis, [file_path], symbols),
        })


# --- Repora v0.2 New Views: Dependencies & Cycles ---

class AnalysisDependenciesView(APIView):
    def get(self, request, pk):
        analysis = get_object_or_404(RepositoryAnalysis, pk=pk, status='completed', repository__is_private=False)
        deps_data = DependencyEngine.analyze_dependencies(analysis)
        return Response({
            "analysis_id": analysis.id,
            "repository": analysis.repository.full_name,
            **deps_data
        })


class AnalysisImpactView(APIView):
    def get(self, request, pk):
        analysis = get_object_or_404(RepositoryAnalysis, pk=pk, status='completed', repository__is_private=False)
        file_path = request.query_params.get('file')
        try:
            depth = int(request.query_params.get('depth', 2))
        except ValueError:
            depth = 0
        if not 1 <= depth <= 4:
            return Response({"error": "Depth must be between 1 and 4."}, status=400)
        if file_path and (is_secret_file(file_path) or not analysis.files.filter(path=file_path).exists()):
            return Response({"error": "File is outside this analysis snapshot."}, status=404)
        target_files = [file_path] if file_path else [f.path for f in analysis.files.filter(is_entry_point=True)[:5]]
        impact_data = ImpactEngine.calculate_impact(analysis, target_files, depth=depth)
        return Response({
            "analysis_id": analysis.id,
            "target_files": target_files,
            "impact": impact_data
        })


# --- Repora v0.2 Issue Intelligence Views ---

def latest_analysis(repo):
    analysis = repo.analyses.filter(branch=repo.default_branch, status="completed").first()
    if analysis is None:
        raise Http404("Analyze this repository first.")
    return analysis


class IssueDetailView(APIView):
    def get(self, request, repo_id, issue_number):
        repo = get_object_or_404(Repository, pk=repo_id, is_private=False)
        client = GitHubClient()
        require_public_repository(client.get_repository(repo.owner, repo.name), repo.owner, repo.name)
        issue_data = client.get_issue(repo.owner, repo.name, issue_number)

        issue_obj, _ = Issue.objects.get_or_create(
            repository=repo,
            github_issue_number=issue_number,
            defaults={
                "title": issue_data.get("title", ""),
                "body": issue_data.get("body", "") or "",
                "state": issue_data.get("state", "open"),
                "author": (issue_data.get("user") or {}).get("login", ""),
                "labels": [lbl["name"] for lbl in issue_data.get("labels", []) if isinstance(lbl, dict)],
                "raw_metadata": issue_data
            }
        )
        return Response(IssueSerializer(issue_obj).data)


class IssueAnalyzeView(APIView):
    def post(self, request, repo_id, issue_number):
        repo = get_object_or_404(Repository, pk=repo_id, is_private=False)
        client = GitHubClient()
        require_public_repository(client.get_repository(repo.owner, repo.name), repo.owner, repo.name)
        issue_data = client.get_issue(repo.owner, repo.name, issue_number)
        analysis = RepositoryAnalysisService(client).get_or_run_analysis(repo, repo.default_branch)
        limitations = list(analysis.quality.get("limitations", []))
        try:
            comments_data = client.get_issue_comments(repo.owner, repo.name, issue_number) if issue_data.get("comments") else []
        except GitHubApiException:
            comments_data = []
        if len(comments_data) < issue_data.get("comments", 0):
            limitations.append("GitHub issue comment collection was incomplete.")
        comment_texts = [(c.get("body") or "")[:4000] for c in comments_data if isinstance(c, dict)]

        fields = {
            "title": issue_data.get("title", ""),
            "body": issue_data.get("body") or "",
            "state": issue_data.get("state", "open"),
            "author": (issue_data.get("user") or {}).get("login", ""),
            "labels": [label["name"] for label in issue_data.get("labels", []) if isinstance(label, dict) and "name" in label],
            "raw_metadata": issue_data,
        }

        # 1. Rank related files using multi-signal engine
        ranked_files = IssueAnalysisEngine.rank_related_files(
            analysis,
            fields["title"],
            fields["body"],
            comment_texts
        )

        # 2. Match related tests
        candidate_paths = [rf["file"] for rf in ranked_files]
        candidate_symbols = []
        for rf in ranked_files:
            candidate_symbols.extend([s["name"] for s in rf.get("matched_symbols", [])])

        suggested_tests = TestEngine.find_suggested_tests(analysis, candidate_paths, candidate_symbols)

        # Determine overall issue confidence
        overall_confidence = "Low"
        if any(rf["confidence"] == "High" for rf in ranked_files):
            overall_confidence = "High"
        elif any(rf["confidence"] == "Medium" for rf in ranked_files):
            overall_confidence = "Medium"
        elif not ranked_files:
            overall_confidence = "Insufficient evidence"

        source = "\n".join([fields["title"], fields["body"], *comment_texts])
        snapshot = {
            "analysis_id": analysis.id,
            "commit_sha": analysis.commit_sha,
            "completeness": "partial" if limitations else "complete",
            "limitations": limitations,
            "comments_analyzed": len(comment_texts),
            "context": issue_context(fields["body"]),
            "entities": IssueAnalysisEngine.extract_technical_entities(source[:50000]),
            "related_items": related_references(source[:50000], repo.github_url, repo.full_name),
            "related_files": ranked_files,
            "suggested_tests": suggested_tests,
        }
        issue_obj, _ = Issue.objects.update_or_create(
            repository=repo, github_issue_number=issue_number,
            defaults={**fields, "analysis_snapshot": snapshot, "last_analyzed_date": timezone.now()},
        )
        return Response({
            "issue": IssueSerializer(issue_obj).data,
            "analysis_id": analysis.id,
            "quality": {key: snapshot[key] for key in ("completeness", "limitations", "commit_sha")},
            "context": snapshot["context"],
            "entities": snapshot["entities"],
            "comments_analyzed": len(comment_texts),
            "overall_confidence": overall_confidence,
            "related_files": ranked_files,
            "suggested_tests": suggested_tests,
            "related_items": snapshot["related_items"]
        })


class IssueRelatedFilesView(APIView):
    def get(self, request, repo_id, issue_number):
        repo = get_object_or_404(Repository, pk=repo_id, is_private=False)
        issue_obj = get_object_or_404(Issue, repository=repo, github_issue_number=issue_number)
        snapshot = issue_obj.analysis_snapshot
        if snapshot.get("analysis_id"):
            return Response({"issue_number": issue_number, "related_files": snapshot["related_files"],
                             "analysis_id": snapshot["analysis_id"], "commit_sha": snapshot["commit_sha"]})
        analysis = latest_analysis(repo)
        ranked = IssueAnalysisEngine.rank_related_files(analysis, issue_obj.title, issue_obj.body)
        return Response({"issue_number": issue_number, "related_files": ranked})


class IssueRelatedTestsView(APIView):
    def get(self, request, repo_id, issue_number):
        repo = get_object_or_404(Repository, pk=repo_id, is_private=False)
        issue_obj = get_object_or_404(Issue, repository=repo, github_issue_number=issue_number)
        snapshot = issue_obj.analysis_snapshot
        if snapshot.get("analysis_id"):
            return Response({"issue_number": issue_number, "suggested_tests": snapshot["suggested_tests"],
                             "analysis_id": snapshot["analysis_id"], "commit_sha": snapshot["commit_sha"]})
        analysis = latest_analysis(repo)
        ranked = IssueAnalysisEngine.rank_related_files(analysis, issue_obj.title, issue_obj.body)
        suggested = TestEngine.find_suggested_tests(analysis, [rf["file"] for rf in ranked])
        return Response({"issue_number": issue_number, "suggested_tests": suggested})


# --- Repora v0.2 Pull Request Impact Views ---

class PullRequestDetailView(APIView):
    def get(self, request, repo_id, pr_number):
        repo = get_object_or_404(Repository, pk=repo_id, is_private=False)
        client = GitHubClient()
        require_public_repository(client.get_repository(repo.owner, repo.name), repo.owner, repo.name)
        data = client.get_pull_request(repo.owner, repo.name, pr_number)
        pr, _ = PullRequest.objects.get_or_create(
            repository=repo, github_pr_number=pr_number, defaults=pr_fields(data),
        )
        result = PullRequestSerializer(pr).data
        snapshot = pr.analysis_snapshot
        result["stale"] = bool(snapshot) and (
            snapshot.get("head_sha") != data.get("head", {}).get("sha")
            or snapshot.get("base_sha") != data.get("base", {}).get("sha")
        )
        return Response(result)


class PullRequestAnalyzeView(APIView):
    def post(self, request, repo_id, pr_number):
        repo = get_object_or_404(Repository, pk=repo_id, is_private=False)
        client = GitHubClient()
        require_public_repository(client.get_repository(repo.owner, repo.name), repo.owner, repo.name)
        pr = analyze_pull_request(repo, pr_number, client)
        with transaction.atomic():
            pr = PullRequest.objects.select_for_update().prefetch_related("changed_files__changed_symbols").get(pk=pr.pk)
            impact = pr.analysis_snapshot["impact"]
            risk = pr.risk_assessment
            result = PullRequestSerializer(pr).data
        return Response({
            "pull_request": result,
            "analysis_id": pr.analysis_snapshot["analysis_id"],
            "quality": {key: pr.analysis_snapshot[key] for key in ("completeness", "limitations", "head_sha", "merge_base_sha")},
            "changed_files_count": len(result["changed_files"]),
            "changed_symbols_count": sum(len(file["changed_symbols"]) for file in result["changed_files"]),
            "risk_assessment": {
                "risk_level": risk.risk_level, "confidence": risk.confidence,
                "signals": risk.signals, "reasons": risk.signals["reasons"],
                "disclaimer": risk.limitations,
            },
            "impact": impact,
            "suggested_tests": pr.analysis_snapshot["suggested_tests"],
        })


class PullRequestChangedFilesView(APIView):
    def get(self, request, repo_id, pr_number):
        pr = get_object_or_404(PullRequest, repository_id=repo_id, repository__is_private=False, github_pr_number=pr_number)
        files = pr.changed_files.prefetch_related('changed_symbols')
        return Response(ChangedFileSerializer(files, many=True).data)


class PullRequestFilePatchView(APIView):
    def get(self, request, repo_id, pr_number, file_id):
        file = get_object_or_404(
            ChangedFile, pk=file_id, pull_request__repository_id=repo_id,
            pull_request__repository__is_private=False, pull_request__github_pr_number=pr_number,
        )
        if not file.patch or file.analysis_status == "excluded" or is_secret_file(file.file_path) or (
            file.previous_path and is_secret_file(file.previous_path)
        ):
            raise Http404("Patch preview is unavailable.")
        return Response({"patch": redact_secrets(file.patch), "preview": True})


class PullRequestChangedSymbolsView(APIView):
    def get(self, request, repo_id, pr_number):
        pr = get_object_or_404(PullRequest, repository_id=repo_id, repository__is_private=False, github_pr_number=pr_number)
        symbols = ChangedSymbol.objects.filter(changed_file__pull_request=pr)
        return Response(ChangedSymbolSerializer(symbols, many=True).data)


class PullRequestImpactView(APIView):
    def get(self, request, repo_id, pr_number):
        pr = get_object_or_404(PullRequest, repository_id=repo_id, repository__is_private=False, github_pr_number=pr_number)
        if "impact" in pr.analysis_snapshot:
            return Response(pr.analysis_snapshot["impact"])
        analysis = latest_analysis(pr.repository)
        changed_paths = list(pr.changed_files.values_list('file_path', flat=True))
        impact_data = ImpactEngine.calculate_impact(analysis, changed_paths)
        return Response(impact_data)


class PullRequestRiskView(APIView):
    def get(self, request, repo_id, pr_number):
        pr = get_object_or_404(PullRequest, repository_id=repo_id, repository__is_private=False, github_pr_number=pr_number)
        risk = getattr(pr, 'risk_assessment', None)
        if not risk:
            return Response({"error": "PR has not been analyzed yet."}, status=status.HTTP_404_NOT_FOUND)
        return Response(RiskAssessmentSerializer(risk).data)


class PullRequestTestsView(APIView):
    def get(self, request, repo_id, pr_number):
        pr = get_object_or_404(PullRequest, repository_id=repo_id, repository__is_private=False, github_pr_number=pr_number)
        if "suggested_tests" in pr.analysis_snapshot:
            return Response({"pr_number": pr_number, "suggested_tests": pr.analysis_snapshot["suggested_tests"]})
        analysis = latest_analysis(pr.repository)
        changed_paths = list(pr.changed_files.values_list('file_path', flat=True))
        suggested = TestEngine.find_suggested_tests(analysis, changed_paths)
        return Response({"pr_number": pr_number, "suggested_tests": suggested})

