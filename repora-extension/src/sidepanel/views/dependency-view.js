/**
 * Repora v0.2 Dependency & Cycle Explorer View
 * Displays circular dependency warnings, cycle paths (A -> B -> C -> A),
 * High Fan-In (architectural cores) and High Fan-Out (high coupling) metrics.
 */

export function renderDependencyView(container, depData, onInspectFile, onInspectImpact, onAskAi) {
  container.innerHTML = '';

  const wrapper = document.createElement('div');
  wrapper.className = 'view-content';

  if (!depData) {
    wrapper.innerHTML = `
      <div class="empty-state-wrapper">
        <div class="empty-icon">🔄</div>
        <div class="empty-title">No Dependency Data Available</div>
        <div class="empty-description">Dependency intelligence is computed upon repository analysis.</div>
      </div>
    `;
    container.appendChild(wrapper);
    return;
  }

  const cycles = depData.cycles || [];
  const hasCycles = cycles.length > 0;
  const fanIn = depData.high_fan_in || [];
  const fanOut = depData.high_fan_out || [];

  // 1. Header Overview Card
  const headerCard = document.createElement('div');
  headerCard.className = 'card';
  headerCard.style.padding = '12px 14px';
  headerCard.innerHTML = `
    <div style="display: flex; align-items: center; justify-content: space-between;">
      <h2 style="font-size: 13px; font-weight: 700; color: var(--text-primary); display: flex; align-items: center; gap: 6px;">
        <span>🔄</span> Dependency & Architecture Metrics
      </h2>
      <div style="display: flex; align-items: center; gap: 6px;">
        <button class="btn btn-secondary btn-sm" id="btn-open-visual-graph" style="font-size: 11px; padding: 2px 8px;">🕸️ Visual Graph</button>
        <span class="badge ${hasCycles ? 'badge-risk-critical' : 'badge-success'}">
          ${hasCycles ? `${cycles.length} Cycles Detected` : 'No Cycles Detected'}
        </span>
      </div>
    </div>
  `;
  headerCard.querySelector('#btn-open-visual-graph')?.addEventListener('click', () => {
    const archTab = document.querySelector('.nav-tab[data-tab="architecture"]');
    if (archTab) archTab.click();
  });
  wrapper.appendChild(headerCard);

  // 2. Circular Dependency Banner
  if (hasCycles) {
    const cycleAlert = document.createElement('div');
    cycleAlert.className = 'cycle-warning-banner';
    cycleAlert.innerHTML = `
      <div style="display: flex; align-items: center; gap: 6px; font-weight: 700; font-size: 12px;">
        <span>⚠️</span> Circular Dependency Risk Found (${cycles.length})
      </div>
      <div style="font-size: 11px; line-height: 1.4;">
        Circular dependencies cause tight coupling, unexpected import-time side effects, and make isolated refactoring difficult.
      </div>
      <div style="display: flex; flex-direction: column; gap: 6px; margin-top: 4px;">
        ${cycles.map((c, i) => `
          <div class="cycle-chain-box">
            <strong>Cycle #${i + 1} (${c.files_count || 0} files):</strong><br/>
            ${(c.path || c).map(p => escapeHtml(p)).join(' &rarr; ')}
          </div>
        `).join('')}
      </div>
    `;
    wrapper.appendChild(cycleAlert);
  } else {
    const cleanBox = document.createElement('div');
    cleanBox.className = 'card';
    cleanBox.style.padding = '12px';
    cleanBox.style.backgroundColor = '#f0fdf4';
    cleanBox.style.borderColor = '#bbf7d0';
    cleanBox.innerHTML = `
      <div style="display: flex; align-items: center; gap: 8px; color: #166534; font-size: 12px; font-weight: 600;">
        <span>✅</span> No circular imports found in the indexed relationships.
      </div>
    `;
    wrapper.appendChild(cleanBox);
  }

  // 3. High Fan-In (Core files / Highest Blast Radius)
  const fanInCard = document.createElement('div');
  fanInCard.className = 'fan-metric-card';
  fanInCard.innerHTML = `
    <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px;">
      <div>
        <h3 style="font-size: 12px; font-weight: 700; text-transform: uppercase; color: var(--text-secondary); letter-spacing: 0.5px;">
          📌 High Fan-In Modules (Core Hubs)
        </h3>
        <p style="font-size: 11px; color: var(--text-muted); margin-top: 2px;">
          Most imported files in repository. Modifying these has the highest blast radius.
        </p>
      </div>
    </div>
  `;

  if (fanIn.length === 0) {
    fanInCard.innerHTML += `<div style="font-size: 11px; color: var(--text-muted); padding: 6px 0;">No high fan-in nodes recorded.</div>`;
  } else {
    const list = document.createElement('div');
    list.style.display = 'flex';
    list.style.flexDirection = 'column';

    fanIn.forEach(item => {
      const p = item.file || item.path || item;
      const count = item.count || item.fan_in || 0;

      const row = document.createElement('div');
      row.className = 'fan-file-row';
      row.innerHTML = `
        <div style="display: flex; align-items: center; gap: 6px; min-width: 0;">
          <a href="#" class="file-link" data-path="${escapeHtml(p)}" style="font-family: var(--font-mono); font-size: 11px; color: var(--accent); overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">
            ${escapeHtml(p)}
          </a>
        </div>
        <div style="display: flex; align-items: center; gap: 6px; flex-shrink: 0;">
          <span class="fan-count-pill" title="${count} modules depend on this">${count} dependents</span>
          <button class="btn btn-secondary btn-sm btn-fan-impact" data-path="${escapeHtml(p)}" style="font-size: 10px; padding: 2px 6px;">Impact</button>
        </div>
      `;

      row.querySelector('.file-link')?.addEventListener('click', (e) => {
        e.preventDefault();
        if (onInspectFile) onInspectFile(p);
      });

      row.querySelector('.btn-fan-impact')?.addEventListener('click', () => {
        if (onInspectImpact) onInspectImpact(p);
      });

      list.appendChild(row);
    });
    fanInCard.appendChild(list);
  }
  wrapper.appendChild(fanInCard);

  // 4. High Fan-Out (Coupled Modules)
  const fanOutCard = document.createElement('div');
  fanOutCard.className = 'fan-metric-card';
  fanOutCard.innerHTML = `
    <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px;">
      <div>
        <h3 style="font-size: 12px; font-weight: 700; text-transform: uppercase; color: var(--text-secondary); letter-spacing: 0.5px;">
          🌲 High Fan-Out Modules (Heavily Coupled)
        </h3>
        <p style="font-size: 11px; color: var(--text-muted); margin-top: 2px;">
          Files that import many internal modules. Sensitive to multiple upstream changes.
        </p>
      </div>
    </div>
  `;

  if (fanOut.length === 0) {
    fanOutCard.innerHTML += `<div style="font-size: 11px; color: var(--text-muted); padding: 6px 0;">No high fan-out nodes recorded.</div>`;
  } else {
    const list = document.createElement('div');
    list.style.display = 'flex';
    list.style.flexDirection = 'column';

    fanOut.forEach(item => {
      const p = item.file || item.path || item;
      const count = item.count || item.fan_out || 0;

      const row = document.createElement('div');
      row.className = 'fan-file-row';
      row.innerHTML = `
        <div style="display: flex; align-items: center; gap: 6px; min-width: 0;">
          <a href="#" class="file-link" data-path="${escapeHtml(p)}" style="font-family: var(--font-mono); font-size: 11px; color: var(--text-primary); overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">
            ${escapeHtml(p)}
          </a>
        </div>
        <div style="display: flex; align-items: center; gap: 6px; flex-shrink: 0;">
          <span class="fan-count-pill" style="color: #6366f1;" title="Imports ${count} modules">${count} imports</span>
          <button class="btn btn-secondary btn-sm btn-fan-impact" data-path="${escapeHtml(p)}" style="font-size: 10px; padding: 2px 6px;">Impact</button>
        </div>
      `;

      row.querySelector('.file-link')?.addEventListener('click', (e) => {
        e.preventDefault();
        if (onInspectFile) onInspectFile(p);
      });

      row.querySelector('.btn-fan-impact')?.addEventListener('click', () => {
        if (onInspectImpact) onInspectImpact(p);
      });

      list.appendChild(row);
    });
    fanOutCard.appendChild(list);
  }
  wrapper.appendChild(fanOutCard);

  container.appendChild(wrapper);
}

function escapeHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}
