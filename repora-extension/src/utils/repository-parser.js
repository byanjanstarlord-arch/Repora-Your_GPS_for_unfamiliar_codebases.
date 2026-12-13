/**
 * Repora Repository Parser Utility (v0.2)
 * Parses and validates GitHub URLs to extract repository, issue, and pull request metadata.
 */

// GitHub reserved words/paths that are never repositories
const GITHUB_RESERVED_NAMES = new Set([
  'settings',
  'explore',
  'topics',
  'notifications',
  'trending',
  'collections',
  'events',
  'sponsors',
  'features',
  'marketplace',
  'pricing',
  'login',
  'join',
  'search',
  'security',
  'about',
  'contact',
  'personal',
  'organizations',
  'orgs',
  'new',
  'repositories',
  'dashboard',
  'pulls',
  'issues',
  'stars',
  'discussions'
]);

/**
 * Validates a GitHub username or repo name.
 */
function isValidIdentifier(name) {
  if (!name || typeof name !== 'string') return false;
  return /^[a-zA-Z0-9_\-\.]+$/.test(name);
}

/**
 * Parses any URL string into a Repora repository detection result.
 * @param {string} rawUrl
 * @returns {{
 *   state: 'REPO_DETECTED' | 'GITHUB_NON_REPO' | 'UNSUPPORTED_SITE' | 'INVALID_URL',
 *   data?: {
 *     provider: 'github',
 *     owner: string,
 *     repository: string,
 *     full_name: string,
 *     url: string,
 *     branch?: string,
 *     path?: string,
 *     subpathType?: string,
 *     pageType: 'repo' | 'issue' | 'pull_request',
 *     issueNumber?: number,
 *     prNumber?: number
 *   },
 *   message?: string
 * }}
 */
export function parseGitHubUrl(rawUrl) {
  if (!rawUrl || typeof rawUrl !== 'string') {
    return {
      state: 'INVALID_URL',
      message: 'Empty or invalid URL provided.'
    };
  }

  let urlObj;
  try {
    urlObj = new URL(rawUrl.trim());
  } catch (err) {
    return {
      state: 'INVALID_URL',
      message: 'Malformed URL structure.'
    };
  }

  // Verify hostname is github.com (or www.github.com)
  const host = urlObj.hostname.toLowerCase();
  if (!['https:', 'http:'].includes(urlObj.protocol) || !['github.com', 'www.github.com'].includes(host)) {
    return {
      state: 'UNSUPPORTED_SITE',
      message: 'Repora v0.2 currently supports public GitHub repositories only.'
    };
  }

  // Split path segments, filtering out empty segments
  const segments = urlObj.pathname.split('/').filter(Boolean);

  // If path is root ('/' or empty) -> GitHub non-repo page
  if (segments.length === 0) {
    return {
      state: 'GITHUB_NON_REPO',
      message: 'You are on the GitHub home page. Navigate to any repository to begin.'
    };
  }

  const first = segments[0].toLowerCase();

  // If first segment is a reserved GitHub top-level path
  if (GITHUB_RESERVED_NAMES.has(first)) {
    return {
      state: 'GITHUB_NON_REPO',
      message: `You are on GitHub /${segments[0]}. Open a repository to explore.`
    };
  }

  // If only 1 segment (e.g. https://github.com/facebook) -> user/org profile, not a repository
  if (segments.length === 1) {
    return {
      state: 'GITHUB_NON_REPO',
      message: `You are viewing profile '${segments[0]}'. Open one of their repositories to start exploring.`
    };
  }

  const owner = segments[0];
  const repoRaw = segments[1];
  // Strip trailing .git if present
  const repository = repoRaw.endsWith('.git') ? repoRaw.slice(0, -4) : repoRaw;

  // Validate owner and repository names
  if (!isValidIdentifier(owner) || !isValidIdentifier(repository)) {
    return {
      state: 'INVALID_URL',
      message: 'Invalid characters in GitHub repository path.'
    };
  }

  // Detect Issue or PR subpaths
  let branch = null;
  let filePath = null;
  let refCandidates;
  let subpathType = null;
  let pageType = 'repo';
  let issueNumber = null;
  let prNumber = null;

  if (segments.length >= 3) {
    subpathType = segments[2].toLowerCase(); // 'tree', 'blob', 'issues', 'pull', 'pulls', etc.

    // 1. Issue URL detection: /owner/repo/issues/123
    if (subpathType === 'issues' && segments.length >= 4) {
      const numCandidate = /^\d+$/.test(segments[3]) ? Number(segments[3]) : 0;
      if (Number.isSafeInteger(numCandidate) && numCandidate > 0 && numCandidate <= 2147483647) {
        pageType = 'issue';
        issueNumber = numCandidate;
      }
    }
    // 2. PR URL detection: /owner/repo/pull/123 (or /owner/repo/pull/123/files)
    else if ((subpathType === 'pull' || subpathType === 'pulls') && segments.length >= 4) {
      const numCandidate = /^\d+$/.test(segments[3]) ? Number(segments[3]) : 0;
      if (Number.isSafeInteger(numCandidate) && numCandidate > 0 && numCandidate <= 2147483647) {
        pageType = 'pull_request';
        prNumber = numCandidate;
      }
    }
    // 3. Tree or Blob URL
    else if ((subpathType === 'tree' || subpathType === 'blob') && segments.length >= 4) {
      try {
        branch = decodeURIComponent(segments[3]);
        const parts = segments.slice(3, subpathType === 'blob' ? -1 : undefined).slice(0, 5).map(decodeURIComponent);
        if (!branch.includes('/') && parts.length > 1) {
          refCandidates = parts.map((_, index) => parts.slice(0, index + 1).join('/'))
            .filter(ref => ref.length <= 100).reverse();
        }
      } catch {
        return { state: 'INVALID_URL', message: 'Invalid GitHub ref encoding.' };
      }
      if (segments.length >= 5) {
        filePath = segments.slice(4).join('/');
      }
    }
  }

  const fullName = `${owner}/${repository}`;
  const canonicalUrl = `https://github.com/${fullName}`;

  return {
    state: 'REPO_DETECTED',
    data: {
      provider: 'github',
      owner,
      repository,
      full_name: fullName,
      url: canonicalUrl,
      branch: branch || undefined,
      refCandidates,
      path: filePath || undefined,
      subpathType: subpathType || undefined,
      pageType,
      issueNumber: issueNumber || undefined,
      prNumber: prNumber || undefined
    }
  };
}
