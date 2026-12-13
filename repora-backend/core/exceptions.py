"""
Repora Custom Exceptions
"""

class ReporaException(Exception):
    """Base exception for Repora application."""
    def __init__(self, message="An error occurred in Repora", status_code=400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class GitHubApiException(ReporaException):
    """Raised when GitHub API returns an error."""
    def __init__(self, message="GitHub API error", status_code=502):
        super().__init__(message, status_code)


class GitHubRateLimitException(GitHubApiException):
    """Raised when GitHub API rate limit is exceeded."""
    def __init__(self, message="GitHub API rate limit exceeded. Please wait or configure a GITHUB_TOKEN in the backend.", status_code=429):
        super().__init__(message, status_code)


class RepositoryNotFoundException(GitHubApiException):
    """Raised when a repository is not found or is private."""
    def __init__(self, message="Repository not found or is private.", status_code=404):
        super().__init__(message, status_code)


class IssueNotFoundException(GitHubApiException):
    """Raised when an issue is not found."""
    def __init__(self, message="Issue not found or inaccessible.", status_code=404):
        super().__init__(message, status_code)


class PullRequestNotFoundException(GitHubApiException):
    """Raised when a pull request is not found."""
    def __init__(self, message="Pull request not found or inaccessible.", status_code=404):
        super().__init__(message, status_code)


class AnalysisException(ReporaException):
    """Raised when repository analysis fails."""
    def __init__(self, message="Analysis failure", status_code=500):
        super().__init__(message, status_code)


class AIProviderException(ReporaException):
    """Raised when AI providers fail or exhaust fallbacks."""
    def __init__(self, message="AI Provider failed to generate answer", status_code=502):
        super().__init__(message, status_code)


class InvalidEvidenceException(ReporaException):
    """Raised when an AI answer cites non-existent files or symbols."""
    def __init__(self, message="AI response contained unverified citations", status_code=422):
        super().__init__(message, status_code)


def api_exception_handler(exc, context):
    from rest_framework.response import Response
    from rest_framework.views import exception_handler

    if isinstance(exc, ReporaException):
        return Response({"error": str(exc)}, status=exc.status_code)
    return exception_handler(exc, context)
