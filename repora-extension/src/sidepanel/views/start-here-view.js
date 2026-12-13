import { escapeHtml, githubHref } from '../../utils/rendering.js';

/**
 * Repora Start Here View
 * Displays dynamic reading recommendations for unfamiliar codebases.
 */

export function renderStartHereView(container, startHereData, onAskAboutFile) {
  const recommendations = startHereData.recommendations || [];

  if (recommendations.length === 0) {
    container.innerHTML = `
      <div class="view-content">
        <div class="card" style="text-align: center; padding: 24px;">
          <div style="font-size: 24px; margin-bottom: 8px;">🗺️</div>
          <div style="font-weight: 700; font-size: 14px;">Reading Path Generating</div>
          <p style="font-size: 12px; color: var(--text-secondary); margin-top: 4px;">
            No specific reading order could be computed for this repository. Inspect the file tree in Overview.
          </p>
        </div>
      </div>
    `;
    return;
  }

  container.innerHTML = `
    <div class="view-content">
      <div style="margin-bottom: 4px;">
        <h3 style="font-size: 14px; font-weight: 700;">GPS Reading Order</h3>
        <p style="font-size: 12px; color: var(--text-secondary); margin-top: 2px;">
          Read these files in sequence to understand this codebase before modifying any code.
        </p>
      </div>

      <div style="display: flex; flex-direction: column; gap: 10px;">
        ${recommendations.map(rec => `
          <div class="start-here-card">
            <div class="start-rank">${rec.rank}</div>
            <div class="start-body">
              <a href="${githubHref(rec.github_url)}" target="_blank" class="start-file-link" title="Open on GitHub">
                <span>${escapeHtml(rec.file)}</span>
                <span style="font-size: 11px;">↗️</span>
              </a>
              <p class="start-reason">${escapeHtml(rec.reason)}</p>
              <div class="start-meta">
                <span>⏱️ ~${rec.estimated_reading_time || '3 min'}</span>
                <span class="badge ${rec.importance === 'high' ? 'badge-entry' : 'badge-accent'}">
                  ${rec.importance || 'essential'}
                </span>
                <button class="btn btn-secondary btn-sm btn-ask-rec" data-path="${escapeHtml(rec.file)}" style="padding: 2px 7px; margin-left: auto;">
                  💬 Ask AI
                </button>
              </div>
            </div>
          </div>
        `).join('')}
      </div>
    </div>
  `;

  container.querySelectorAll('.btn-ask-rec').forEach(btn => {
    btn.addEventListener('click', () => {
      const filePath = btn.getAttribute('data-path');
      onAskAboutFile(filePath);
    });
  });
}
