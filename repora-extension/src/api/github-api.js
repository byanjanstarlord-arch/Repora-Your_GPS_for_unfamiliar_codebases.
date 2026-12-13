/**
 * Repora Direct GitHub API Client (Extension Utility)
 * Direct helper for basic unauthenticated public repository checks if needed by content scripts.
 */

export class GitHubApiClient {
  constructor(baseUrl = 'https://api.github.com') {
    this.baseUrl = baseUrl.replace(/\/+$/, '');
  }

  async checkRepositoryExists(owner, repo) {
    try {
      const res = await fetch(`${this.baseUrl}/repos/${owner}/${repo}`, {
        method: 'HEAD',
        headers: { 'Accept': 'application/vnd.github.v3+json' }
      });
      return res.status === 200;
    } catch {
      return false;
    }
  }
}

export const GitHubApi = new GitHubApiClient();
