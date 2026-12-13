"""
Repora Analysis Models (v0.2 Change Intelligence)
"""
from django.db import models
from apps.repositories.models import Repository

class RepositoryAnalysis(models.Model):
    STATUS_CHOICES = [
        ('queued', 'Queued'),
        ('fetching', 'Fetching'),
        ('scanning', 'Scanning'),
        ('parsing', 'Parsing'),
        ('indexing', 'Indexing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]

    repository = models.ForeignKey(Repository, on_delete=models.CASCADE, related_name='analyses')
    branch = models.CharField(max_length=100, default='main')
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='queued')
    commit_sha = models.CharField(max_length=64, null=True, blank=True)
    quality = models.JSONField(default=dict)
    tree_sha = models.CharField(max_length=64, blank=True, null=True)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(blank=True, null=True)
    error_message = models.TextField(blank=True, null=True)
    
    file_count = models.IntegerField(default=0)
    folder_count = models.IntegerField(default=0)
    symbol_count = models.IntegerField(default=0)
    relationship_count = models.IntegerField(default=0)
    analysis_version = models.CharField(max_length=20, default="0.2.0")

    detected_frameworks = models.JSONField(default=list)
    detected_project_type = models.CharField(max_length=255, blank=True, null=True)
    package_manager = models.CharField(max_length=100, blank=True, null=True)
    entry_points = models.JSONField(default=list)
    language_distribution = models.JSONField(default=dict)
    start_here = models.JSONField(default=list)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['repository', 'branch', 'commit_sha', 'analysis_version'],
                name='unique_repository_analysis_snapshot',
            )
        ]
        verbose_name_plural = 'Repository Analyses'
        ordering = ['-created_at']

    def __str__(self):
        return f"Analysis of {self.repository.full_name} ({self.status})"


class RepositoryFile(models.Model):
    analysis = models.ForeignKey(RepositoryAnalysis, on_delete=models.CASCADE, related_name='files')
    path = models.CharField(max_length=1024, db_index=True)
    name = models.CharField(max_length=255)
    extension = models.CharField(max_length=50, blank=True)
    language = models.CharField(max_length=100, blank=True)
    size = models.IntegerField(default=0)
    is_directory = models.BooleanField(default=False)
    is_entry_point = models.BooleanField(default=False)
    is_test_file = models.BooleanField(default=False)
    is_config_file = models.BooleanField(default=False)
    metadata = models.JSONField(default=dict)
    indexed_text = models.TextField(blank=True, default="")
    content_hash = models.CharField(max_length=64, blank=True)
    github_url = models.URLField(max_length=1024)

    class Meta:
        ordering = ['path']

    def __str__(self):
        return self.path


class Symbol(models.Model):
    file = models.ForeignKey(RepositoryFile, on_delete=models.CASCADE, related_name='symbols')
    name = models.CharField(max_length=255, db_index=True)
    symbol_type = models.CharField(max_length=100)  # function, class, method, route, model, component
    line_start = models.IntegerField(default=1)
    line_end = models.IntegerField(default=1)
    signature = models.TextField(blank=True, null=True)
    metadata = models.JSONField(default=dict)

    class Meta:
        ordering = ['file', 'line_start']

    def __str__(self):
        return f"{self.name} ({self.symbol_type}) in {self.file.path}"


class Relationship(models.Model):
    analysis = models.ForeignKey(RepositoryAnalysis, on_delete=models.CASCADE, related_name='relationships')
    source_file = models.CharField(max_length=1024, db_index=True)
    target_file = models.CharField(max_length=1024, db_index=True)
    relationship_type = models.CharField(max_length=100)  # imports, calls, inherits, defines_route, uses_model, configures, tests
    confidence = models.FloatField(default=1.0)
    evidence = models.TextField(blank=True)
    is_inferred = models.BooleanField(default=False)

    class Meta:
        ordering = ['source_file', 'target_file']

    def __str__(self):
        return f"{self.source_file} -> {self.target_file} ({self.relationship_type})"


# --- Repora v0.2 Models ---

class Issue(models.Model):
    repository = models.ForeignKey(Repository, on_delete=models.CASCADE, related_name='issues')
    github_issue_number = models.IntegerField(db_index=True)
    title = models.CharField(max_length=512)
    body = models.TextField(blank=True, default='')
    state = models.CharField(max_length=50, default='open')
    author = models.CharField(max_length=255, blank=True, default='')
    labels = models.JSONField(default=list)
    created_date = models.DateTimeField(blank=True, null=True)
    updated_date = models.DateTimeField(blank=True, null=True)
    analysis_snapshot = models.JSONField(default=dict)
    raw_metadata = models.JSONField(default=dict)
    last_analyzed_date = models.DateTimeField(blank=True, null=True)

    class Meta:
        unique_together = ('repository', 'github_issue_number')
        ordering = ['-github_issue_number']

    def __str__(self):
        return f"Issue #{self.github_issue_number}: {self.title}"


class PullRequest(models.Model):
    repository = models.ForeignKey(Repository, on_delete=models.CASCADE, related_name='pull_requests')
    github_pr_number = models.IntegerField(db_index=True)
    title = models.CharField(max_length=512)
    body = models.TextField(blank=True, default='')
    state = models.CharField(max_length=50, default='open')
    author = models.CharField(max_length=255, blank=True, default='')
    base_branch = models.CharField(max_length=100, default='main')
    head_branch = models.CharField(max_length=100, default='')
    mergeable_status = models.CharField(max_length=50, blank=True, default='unknown')
    commit_count = models.IntegerField(default=0)
    additions = models.IntegerField(default=0)
    deletions = models.IntegerField(default=0)
    changed_file_count = models.IntegerField(default=0)
    analysis_snapshot = models.JSONField(default=dict)
    raw_metadata = models.JSONField(default=dict)
    last_analyzed_date = models.DateTimeField(blank=True, null=True)

    class Meta:
        unique_together = ('repository', 'github_pr_number')
        ordering = ['-github_pr_number']

    def __str__(self):
        return f"PR #{self.github_pr_number}: {self.title}"


class ChangedFile(models.Model):
    pull_request = models.ForeignKey(PullRequest, on_delete=models.CASCADE, related_name='changed_files')
    file_path = models.CharField(max_length=1024, db_index=True)
    change_type = models.CharField(max_length=50, default='modified')  # added, modified, deleted, renamed
    additions = models.IntegerField(default=0)
    deletions = models.IntegerField(default=0)
    previous_path = models.CharField(max_length=1024, blank=True, null=True)
    patch = models.TextField(blank=True, null=True)
    is_generated = models.BooleanField(default=False)
    is_test = models.BooleanField(default=False)
    is_config = models.BooleanField(default=False)
    analysis_status = models.CharField(max_length=50, default='pending')

    class Meta:
        ordering = ['file_path']

    def __str__(self):
        return f"{self.change_type.upper()}: {self.file_path}"


class ChangedSymbol(models.Model):
    changed_file = models.ForeignKey(ChangedFile, on_delete=models.CASCADE, related_name='changed_symbols')
    symbol_name = models.CharField(max_length=255, db_index=True)
    symbol_type = models.CharField(max_length=100)  # function, class, method, route, model
    start_line = models.IntegerField(blank=True, null=True)
    end_line = models.IntegerField(blank=True, null=True)
    change_type = models.CharField(max_length=50, default='modified')  # added, modified, removed
    signature = models.TextField(blank=True, default='')
    previous_signature = models.TextField(blank=True, default='')
    line_side = models.CharField(max_length=20, blank=True, default='')
    confidence = models.FloatField(default=0.9)
    evidence = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['changed_file', 'start_line']

    def __str__(self):
        return f"{self.symbol_name} ({self.change_type}) in {self.changed_file.file_path}"


class ImpactResult(models.Model):
    analysis = models.ForeignKey(RepositoryAnalysis, on_delete=models.CASCADE, null=True, blank=True, related_name='impact_results')
    pull_request = models.ForeignKey(PullRequest, on_delete=models.CASCADE, null=True, blank=True, related_name='impact_results')
    issue = models.ForeignKey(Issue, on_delete=models.CASCADE, null=True, blank=True, related_name='impact_results')
    target_type = models.CharField(max_length=50, default='file')  # file, symbol, route, model
    target_identifier = models.CharField(max_length=1024, db_index=True)
    impact_type = models.CharField(max_length=50)  # direct, dependency, reverse_dependency, runtime, test, deployment
    reason = models.TextField()
    confidence = models.FloatField(default=0.85)
    evidence = models.TextField(blank=True, default='')
    risk_contribution = models.CharField(max_length=20, default='low')  # low, medium, high

    class Meta:
        ordering = ['-confidence']

    def __str__(self):
        return f"{self.target_identifier} ({self.impact_type})"


class SuggestedTest(models.Model):
    analysis = models.ForeignKey(RepositoryAnalysis, on_delete=models.CASCADE, null=True, blank=True, related_name='suggested_tests')
    pull_request = models.ForeignKey(PullRequest, on_delete=models.CASCADE, null=True, blank=True, related_name='suggested_tests')
    issue = models.ForeignKey(Issue, on_delete=models.CASCADE, null=True, blank=True, related_name='suggested_tests')
    test_file = models.CharField(max_length=1024, db_index=True)
    test_symbol = models.CharField(max_length=255, blank=True, null=True)
    reason = models.TextField()
    confidence = models.CharField(max_length=20, default='medium')  # high, medium, low
    match_type = models.CharField(max_length=50, default='direct_import')

    class Meta:
        ordering = ['test_file']

    def __str__(self):
        return f"{self.test_file} ({self.confidence})"


class RiskAssessment(models.Model):
    pull_request = models.OneToOneField(PullRequest, on_delete=models.CASCADE, related_name='risk_assessment')
    risk_level = models.CharField(max_length=20, default='unknown')  # low, medium, high, critical, unknown
    risk_score = models.FloatField(blank=True, null=True)
    confidence = models.CharField(max_length=20, default='medium')
    signals = models.JSONField(default=dict)
    explanation = models.TextField(blank=True, default='')
    limitations = models.TextField(blank=True, default='')

    def __str__(self):
        return f"Risk: {self.risk_level.upper()} for PR #{self.pull_request.github_pr_number}"
