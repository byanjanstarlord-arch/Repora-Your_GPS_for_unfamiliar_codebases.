"""
Repora Repository Serializers
"""
from rest_framework import serializers
from .models import Repository

class RepositorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Repository
        fields = [
            'id',
            'owner',
            'name',
            'full_name',
            'github_url',
            'default_branch',
            'description',
            'stars',
            'forks',
            'open_issues',
            'primary_language',
            'license',
            'is_private',
            'is_archived',
            'last_synced_at',
            'created_at',
            'updated_at'
        ]

class ResolveRepositorySerializer(serializers.Serializer):
    url = serializers.CharField(required=True)
