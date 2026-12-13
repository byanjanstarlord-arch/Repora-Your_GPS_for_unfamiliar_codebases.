/**
 * Repora Extension Unit Tests (Node-compatible)
 * Tests URL parser, detection states, validators, and formatters.
 */
import { parseGitHubUrl } from '../src/utils/repository-parser.js';
import { isValidRepoCoordinates, isValidEvidenceCitation, parseEvidenceCitation } from '../src/utils/validators.js';
import { formatNumber, formatBytes, getFileIcon } from '../src/utils/formatters.js';

let passed = 0;
let failed = 0;

function assert(condition, message) {
  if (condition) {
    passed++;
    console.log(`  ✓ ${message}`);
  } else {
    failed++;
    console.error(`  ✗ ${message}`);
  }
}

console.log('=== Running Repora Extension Tests ===\n');

// 1. URL Parser Tests
console.log('1. Testing parseGitHubUrl:');
{
  const res1 = parseGitHubUrl('https://github.com/facebook/react');
  assert(res1.state === 'REPO_DETECTED', 'Basic repo detected');
  assert(res1.data.owner === 'facebook', 'Owner parsed correctly');
  assert(res1.data.repository === 'react', 'Repo parsed correctly');

  const res2 = parseGitHubUrl('https://github.com/facebook/react/');
  assert(res2.state === 'REPO_DETECTED', 'Trailing slash handled');

  const res3 = parseGitHubUrl('https://github.com/django/django/tree/main');
  assert(res3.state === 'REPO_DETECTED', 'Branch URL detected');
  assert(res3.data.branch === 'main', 'Branch extracted');

  const res4 = parseGitHubUrl('https://github.com/django/django/blob/main/src/app.py');
  assert(res4.state === 'REPO_DETECTED', 'File blob URL detected');
  assert(res4.data.path === 'src/app.py', 'File path extracted');

  const res5 = parseGitHubUrl('https://github.com/django/django/issues/12');
  assert(res5.state === 'REPO_DETECTED', 'Issue URL detected');
  assert(res5.data.pageType === 'issue', 'Issue pageType identified');
  assert(res5.data.issueNumber === 12, 'Issue number 12 parsed');

  const res6 = parseGitHubUrl('https://github.com/django/django/pulls');
  assert(res6.state === 'REPO_DETECTED', 'Pulls URL detected');
  assert(res6.data.pageType === 'repo', 'Pulls list pageType is repo');

  const res6b = parseGitHubUrl('https://github.com/django/django/pull/345');
  assert(res6b.state === 'REPO_DETECTED', 'PR URL detected');
  assert(res6b.data.pageType === 'pull_request', 'PR pageType identified');
  assert(res6b.data.prNumber === 345, 'PR number 345 parsed');

  const res6c = parseGitHubUrl('https://github.com/django/django/pull/789/files');
  assert(res6c.state === 'REPO_DETECTED', 'PR files tab URL detected');
  assert(res6c.data.pageType === 'pull_request', 'PR files tab pageType identified');
  assert(res6c.data.prNumber === 789, 'PR files tab prNumber 789 parsed');

  const res7 = parseGitHubUrl('https://github.com');
  assert(res7.state === 'GITHUB_NON_REPO', 'Root GitHub recognized as non-repo');

  const res8 = parseGitHubUrl('https://github.com/settings');
  assert(res8.state === 'GITHUB_NON_REPO', 'Reserved /settings recognized as non-repo');

  const res9 = parseGitHubUrl('https://github.com/owner');
  assert(res9.state === 'GITHUB_NON_REPO', 'User profile path recognized as non-repo');

  const res10 = parseGitHubUrl('https://gitlab.com/owner/repo');
  assert(res10.state === 'UNSUPPORTED_SITE', 'Non-GitHub site recognized as unsupported');

  const res11 = parseGitHubUrl('not-a-valid-url');
  assert(res11.state === 'INVALID_URL', 'Malformed URL handled');
}

// 2. Validators Tests
console.log('\n2. Testing Validators:');
{
  assert(isValidRepoCoordinates('facebook', 'react') === true, 'Valid repo coordinates pass');
  assert(isValidRepoCoordinates('', 'react') === false, 'Empty owner fails');
  assert(isValidRepoCoordinates('bad name with spaces', 'react') === false, 'Invalid chars fail');

  assert(isValidEvidenceCitation('accounts/views.py:24-48') === true, 'Range citation passes');
  assert(isValidEvidenceCitation('src/main.ts:10') === true, 'Single line citation passes');
  assert(isValidEvidenceCitation('bad citation no line') === false, 'Missing line fails');

  const parsed = parseEvidenceCitation('accounts/views.py:24-48');
  assert(parsed.file === 'accounts/views.py', 'Citation file extracted');
  assert(parsed.lineStart === 24, 'Citation start extracted');
  assert(parsed.lineEnd === 48, 'Citation end extracted');
}

// 3. Formatters Tests
console.log('\n3. Testing Formatters:');
{
  assert(formatNumber(1500) === '1.5k', 'Format 1500 as 1.5k');
  assert(formatNumber(2500000) === '2.5M', 'Format 2.5M');
  assert(formatNumber(42) === '42', 'Format 42');

  assert(formatBytes(1024) === '1 KB', 'Format 1024 as 1 KB');
  assert(getFileIcon('main.py') === '🐍', 'Python file icon');
  assert(getFileIcon('index.ts') === '📘', 'TypeScript file icon');
  assert(getFileIcon('folder', true) === '📁', 'Folder icon');
}

console.log(`\n========================================`);
console.log(`Test Results: ${passed} passed, ${failed} failed`);
console.log(`========================================`);

if (failed > 0) {
  process.exit(1);
}
