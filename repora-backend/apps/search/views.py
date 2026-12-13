"""
Repora Search Views
"""
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import serializers, status
from django.shortcuts import get_object_or_404
from apps.analysis.models import RepositoryAnalysis
from .services import CodeSearchService

class SearchFiltersSerializer(serializers.Serializer):
    language = serializers.CharField(required=False, max_length=100)
    directory = serializers.CharField(required=False, max_length=1024)
    extension = serializers.CharField(required=False, max_length=50)
    type = serializers.CharField(required=False, max_length=100)
    match_type = serializers.CharField(required=False, max_length=100)
    is_test_file = serializers.BooleanField(required=False)
    is_config_file = serializers.BooleanField(required=False)


class CodeSearchView(APIView):
    def post(self, request, pk):
        analysis = get_object_or_404(RepositoryAnalysis, pk=pk, status="completed", repository__is_private=False)
        query = request.data.get('query', '')
        filters = request.data.get('filters', {})

        if not isinstance(query, str) or not query.strip() or len(query) > 500:
            return Response({"error": "Enter a search query of 1 to 500 characters."}, status=status.HTTP_400_BAD_REQUEST)
        serializer = SearchFiltersSerializer(data=filters)
        serializer.is_valid(raise_exception=True)
        service = CodeSearchService()
        results = service.search(analysis, query, serializer.validated_data)

        return Response({
            "query": query,
            "count": len(results),
            "results": results
        })
