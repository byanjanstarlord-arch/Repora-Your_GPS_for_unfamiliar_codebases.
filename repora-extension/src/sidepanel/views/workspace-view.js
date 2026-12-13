import { Storage } from '../../utils/storage.js';
import { escapeHtml, githubHref } from '../../utils/rendering.js';

function workspaceKey(repo) {
  return 'investigation_' + repo.full_name.toLowerCase() + '/' +
    (repo.issueNumber ? 'issue/' + repo.issueNumber : repo.prNumber ? 'pull/' + repo.prNumber : repo.branch || 'repository');
}

async function updateWorkspace(key, update) {
  const write = async () => {
    const saved = await Storage.get(key, { files: [], notes: '' });
    await Storage.set(key, update(saved));
  };
  if (navigator.locks) return navigator.locks.request(key, write);
  return write();
}

export async function pinFile(repo, file) {
  const entry = { path: file.path, url: file.github_url, commit: file.commit_sha, analysisId: file.analysis_id };
  await updateWorkspace(workspaceKey(repo), saved => ({
    ...saved,
    files: [entry, ...saved.files.filter(item => item.url !== entry.url)].slice(0, 50)
  }));
}

export async function renderWorkspace(container, repo, inspect) {
  const key = workspaceKey(repo);
  const view = document.createElement('section');
  view.className = 'view-content';
  view.textContent = 'Loading investigation…';
  container.replaceChildren(view);
  let saved;
  try {
    saved = await Storage.get(key, { files: [], notes: '' });
  } catch {
    view.textContent = 'Could not load the investigation.';
    return;
  }
  if (!view.isConnected) return;
  view.innerHTML = `
    <header class="evidence-card"><h2>Investigation</h2><p>${escapeHtml(repo.full_name)}
    ${repo.issueNumber ? ' · Issue #' + repo.issueNumber : repo.prNumber ? ' · PR #' + repo.prNumber : ''}</p></header>
    <section class="card evidence-card">
      <h3>Pinned files</h3>
      ${saved.files.length ? '<ul>' + saved.files.map((file, index) => `
        <li><div class="panel-actions">
          <button type="button" class="text-button" data-inspect="${index}">${escapeHtml(file.path)}</button>
          ${githubHref(file.url) ? `<a href="${githubHref(file.url)}" target="_blank" rel="noopener noreferrer">GitHub</a>` : ''}
          <button type="button" class="btn btn-secondary btn-sm" data-remove="${index}">Remove</button>
        </div>${file.commit ? '<small>Saved at ' + escapeHtml(file.commit.slice(0, 12)) + '</small>' : ''}</li>`).join('') + '</ul>'
        : '<p>Open a file from Overview or Find Code and select Pin file to collect evidence here.</p>'}
    </section>
    <form class="card evidence-card" id="investigation-notes">
      <label for="investigation-note-input">Personal notes</label>
      <textarea id="investigation-note-input" rows="5" maxlength="10000">${escapeHtml(saved.notes)}</textarea>
      <button type="submit" class="btn btn-primary btn-sm">Save notes</button>
      <p id="notes-status" role="status"></p>
    </form>`;
  const status = view.querySelector('#notes-status');
  view.querySelector('#investigation-notes').onsubmit = async event => {
    event.preventDefault();
    try {
      const notes = view.querySelector('textarea').value;
      await updateWorkspace(key, latest => ({ ...latest, notes }));
      status.textContent = 'Notes saved on this device.';
    } catch {
      status.textContent = 'Could not save notes.';
    }
  };
  view.querySelectorAll('[data-inspect]').forEach(button => {
    button.onclick = () => {
      const file = saved.files[Number(button.dataset.inspect)];
      inspect(file.path, file.analysisId);
    };
  });
  view.querySelectorAll('[data-remove]').forEach(button => {
    button.onclick = async () => {
      try {
        const target = saved.files[Number(button.dataset.remove)];
        await updateWorkspace(key, latest => ({ ...latest, files: latest.files.filter(file => file.url !== target.url) }));
        if (view.isConnected) await renderWorkspace(container, repo, inspect);
      } catch {
        status.textContent = 'Could not remove the file.';
      }
    };
  });
}

function markdownText(value) {
  return String(value ?? '').replaceAll('\r', ' ').replaceAll('\n', ' ').replace(/[\\<>\[\]*_`]/g, '\\$&');
}

export function investigationReport(repo, data) {
  const pr = data.pull_request;
  const item = pr || data.issue;
  const number = item.github_pr_number || item.github_issue_number;
  const quality = data.quality || {};
  const lines = [
    '# ' + (pr ? 'Pull request' : 'Issue') + ' #' + number + ' · ' + markdownText(item.title), '',
    'Repository ' + markdownText(repo.full_name), '',
    'Source ' + repo.url + (pr ? '/pull/' : '/issues/') + number, '',
    'Snapshot ' + markdownText(quality.head_sha || quality.commit_sha || 'Unavailable'), '',
    'Coverage ' + markdownText(quality.completeness || 'Unknown'), '',
  ];
  if (item.body?.trim()) lines.push('## Author description', '', markdownText(item.body.slice(0, 1000)), '');
  if (pr) {
    lines.push('## Changed files', '');
    for (const file of pr.changed_files || []) {
      lines.push('- ' + markdownText(file.file_path) + ' · ' + markdownText(file.change_type) +
        ' (+' + file.additions + ' / −' + file.deletions + ')');
      for (const symbol of file.changed_symbols || []) {
        lines.push('  - ' + markdownText(symbol.symbol_name) + ' · ' + markdownText(symbol.change_type) +
          ' · ' + markdownText(symbol.line_side) + ' lines ' + symbol.start_line + '–' + symbol.end_line);
      }
    }
    lines.push('', '## Downstream impact', '');
    for (const item of data.impact?.categories?.dependency_impact || []) {
      lines.push('- ' + (item.trace || [item.identifier]).map(markdownText).join(' → ') + ' · ' + markdownText(item.evidence));
    }
    const risk = data.risk_assessment || {};
    lines.push('', '## Risk', '', markdownText(risk.risk_level) + ' · ' + markdownText(risk.confidence) + ' confidence');
    lines.push(...(risk.reasons || []).map(reason => '- ' + markdownText(reason)), '', markdownText(risk.disclaimer));
  } else {
    lines.push('## Related files', '');
    for (const file of data.related_files || []) {
      lines.push('- ' + markdownText(file.file) + ' · ' + markdownText(file.confidence) + ' · ' +
        markdownText((file.reasons || []).join('. ')));
    }
  }
  lines.push('', '## Suggested tests', '');
  if (!data.suggested_tests?.length) lines.push('No related tests were identified in this index.');
  for (const test of data.suggested_tests || []) {
    lines.push('- ' + markdownText(test.test_file) + ' · ' + markdownText(test.reason));
  }
  const references = pr ? pr.analysis_snapshot?.related_items : data.related_items;
  if (references?.length) {
    lines.push('', '## Related references', '');
    for (const reference of references) {
      lines.push('- ' + markdownText(reference.type.replaceAll('_', ' ')) + ' #' + markdownText(reference.number));
    }
  }
  lines.push('', '## Limitations', '', 'Test suggestions come from static analysis.');
  lines.push(...(quality.limitations || []).map(limit => '- ' + markdownText(limit)), '');
  return lines.join('\n');
}

export function bindReportActions(container, repo, data) {
  const actions = document.createElement('div');
  actions.className = 'panel-actions report-actions';
  actions.innerHTML = '<button class="btn btn-secondary btn-sm" type="button">Copy report</button>' +
    '<button class="btn btn-secondary btn-sm" type="button">Download Markdown</button><span role="status"></span>';
  const [copy, download] = actions.querySelectorAll('button');
  const status = actions.querySelector('[role="status"]');
  copy.onclick = async () => {
    try {
      await navigator.clipboard.writeText(investigationReport(repo, data));
      status.textContent = 'Report copied.';
    } catch {
      status.textContent = 'Clipboard access failed.';
    }
  };
  download.onclick = () => {
    const url = URL.createObjectURL(new Blob([investigationReport(repo, data)], { type: 'text/markdown' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = 'repora-' + (data.pull_request ? 'pr-' + repo.prNumber : 'issue-' + repo.issueNumber) + '.md';
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  container.querySelector('.view-content')?.prepend(actions);
}
