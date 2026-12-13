import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdtemp, realpath, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const chrome = process.argv[2] || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const extension = fileURLToPath(new URL('../', import.meta.url));
const tempRoot = await realpath(tmpdir());
const profile = await mkdtemp(join(tempRoot, 'repora-browser-test-'));
const browser = spawn(chrome, [
  '--headless=new', '--no-first-run', '--disable-background-networking', '--no-default-browser-check',
  '--remote-debugging-pipe', '--enable-unsafe-extension-debugging', '--user-data-dir=' + profile, 'about:blank'
], { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'], windowsHide: true });
const sleep = milliseconds => new Promise(resolve => setTimeout(resolve, milliseconds));

async function waitFor(fn, label) {
  for (let i = 0; i < 80; i++) {
    const result = await fn();
    if (result) return result;
    await sleep(100);
  }
  throw new Error('Timed out waiting for ' + label);
}

const commit = 'a'.repeat(40);
const repo = { id: 7, full_name: 'org/demo', default_branch: 'trunk', statistics: { files_analyzed: 1 } };
const file = { path: 'src/routes.py', name: 'routes.py', type: 'file', language: 'Python', analysis_id: 3,
  github_url: 'https://github.com/org/demo/blob/' + commit + '/src/routes.py', commit_sha: commit,
  symbols: [{ name: 'orders', symbol_type: 'route', line_start: 2, line_end: 4, signature: 'def orders()' }] };
const quality = { completeness: 'partial', limitations: ['Indexed a sample of the source files.'], commit_sha: commit };
const impact = { depth: 2, categories: {
  direct_impact: [{ identifier: file.path, reason: 'Selected change target.' }],
  dependency_impact: [{ identifier: 'src/api.py', reason: 'Indexed import.', depth: 1, trace: [file.path, 'src/api.py'] }]
}, graph: { nodes: [{ id: file.path, label: 'routes.py' }, { id: 'src/api.py', label: 'api.py' }],
  edges: [{ source: file.path, target: 'src/api.py', relationship: 'imported_by' }] } };
const requests = [];
const routes = new Map([
  ['/api/repositories/analyze/', { analysis_id: 3, repository_id: 7 }],
  ['/api/repositories/3/overview/', { repository: repo, technical: {}, branch: 'trunk', commit_sha: commit, quality }],
  ['/api/repositories/3/tree/', { tree: { children: [file] } }],
  ['/api/repositories/3/architecture/', { graph: { file_level: { nodes: [], edges: [] } } }],
  ['/api/repositories/3/start-here/', { recommendations: [] }],
  ['/api/repositories/3/dependencies/', { cycles: [{ path: [file.path, 'src/api.py', file.path], files_count: 2 }] }],
  ['/api/repositories/3/impact/', { impact }],
  ['/api/repositories/3/files/src/routes.py/', file],
  ['/api/repositories/3/search/', { results: [{ ...file, file: file.path, symbol: 'orders', match_type: 'route', reason: 'Exact route match' }] }],
  ['/api/repositories/7/issues/8/analyze/', { analysis_id: 3, issue: { id: 81, github_issue_number: 8, title: 'Order error', state: 'open' },
    overall_confidence: 'High', quality, related_files: [{ file: file.path, confidence: 'High', reasons: ['Path in issue text'] }] }],
  ['/api/repositories/7/pull-requests/4/analyze/', { analysis_id: 3, quality, impact,
    pull_request: { id: 41, github_pr_number: 4, title: 'Orders change', state: 'open',
      changed_files: [{ id: 54, file_path: file.path, change_type: 'modified', additions: 1, deletions: 1, analysis_status: 'completed',
        has_patch: true, changed_symbols: [{ symbol_name: 'orders', line_side: 'head', change_type: 'modified', start_line: 2, end_line: 4 }] }] },
    risk_assessment: { risk_level: 'high', confidence: 'low', reasons: ['Downstream callers'], disclaimer: 'Heuristic risk.' } }],
  ['/api/repositories/7/pull-requests/4/changed-files/54/patch/', { patch: '@@ -1 +1 @@\n-old\n+new', preview: true }],
  ['/api/ai/issue-plan/', { plan: 'Inspect the route before editing.', evidence: [{ file: file.path, github_url: file.github_url }] }],
  ['/api/ai/pr-impact-summary/', { summary: 'Review the orders route.', evidence: [{ file: file.path, github_url: file.github_url }] }],
  ['/api/repositories/3/ask/', { answer: 'Orders evidence.', is_verified: true, evidence: [{ file: file.path, github_url: file.github_url }] }]
]);

const pending = new Map();
const errors = [];
let id = 0;
let sessionId;
const send = (method, params = {}, session = sessionId) => new Promise((resolve, reject) => {
  const commandId = ++id;
  const timer = setTimeout(() => {
    pending.delete(commandId);
    reject(new Error('Chrome did not respond to ' + method));
  }, 8000);
  pending.set(commandId, { resolve, reject, timer });
  browser.stdio[3].write(JSON.stringify({ id: commandId, method, params, sessionId: session || undefined }) + '\0');
});
async function receive(message) {
  if (message.id) {
    const promise = pending.get(message.id);
    if (!promise) return;
    clearTimeout(promise.timer);
    pending.delete(message.id);
    if (message.error) promise.reject(new Error(message.error.message));
    else promise.resolve(message.result);
  } else if (message.method === 'Runtime.exceptionThrown') {
    errors.push(message.params.exceptionDetails.exception?.description || message.params.exceptionDetails.text);
  } else if (message.method === 'Fetch.requestPaused') {
    const { requestId, request } = message.params;
    const path = decodeURIComponent(new URL(request.url).pathname);
    const payload = routes.get(path);
    requests.push({ path, data: request.postData && JSON.parse(request.postData) });
    await send('Fetch.fulfillRequest', {
      requestId, responseCode: payload ? 200 : 404,
      responseHeaders: [{ name: 'Content-Type', value: 'application/json' }],
      body: Buffer.from(JSON.stringify(payload || { error: 'Unknown fixture ' + path })).toString('base64')
    });
  }
}
let buffer = '';
browser.stdio[4].setEncoding('utf8');
browser.stdio[4].on('data', chunk => {
  buffer += chunk;
  let boundary;
  while ((boundary = buffer.indexOf('\0')) !== -1) {
    const frame = buffer.slice(0, boundary);
    buffer = buffer.slice(boundary + 1);
    if (frame) receive(JSON.parse(frame)).catch(error => errors.push(error.message));
  }
});
browser.stdio[3].on('error', error => errors.push(error.message));
browser.on('error', error => errors.push(error.message));
try {
  const { id: extensionId } = await send('Extensions.loadUnpacked', { path: resolve(extension) });
  const { targetInfos } = await send('Target.getTargets');
  const page = targetInfos.find(target => target.type === 'page');
  const attached = await send('Target.attachToTarget', { targetId: page.targetId, flatten: true });
  sessionId = attached.sessionId;
  const extensionOrigin = 'chrome-extension://' + extensionId;
  const evaluate = async expression => {
    const result = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description);
    return result.result.value;
  };
  const click = selector => evaluate('document.querySelector(' + JSON.stringify(selector) + ').click()');
  const fits = async label => assert.equal(
    await evaluate('document.documentElement.scrollWidth <= window.innerWidth'), true, label
  );
  const has = text => waitFor(() => evaluate('document.querySelector("#main-view")?.textContent.includes(' + JSON.stringify(text) + ')'), text);
  await send('Page.enable');
  await send('Runtime.enable');
  await send('Fetch.enable', { patterns: [{ urlPattern: 'http://localhost:8000/*' }] });
  await send('Emulation.setDeviceMetricsOverride', { width: 320, height: 720, deviceScaleFactor: 1, mobile: false });
  await send('Page.addScriptToEvaluateOnNewDocument', {
    source: 'if (location.protocol === "chrome-extension:") { window.testGitHubUrl = "https://github.com/org/demo/issues/8"; chrome.tabs.query = async () => [{url: window.testGitHubUrl}]; }'
  });
  await send('Page.navigate', { url: extensionOrigin + '/src/sidepanel/index.html' });
  await waitFor(() => evaluate('document.querySelector("#main-view button") !== null'), 'Analyze control');
  await click('#main-view button');
  await has('Order error');
  await fits('Issue view at 320 px');
  await has('Path in issue text');
  await click('#btn-issue-plan');
  await has('Inspect the route before editing.');
  assert.equal(requests.find(r => r.path === '/api/ai/issue-plan/').data.issue_id, 81);
  await click('.issue-file-path');
  await has('Indexed symbols');
  await fits('File view at 320 px');
  await click('#file-pin');
  await has('File saved');
  await click('[data-tab="workspace"]');
  await has('src/routes.py');
  await click('[data-tab="find-code"]');
  await evaluate('document.querySelector("#search-input-field").value = "orders"; document.querySelector("#search-form").requestSubmit()');
  await has('Exact route match');
  await fits('Search view at 320 px');
  await click('[data-inspect]');
  await has('Indexed symbols');
  await click('[data-tab="impact"]');
  await has('Downstream dependents');
  await fits('Impact view at 320 px');
  await click('[data-tab="dependencies"]');
  await has('Circular Dependency Risk Found');
  const app = await evaluate('import("./app.js").then(({ ReporaApp }) => typeof ReporaApp)');
  assert.equal(app, 'function');
  await evaluate('window.testGitHubUrl = "https://github.com/org/demo/pull/4"; document.getElementById("btn-refresh").click();');
  // Change page using the same controller path exercised by the runtime listener.
  await evaluate('chrome.runtime.sendMessage({ type: "GITHUB_PAGE_NAVIGATED", url: window.testGitHubUrl }).catch(() => {})');
  await has('Orders change');
  await fits('PR view at 320 px');
  const markdown = await evaluate('import("./views/workspace-view.js").then(({ investigationReport }) => investigationReport({full_name:"org/demo",url:"https://github.com/org/demo"},{issue:{github_issue_number:8,title:"Order error"},quality:{limitations:["Partial coverage"]}}))');
  assert.match(markdown, /Order error/);
  assert.match(markdown, /Partial coverage/);
  await has('Downstream callers');
  await click('#btn-pr-summary');
  await has('Review the orders route.');
  await click('.toggle-patch');
  await has('+new');
  await click('#btn-pr-ask-ai');
  await evaluate('document.querySelector("#chat-form").requestSubmit()');
  await has('Orders evidence.');
  assert.equal(requests.find(r => r.path === '/api/repositories/3/ask/').data.pr_number, 4);
  for (const width of [320, 380]) {
    await send('Emulation.setDeviceMetricsOverride', { width, height: 720, deviceScaleFactor: 1, mobile: false });
    assert.equal(await evaluate('document.documentElement.scrollWidth <= window.innerWidth'), true, 'Panel overflows at ' + width);
  }
  assert.deepEqual(errors, []);
  console.log('Repora Chrome smoke passed (issue, PR, evidence, workspace, search, impact, dependency, and 320/380 px panel).');
} finally {
  try { await send('Browser.close', {}, null); } catch { browser.kill(); }
  await sleep(700);
  const target = await realpath(profile);
  if (dirname(target) === tempRoot && basename(target).startsWith('repora-browser-test-')) {
    await rm(target, { recursive: true, force: true, maxRetries: 3, retryDelay: 300 }).catch(() => {});
  }
}
