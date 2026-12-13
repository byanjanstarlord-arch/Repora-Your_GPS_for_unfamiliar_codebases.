"""
Repora GitHub REST API Client (v0.2)
Handles repository metadata, recursive tree fetching, content retrieval, issues, and pull request diffs.
"""
from urllib.parse import quote

import requests
from django.conf import settings
from core.exceptions import (
    GitHubApiException,
    GitHubRateLimitException,
    RepositoryNotFoundException,
    IssueNotFoundException,
    PullRequestNotFoundException
)

class GitHubClient:
    def __init__(self, token=None, base_url=None):
        self.token = token or getattr(settings, 'GITHUB_TOKEN', '')
        self.base_url = (base_url or getattr(settings, 'GITHUB_API_BASE_URL', 'https://api.github.com')).rstrip('/')
        self.session = requests.Session()
        self.session.headers.update({
            'Accept': 'application/vnd.github.v3+json',
            'User-Agent': 'Repora-Extension/0.2.0'
        })
        if self.token:
            self.session.headers['Authorization'] = f'Bearer {self.token}'

    def _handle_response(self, response, not_found_cls=GitHubApiException):
        # Check rate limit headers
        remaining = response.headers.get('X-RateLimit-Remaining')
        if response.status_code == 403 or response.status_code == 429:
            if response.status_code == 429 or remaining == '0' or 'rate limit' in response.text.lower():
                reset_time = response.headers.get('X-RateLimit-Reset')
                raise GitHubRateLimitException(
                    f"GitHub API rate limit exceeded. Resets at timestamp {reset_time}. "
                    "Configure a GITHUB_TOKEN on the backend for 5,000 requests/hour."
                )

        if response.status_code == 404:
            raise not_found_cls("Resource not found or is private.")

        if not response.ok:
            code = response.status_code if response.status_code in (401, 403, 422) else 502
            raise GitHubApiException(f"GitHub API returned HTTP {response.status_code}.", status_code=code)

        try:
            return response.json()
        except ValueError:
            raise GitHubApiException("GitHub returned invalid JSON.") from None

    def _get(self, path, *, timeout=12, **kwargs):
        url = f"{self.base_url}{path}"
        try:
            response = self.session.get(url, timeout=timeout, **kwargs)
            if response.status_code in (500, 502, 503, 504) and not response.headers.get("Retry-After"):
                response.close()
                response = self.session.get(url, timeout=timeout, **kwargs)
            return response
        except requests.Timeout:
            raise GitHubApiException("GitHub API request timed out.", status_code=504) from None
        except requests.RequestException:
            raise GitHubApiException("Network error communicating with GitHub.") from None

    def _paginate(self, path, not_found, max_pages, per_page=100):
        items = []
        for page in range(1, max_pages + 1):
            response = self._get(path, params={"per_page": per_page, "page": page})
            batch = self._handle_response(response, not_found)
            if not isinstance(batch, list):
                raise GitHubApiException("GitHub returned an unexpected page format.")
            items.extend(batch)
            if "next" not in response.links:
                break
        return items

    def get_repository(self, owner: str, repo: str) -> dict:
        return self._handle_response(self._get(f"/repos/{owner}/{repo}"), RepositoryNotFoundException)

    def get_commit(self, owner: str, repo: str, ref: str) -> dict:
        path = f"/repos/{owner}/{repo}/commits/{quote(ref, safe='')}"
        return self._handle_response(self._get(path), RepositoryNotFoundException)

    def resolve_ref(self, owner, repo, candidates):
        for ref in candidates:
            try:
                return ref, self.get_commit(owner, repo, ref)
            except GitHubApiException as exc:
                if exc.status_code not in (404, 422):
                    raise
        raise RepositoryNotFoundException("No GitHub ref matched this file or tree URL.")

    def get_tree(self, owner: str, repo: str, branch: str = 'main') -> dict:
        path = f"/repos/{owner}/{repo}/git/trees/{quote(branch, safe='')}"
        response = self._get(path, params={"recursive": "1"}, timeout=20)
        return self._handle_response(response, RepositoryNotFoundException)

    def get_file_content(self, owner: str, repo: str, path: str, ref: str = None) -> str | None:
        with self._get(
            f"/repos/{owner}/{repo}/contents/{quote(path, safe='/')}",
            params={"ref": ref} if ref else {},
            headers={"Accept": "application/vnd.github.raw+json"},
            stream=True,
        ) as response:
            if response.status_code == 404:
                return None
            if not response.ok:
                self._handle_response(response)
            content = bytearray()
            try:
                for chunk in response.iter_content(chunk_size=16384):
                    content.extend(chunk)
                    if len(content) > 250000 or b"\x00" in chunk:
                        return None
            except requests.RequestException:
                raise GitHubApiException("GitHub file download failed.") from None
            try:
                return content.decode("utf-8-sig")
            except UnicodeDecodeError:
                return None

    def get_issue(self, owner: str, repo: str, issue_number: int) -> dict:
        response = self._get(f"/repos/{owner}/{repo}/issues/{issue_number}")
        issue = self._handle_response(response, IssueNotFoundException)
        if "pull_request" in issue:
            raise IssueNotFoundException("This number identifies a pull request.")
        return issue

    def get_issue_comments(self, owner: str, repo: str, issue_number: int) -> list:
        path = f"/repos/{owner}/{repo}/issues/{issue_number}/comments"
        return self._paginate(path, IssueNotFoundException, max_pages=5, per_page=50)

    def get_pull_request(self, owner: str, repo: str, pr_number: int) -> dict:
        response = self._get(f"/repos/{owner}/{repo}/pulls/{pr_number}")
        return self._handle_response(response, PullRequestNotFoundException)

    def get_pr_diff(self, owner: str, repo: str, pr_number: int) -> str:
        response = self._get(
            f"/repos/{owner}/{repo}/pulls/{pr_number}",
            headers={"Accept": "application/vnd.github.diff"},
            timeout=20,
        )
        if not response.ok:
            self._handle_response(response, PullRequestNotFoundException)
        return response.text

    def get_pr_files(self, owner: str, repo: str, pr_number: int) -> list:
        return self._paginate(f"/repos/{owner}/{repo}/pulls/{pr_number}/files",
                              PullRequestNotFoundException, max_pages=30)

    def get_pr_commits(self, owner: str, repo: str, pr_number: int) -> list:
        return self._paginate(f"/repos/{owner}/{repo}/pulls/{pr_number}/commits",
                              PullRequestNotFoundException, max_pages=3)

    def get_pr_reviews(self, owner: str, repo: str, pr_number: int) -> list:
        return self._paginate(f"/repos/{owner}/{repo}/pulls/{pr_number}/reviews",
                              PullRequestNotFoundException, max_pages=2)

    def get_pr_review_comments(self, owner: str, repo: str, pr_number: int) -> list:
        return self._paginate(f"/repos/{owner}/{repo}/pulls/{pr_number}/comments",
                              PullRequestNotFoundException, max_pages=2)

    def get_merge_base(self, owner: str, repo: str, base: str, head: str) -> str:
        path = f"/repos/{owner}/{repo}/compare/{quote(base, safe='')}...{quote(head, safe='')}"
        result = self._handle_response(self._get(path, params={"per_page": 1}))
        return result.get("merge_base_commit", {}).get("sha", "")

    def get_rate_limit(self) -> dict:
        """Fetches current GitHub API rate limit status."""
        url = f"{self.base_url}/rate_limit"
        try:
            res = self.session.get(url, timeout=6)
            return self._handle_response(res)
        except Exception:
            return {"rate": {"remaining": 60, "limit": 60}}
