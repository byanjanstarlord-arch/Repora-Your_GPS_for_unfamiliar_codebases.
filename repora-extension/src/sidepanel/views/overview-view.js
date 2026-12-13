import { escapeHtml, githubHref, coverageNote } from '../../utils/rendering.js';
/**
 * Repora Overview View
 * Renders repository statistics, technical stack breakdown, and interactive file tree.
 */
import { formatNumber, getLanguageColor } from '../../utils/formatters.js';

export function renderOverviewView(container, overviewData, treeData, inspect) {
  const repo = overviewData.repository;
  const stats = repo.statistics;
  const tech = overviewData.technical;
  const langDist = tech.language_distribution || {};

  container.innerHTML = `
    <div class="view-content">
      <div class="snapshot-label">${escapeHtml(overviewData.branch || repo.default_branch)}
        ${overviewData.commit_sha ? ' · ' + escapeHtml(overviewData.commit_sha.slice(0, 12)) : ''}</div>
      ${coverageNote(overviewData.quality)}
      <!-- Project Type Badge -->
      <div class="card" style="background-color: var(--accent-subtle); border-color: #bfdbfe;">
        <div style="display: flex; align-items: center; justify-content: space-between;">
          <div>
            <div style="font-size: 11px; font-weight: 600; color: var(--accent); text-transform: uppercase;">Project Blueprint</div>
            <div style="font-size: 15px; font-weight: 700; color: var(--text-primary); margin-top: 2px;">
              ${tech.detected_project_type || 'Software Repository'}
            </div>
          </div>
          ${tech.package_manager ? `<span class="badge badge-config">${tech.package_manager}</span>` : ''}
        </div>
        ${repo.description ? `<p style="font-size: 12px; color: var(--text-secondary); margin-top: 6px; line-height: 1.4;">${escapeHtml(repo.description)}</p>` : ''}
      </div>

      <!-- Key Metrics Grid -->
      <div class="stat-grid">
        <div class="stat-card">
          <div class="stat-label">Stars</div>
          <div class="stat-value">⭐ ${formatNumber(stats.stars)}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Forks</div>
          <div class="stat-value">🍴 ${formatNumber(stats.forks)}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Files listed</div>
          <div class="stat-value">📄 ${stats.files_analyzed}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Symbols Detected</div>
          <div class="stat-value">⚡ ${stats.symbols_detected}</div>
        </div>
      </div>

      <!-- Tech Stack & Frameworks -->
      <div class="card">
        <div style="font-weight: 700; font-size: 13px; margin-bottom: 8px;">Technologies & Frameworks</div>
        <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 12px;">
          ${(tech.detected_frameworks && tech.detected_frameworks.length > 0)
            ? tech.detected_frameworks.map(fw => `<span class="badge badge-accent">⚡ ${fw}</span>`).join('')
            : '<span style="font-size: 12px; color: var(--text-secondary);">No third-party framework detected</span>'}
        </div>

        ${Object.entries(overviewData.quality?.framework_evidence || {}).length ? `<details class="evidence-card">
          <summary>Framework evidence</summary><ul>${Object.entries(overviewData.quality.framework_evidence).map(([name, evidence]) =>
            `<li><strong>${escapeHtml(name)}</strong> · ${escapeHtml(evidence[0]?.file)}<div>${escapeHtml(evidence[0]?.evidence)}</div></li>`).join('')}</ul>
        </details>` : ''}
        ${overviewData.quality?.entry_points?.length ? `<details class="evidence-card">
          <summary>Entry points</summary><ul>${overviewData.quality.entry_points.slice(0, 20).map(entry =>
            `<li><button class="text-button" type="button" data-entry="${escapeHtml(entry.file)}">${escapeHtml(entry.file)}</button>
            <div>${escapeHtml(entry.confidence)} · ${escapeHtml(entry.evidence)}</div></li>`).join('')}</ul>
        </details>` : ''}
        <!-- Language Distribution Bar -->
        <div style="font-weight: 600; font-size: 11px; color: var(--text-secondary); margin-bottom: 4px; text-transform: uppercase;">Language Breakdown</div>
        <div class="lang-bar-container">
          ${Object.entries(langDist).map(([lang, pct]) => `
            <div class="lang-bar-segment" style="width: ${pct}%; background-color: ${getLanguageColor(lang)};" title="${lang}: ${pct}%"></div>
          `).join('')}
        </div>
        <div class="lang-legend">
          ${Object.entries(langDist).slice(0, 5).map(([lang, pct]) => `
            <div class="lang-legend-item">
              <span class="lang-dot" style="background-color: ${getLanguageColor(lang)};"></span>
              <span>${lang} (${pct}%)</span>
            </div>
          `).join('')}
        </div>
      </div>

      <!-- Interactive File Tree -->
      <div class="card">
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px;">
          <div style="font-weight: 700; font-size: 13px;">Repository Files</div>
          <span style="font-size: 11px; color: var(--text-secondary);">${stats.files_analyzed} files</span>
        </div>
        <input type="text" class="tree-search-input" id="tree-filter-input" placeholder="Filter files (e.g. models, api, main)..." />
        <div class="tree-container" id="file-tree-root">
          <!-- Tree Nodes Rendered Below -->
        </div>
      </div>
    </div>
  `;

  // Render tree
  const treeContainer = container.querySelector('#file-tree-root');
  const filterInput = container.querySelector('#tree-filter-input');

  container.querySelectorAll('[data-entry]').forEach(button => {
    button.onclick = () => inspect(button.dataset.entry);
  });

  function renderRows(nodes, parent, depth = 0, limit = 100) {
    parent.replaceChildren();
    for (const node of nodes.slice(0, limit)) {
      if (node.type === 'directory') {
        const details = document.createElement('details');
        details.className = 'tree-directory';
        const label = document.createElement('summary');
        label.textContent = node.name;
        const children = document.createElement('div');
        details.append(label, children);
        details.addEventListener('toggle', () => {
          if (details.open && !children.hasChildNodes()) renderRows(node.children, children, depth + 1);
        });
        parent.append(details);
      } else {
        const row = document.createElement('div');
        row.className = 'tree-node file';
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'text-button tree-file-button';
        button.textContent = node.label || node.name;
        button.title = node.path;
        button.onclick = () => inspect(node.path);
        row.append(button);
        const href = githubHref(node.github_url);
        if (href) row.insertAdjacentHTML('beforeend', `<a class="btn-icon" href="${href}" target="_blank" rel="noopener noreferrer" aria-label="Open on GitHub">↗</a>`);
        parent.append(row);
      }
    }
    if (nodes.length > limit) {
      const more = document.createElement('button');
      more.type = 'button';
      more.className = 'btn btn-secondary btn-sm';
      more.textContent = 'Show more (' + limit + ' of ' + nodes.length + ')';
      more.onclick = () => renderRows(nodes, parent, depth, limit + 100);
      parent.append(more);
    }
  }

  const root = treeData?.tree?.children || [];
  renderRows(root, treeContainer);
  let timer;
  filterInput.addEventListener('input', () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      const query = filterInput.value.trim().toLowerCase();
      if (!query) {
        renderRows(root, treeContainer);
        return;
      }
      const matches = [];
      const stack = [...root].reverse();
      while (stack.length && matches.length < 500) {
        const node = stack.pop();
        if (node.type === 'directory') {
          for (let index = node.children.length - 1; index >= 0; index--) stack.push(node.children[index]);
        } else if (node.path.toLowerCase().includes(query)) {
          matches.push({ ...node, label: node.path });
        }
      }
      renderRows(matches, treeContainer);
      if (!matches.length) treeContainer.textContent = 'No paths match this filter.';
      else if (stack.length) treeContainer.append('Showing the first 500 matching paths.');
    }, 250);
  });
}
