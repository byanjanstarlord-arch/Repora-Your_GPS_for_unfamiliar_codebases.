"""
Repora Repository Services
"""
import re
from urllib.parse import urlparse
from django.utils import timezone
from core.github_client import GitHubClient
from core.exceptions import ReporaException, RepositoryNotFoundException
from .models import Repository

RESERVED_GITHUB_PATHS = {
    'settings', 'explore', 'topics', 'notifications', 'trending', 'collections',
    'events', 'sponsors', 'features', 'marketplace', 'pricing', 'login', 'join',
    'search', 'security', 'about', 'contact', 'personal', 'organizations', 'orgs',
    'new', 'repositories', 'dashboard', 'pulls', 'issues', 'stars', 'discussions'
}

def parse_and_validate_github_url(url: str) -> dict:
    if not url or not isinstance(url, str):
        raise ReporaException("URL must be a non-empty string.")

    parsed = urlparse(url.strip())
    if parsed.scheme not in ('http', 'https') or parsed.netloc.lower() not in ('github.com', 'www.github.com'):
        raise ReporaException("Only github.com URLs are supported.")

    parts = [p for p in parsed.path.strip('/').split('/') if p]
    if len(parts) < 2:
        raise ReporaException("URL does not point to a GitHub repository (need owner and repository name).")

    owner, repo_raw = parts[0], parts[1]
    if owner.lower() in RESERVED_GITHUB_PATHS:
        raise ReporaException(f"'{owner}' is a reserved GitHub path, not a repository owner.")

    repo = repo_raw[:-4] if repo_raw.endswith('.git') else repo_raw

    # Validate characters
    if owner in ('.', '..') or repo in ('.', '..') or not re.fullmatch(r'[a-zA-Z0-9_.-]{1,100}', owner) or not re.fullmatch(r'[a-zA-Z0-9_.-]{1,100}', repo):
        raise ReporaException("Invalid characters in repository owner or name.")

    branch = None
    subpath = None
    page_type = 'repo'
    issue_number = None
    pr_number = None

    if len(parts) >= 3:
        sub = parts[2].lower()
        if sub == 'issues' and len(parts) >= 4 and parts[3].isdigit():
            page_type = 'issue'
            issue_number = int(parts[3])
        elif (sub == 'pull' or sub == 'pulls') and len(parts) >= 4 and parts[3].isdigit():
            page_type = 'pull_request'
            pr_number = int(parts[3])
        elif sub in ('tree', 'blob') and len(parts) >= 4:
            branch = parts[3]
            if len(parts) >= 5:
                subpath = '/'.join(parts[4:])

    full_name = f"{owner}/{repo}"
    canonical_url = f"https://github.com/{full_name}"

    return {
        "provider": "github",
        "owner": owner,
        "repository": repo,
        "full_name": full_name,
        "url": canonical_url,
        "branch": branch,
        "subpath": subpath,
        "page_type": page_type,
        "issue_number": issue_number,
        "pr_number": pr_number,
        "valid": True
    }


def require_public_repository(data, owner, repo):
    if data.get("private") or data.get("visibility") in ("private", "internal"):
        Repository.objects.filter(owner__iexact=owner, name__iexact=repo).update(is_private=True)
        raise RepositoryNotFoundException()


def sync_repository_metadata(owner: str, repo: str) -> Repository:
    """
    Fetches fresh repository metadata from GitHub and syncs with database.
    """
    client = GitHubClient()
    data = client.get_repository(owner, repo)

    require_public_repository(data, owner, repo)

    license_name = None
    if data.get('license') and isinstance(data['license'], dict):
        license_name = data['license'].get('spdx_id') or data['license'].get('name')

    full_name = data.get('full_name', f"{owner}/{repo}")
    canonical_url = data.get('html_url', f"https://github.com/{full_name}")

    repo_obj, _ = Repository.objects.update_or_create(
        full_name=full_name,
        defaults={
            'owner': data.get('owner', {}).get('login', owner),
            'name': data.get('name', repo),
            'github_url': canonical_url,
            'default_branch': data.get('default_branch', 'main'),
            'description': data.get('description') or '',
            'stars': data.get('stargazers_count', 0),
            'forks': data.get('forks_count', 0),
            'open_issues': data.get('open_issues_count', 0),
            'primary_language': data.get('language') or '',
            'license': license_name or '',
            'is_private': data.get('private', False),
            'is_archived': data.get('archived', False),
            'last_synced_at': timezone.now(),
        }
    )
    return repo_obj
