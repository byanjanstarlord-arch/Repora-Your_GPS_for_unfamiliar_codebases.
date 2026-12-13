"""
Repora Analysis Serializers (v0.2 Change Intelligence)
"""
from rest_framework import serializers
from apps.repositories.services import parse_and_validate_github_url
from core.exceptions import ReporaException
from .models import (
    RepositoryAnalysis,
    RepositoryFile,
    Symbol,
    Relationship,
    Issue,
    PullRequest,
    ChangedFile,
    ChangedSymbol,
    ImpactResult,
    SuggestedTest,
    RiskAssessment
)

class SymbolSerializer(serializers.ModelSerializer):
    class Meta:
        model = Symbol
        fields = ['id', 'name', 'symbol_type', 'line_start', 'line_end', 'signature', 'metadata']

class RepositoryFileSerializer(serializers.ModelSerializer):
    symbols = SymbolSerializer(many=True, read_only=True)

    class Meta:
        model = RepositoryFile
        fields = [
            'id', 'path', 'name', 'extension', 'language', 'size',
            'is_directory', 'is_entry_point', 'is_test_file', 'is_config_file',
            'github_url', 'symbols', 'metadata'
        ]

class RelationshipSerializer(serializers.ModelSerializer):
    class Meta:
        model = Relationship
        fields = ['id', 'source_file', 'target_file', 'relationship_type', 'confidence', 'evidence', 'is_inferred']

class RepositoryAnalysisSerializer(serializers.ModelSerializer):
    repository_name = serializers.CharField(source='repository.full_name', read_only=True)
    repository_url = serializers.CharField(source='repository.github_url', read_only=True)

    class Meta:
        model = RepositoryAnalysis
        fields = [
            'id', 'repository_name', 'repository_url', 'branch', 'status', 'tree_sha', 'commit_sha', 'quality',
            'started_at', 'completed_at', 'error_message',
            'file_count', 'folder_count', 'symbol_count', 'relationship_count',
            'analysis_version', 'detected_frameworks', 'detected_project_type',
            'package_manager', 'entry_points', 'language_distribution', 'start_here',
            'created_at'
        ]

class AnalyzeRequestSerializer(serializers.Serializer):
    owner = serializers.RegexField(r'^[A-Za-z0-9_.-]+\Z', max_length=100)
    repository = serializers.RegexField(r'^[A-Za-z0-9_.-]+\Z', max_length=100)
    branch = serializers.CharField(required=False, allow_null=True, max_length=100)
    force = serializers.BooleanField(required=False, default=False)
    ref_candidates = serializers.ListField(child=serializers.CharField(max_length=100), max_length=5,
                                           allow_empty=False, required=False)

    def validate(self, attrs):
        try:
            parse_and_validate_github_url(f"https://github.com/{attrs['owner']}/{attrs['repository']}")
        except ReporaException as exc:
            raise serializers.ValidationError(str(exc)) from exc
        return attrs


# --- v0.2 Serializers ---

class ChangedSymbolSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChangedSymbol
        fields = ['id', 'symbol_name', 'symbol_type', 'start_line', 'end_line', 'change_type', 'signature', 'previous_signature', 'line_side', 'confidence', 'evidence']

class ChangedFileSerializer(serializers.ModelSerializer):
    has_patch = serializers.SerializerMethodField()
    changed_symbols = ChangedSymbolSerializer(many=True, read_only=True)

    class Meta:
        model = ChangedFile
        fields = [
            'id', 'file_path', 'change_type', 'additions', 'deletions',
            'previous_path', 'is_generated', 'is_test', 'is_config',
            'analysis_status', 'changed_symbols', 'has_patch'
        ]

    def get_has_patch(self, instance):
        return bool(instance.patch) and instance.analysis_status != "excluded"


class RiskAssessmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = RiskAssessment
        fields = ['risk_level', 'risk_score', 'confidence', 'signals', 'explanation', 'limitations']

class SuggestedTestSerializer(serializers.ModelSerializer):
    class Meta:
        model = SuggestedTest
        fields = ['id', 'test_file', 'test_symbol', 'reason', 'confidence', 'match_type']

class ImpactResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = ImpactResult
        fields = ['id', 'target_type', 'target_identifier', 'impact_type', 'reason', 'confidence', 'evidence', 'risk_contribution']

class IssueSerializer(serializers.ModelSerializer):
    repository_name = serializers.CharField(source='repository.full_name', read_only=True)

    class Meta:
        model = Issue
        fields = [
            'id', 'repository_name', 'github_issue_number', 'title', 'body',
            'state', 'author', 'labels', 'created_date', 'updated_date',
            'last_analyzed_date'
        ]

class PullRequestSerializer(serializers.ModelSerializer):
    repository_name = serializers.CharField(source='repository.full_name', read_only=True)
    changed_files = ChangedFileSerializer(many=True, read_only=True)
    risk_assessment = RiskAssessmentSerializer(read_only=True)

    class Meta:
        model = PullRequest
        fields = [
            'id', 'repository_name', 'github_pr_number', 'title', 'body',
            'state', 'author', 'base_branch', 'head_branch', 'mergeable_status',
            'commit_count', 'additions', 'deletions', 'changed_file_count',
            'last_analyzed_date', 'changed_files', 'risk_assessment', 'analysis_snapshot'
        ]
