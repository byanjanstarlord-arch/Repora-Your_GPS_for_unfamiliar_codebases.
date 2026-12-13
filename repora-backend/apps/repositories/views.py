"""
Repora Repository Views
"""
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from core.exceptions import ReporaException
from .models import Repository
from .serializers import RepositorySerializer, ResolveRepositorySerializer
from .services import parse_and_validate_github_url, sync_repository_metadata

class HealthCheckView(APIView):
    def get(self, request):
        return Response({
            "status": "healthy",
            "service": "Repora Backend",
            "version": "0.3.0",
            "capabilities": [
                "github_resolution",
                "ast_code_analysis",
                "architecture_graph",
                "start_here_recommendation",
                "code_search",
                "ai_qa_evidence_grounded",
                "issue_intelligence",
                "pr_impact_analysis",
                "change_impact_explorer",
                "dependency_cycle_detection",
                "suggested_tests",
                "explainable_risk_assessment",
                "ai_change_planner"
            ]
        })

class ResolveRepositoryView(APIView):
    def post(self, request):
        serializer = ResolveRepositorySerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        raw_url = serializer.validated_data['url']
        try:
            resolved = parse_and_validate_github_url(raw_url)
            # Sync or retrieve metadata
            repo = sync_repository_metadata(resolved['owner'], resolved['repository'])
            repo_data = RepositorySerializer(repo).data
            return Response({
                **resolved,
                "repository_id": repo.id,
                "details": repo_data
            })
        except ReporaException as e:
            return Response({"error": str(e)}, status=e.status_code)

class RepositoryDetailView(APIView):
    def get(self, request, pk):
        repo = get_object_or_404(Repository, pk=pk, is_private=False)
        return Response(RepositorySerializer(repo).data)
