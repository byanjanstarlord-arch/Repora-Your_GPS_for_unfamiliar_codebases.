import { escapeHtml } from '../../utils/rendering.js';

/**
 * Repora Errors & Empty State Components
 */

export function renderEmptyState(container, title, description, buttonLabel = null, buttonAction = null) {
  container.innerHTML = `
    <div class="empty-state-wrapper">
      <div class="empty-icon">🧭</div>
      <h2 class="empty-title">${escapeHtml(title)}</h2>
      <p class="empty-description">${escapeHtml(description)}</p>
      ${buttonLabel ? `<button class="btn btn-primary" id="empty-state-btn">${escapeHtml(buttonLabel)}</button>` : ''}
    </div>
  `;

  if (buttonLabel && buttonAction) {
    const btn = container.querySelector('#empty-state-btn');
    if (btn) btn.addEventListener('click', buttonAction);
  }
}

export function renderNonRepoState(container) {
  renderEmptyState(
    container,
    'Explore Any GitHub Repo',
    'Open a public GitHub repository to start exploring architecture, entry points, and symbols with Repora.',
    'Open GitHub',
    () => {
      window.open('https://github.com/trending', '_blank');
    }
  );
}

export function renderDetectedReady(container, repoData, onAnalyze) {
  container.innerHTML = `
    <div class="empty-state-wrapper">
      <div class="empty-icon">📦</div>
      <h2 class="empty-title">${repoData.owner}/${repoData.repository}</h2>
      <p class="empty-description">Repository detected. Click below to analyze files, generate architecture maps, and build your GPS reading guide.</p>
      <button class="btn btn-primary" id="btn-analyze-repo" style="padding: 10px 20px; font-size: 14px;">
        🔍 Analyze Repository
      </button>
      <div style="font-size: 11px; color: var(--text-secondary); margin-top: 8px;">
        Repora excludes likely secrets and analyzes only public repository code.
      </div>
    </div>
  `;

  const btn = container.querySelector('#btn-analyze-repo');
  if (btn) btn.addEventListener('click', onAnalyze);
}

export function renderErrorState(container, title, message, onRetry = null) {
  container.innerHTML = `
    <div class="empty-state-wrapper">
      <div class="empty-icon">⚠️</div>
      <h2 class="empty-title" style="color: var(--danger);">${escapeHtml(title)}</h2>
      <p class="empty-description">${escapeHtml(message)}</p>
      ${onRetry ? `<button class="btn btn-secondary" id="btn-error-retry">Try Again</button>` : ''}
    </div>
  `;

  if (onRetry) {
    const btn = container.querySelector('#btn-error-retry');
    if (btn) btn.addEventListener('click', onRetry);
  }
}
