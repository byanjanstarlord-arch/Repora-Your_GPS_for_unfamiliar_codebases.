"""
Repora Analysis URLs (v0.2 Change Intelligence)
"""
from django.urls import path
from .views import (
    AnalyzeRepositoryView,
    AnalysisOverviewView,
    AnalysisStatusView,
    AnalysisTreeView,
    AnalysisArchitectureView,
    AnalysisStartHereView,
    AnalysisDependenciesView,
    AnalysisImpactView,
    FileDetailView,
    IssueDetailView,
    IssueAnalyzeView,
    IssueRelatedFilesView,
    IssueRelatedTestsView,
    PullRequestDetailView,
    PullRequestAnalyzeView,
    PullRequestChangedFilesView,
    PullRequestFilePatchView,
    PullRequestChangedSymbolsView,
    PullRequestImpactView,
    PullRequestRiskView,
    PullRequestTestsView
)

urlpatterns = [
    # v0.1 Analysis Routes
    path('analyze/', AnalyzeRepositoryView.as_view(), name='analysis-analyze'),
    path('<int:pk>/status/', AnalysisStatusView.as_view(), name='analysis-status'),
    path('<int:pk>/overview/', AnalysisOverviewView.as_view(), name='analysis-overview'),
    path('<int:pk>/tree/', AnalysisTreeView.as_view(), name='analysis-tree'),
    path('<int:pk>/architecture/', AnalysisArchitectureView.as_view(), name='analysis-architecture'),
    path('<int:pk>/start-here/', AnalysisStartHereView.as_view(), name='analysis-start-here'),
    path('<int:pk>/files/<path:file_path>/', FileDetailView.as_view(), name='analysis-file-detail'),

    # v0.2 Dependencies & Impact Routes
    path('<int:pk>/dependencies/', AnalysisDependenciesView.as_view(), name='analysis-dependencies'),
    path('<int:pk>/impact/', AnalysisImpactView.as_view(), name='analysis-impact'),

    # v0.2 Issue Intelligence Routes
    path('<int:repo_id>/issues/<int:issue_number>/', IssueDetailView.as_view(), name='issue-detail'),
    path('<int:repo_id>/issues/<int:issue_number>/analyze/', IssueAnalyzeView.as_view(), name='issue-analyze'),
    path('<int:repo_id>/issues/<int:issue_number>/related-files/', IssueRelatedFilesView.as_view(), name='issue-related-files'),
    path('<int:repo_id>/issues/<int:issue_number>/related-tests/', IssueRelatedTestsView.as_view(), name='issue-related-tests'),

    # v0.2 Pull Request Impact Routes
    path('<int:repo_id>/pull-requests/<int:pr_number>/', PullRequestDetailView.as_view(), name='pr-detail'),
    path('<int:repo_id>/pull-requests/<int:pr_number>/analyze/', PullRequestAnalyzeView.as_view(), name='pr-analyze'),
    path('<int:repo_id>/pull-requests/<int:pr_number>/changed-files/', PullRequestChangedFilesView.as_view(), name='pr-changed-files'),
    path('<int:repo_id>/pull-requests/<int:pr_number>/changed-files/<int:file_id>/patch/', PullRequestFilePatchView.as_view(), name='pr-file-patch'),
    path('<int:repo_id>/pull-requests/<int:pr_number>/changed-symbols/', PullRequestChangedSymbolsView.as_view(), name='pr-changed-symbols'),
    path('<int:repo_id>/pull-requests/<int:pr_number>/impact/', PullRequestImpactView.as_view(), name='pr-impact'),
    path('<int:repo_id>/pull-requests/<int:pr_number>/risk/', PullRequestRiskView.as_view(), name='pr-risk'),
    path('<int:repo_id>/pull-requests/<int:pr_number>/tests/', PullRequestTestsView.as_view(), name='pr-tests'),
]
