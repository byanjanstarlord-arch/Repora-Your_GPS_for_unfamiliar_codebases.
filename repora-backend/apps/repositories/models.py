"""
Repora Repository Model
"""
from django.db import models

class Repository(models.Model):
    owner = models.CharField(max_length=255, db_index=True)
    name = models.CharField(max_length=255, db_index=True)
    full_name = models.CharField(max_length=512, unique=True, db_index=True)
    github_url = models.URLField(max_length=1024)
    default_branch = models.CharField(max_length=100, default='main')
    description = models.TextField(blank=True, null=True)
    stars = models.IntegerField(default=0)
    forks = models.IntegerField(default=0)
    open_issues = models.IntegerField(default=0)
    primary_language = models.CharField(max_length=100, blank=True, null=True)
    license = models.CharField(max_length=100, blank=True, null=True)
    is_private = models.BooleanField(default=False)
    is_archived = models.BooleanField(default=False)
    last_synced_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'Repositories'
        ordering = ['-updated_at']

    def __str__(self):
        return self.full_name
