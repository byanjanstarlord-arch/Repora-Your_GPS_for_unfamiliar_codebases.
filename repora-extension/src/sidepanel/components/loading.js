/**
 * Repora Loading Component
 */

export function renderLoading(container, message = 'Analyzing repository intelligence...') {
  container.innerHTML = `
    <div class="loading-wrapper">
      <div class="spinner"></div>
      <div class="loading-title">Exploring Codebase</div>
      <div class="loading-progress" id="loading-status-text">${message}</div>
      <div style="width: 80%; display: flex; flex-direction: column; gap: 8px; margin-top: 10px;">
        <div class="skeleton-box" style="height: 12px; width: 100%;"></div>
        <div class="skeleton-box" style="height: 12px; width: 85%;"></div>
        <div class="skeleton-box" style="height: 12px; width: 60%;"></div>
      </div>
    </div>
  `;
}

export function updateLoadingStatus(message) {
  const el = document.getElementById('loading-status-text');
  if (el) el.textContent = message;
}
