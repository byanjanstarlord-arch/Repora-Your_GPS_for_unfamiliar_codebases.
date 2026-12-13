/**
 * Repora v0.2 Test Intelligence View
 * Displays suggested regression tests, match rationale, confidence ratings,
 * and test gap warnings for modified or core modules.
 */

export function renderTestView(container, testData, onInspectFile, onAskAi) {
  container.innerHTML = '';

  const wrapper = document.createElement('div');
  wrapper.className = 'view-content';

  const tests = testData?.suggested_tests || testData || [];
  const missingCoverage = testData?.missing_coverage || [];

  // 1. Header Card
  const headerCard = document.createElement('div');
  headerCard.className = 'card';
  headerCard.style.padding = '12px 14px';
  headerCard.innerHTML = `
    <div style="display: flex; align-items: center; justify-content: space-between;">
      <h2 style="font-size: 13px; font-weight: 700; color: var(--text-primary); display: flex; align-items: center; gap: 6px;">
        <span>🧪</span> Test Intelligence & Regression Discovery
      </h2>
      <span class="badge badge-accent">${tests.length} Suggested Tests</span>
    </div>
    <div style="font-size: 11px; color: var(--text-secondary); margin-top: 4px;">
      Heuristic discovery linking changed or candidate code to existing test suites.
    </div>
  `;
  wrapper.appendChild(headerCard);

  // 2. Missing Coverage Warning if applicable
  if (missingCoverage.length > 0) {
    const warnBox = document.createElement('div');
    warnBox.className = 'cycle-warning-banner';
    warnBox.style.backgroundColor = '#fffbeb';
    warnBox.style.borderColor = '#fde68a';
    warnBox.style.color = '#92400e';
    warnBox.innerHTML = `
      <div style="display: flex; align-items: center; gap: 6px; font-weight: 700; font-size: 12px;">
        <span>⚠️</span> Potential Test Gap Detected (${missingCoverage.length} files)
      </div>
      <div style="font-size: 11px; line-height: 1.4;">
        The following modified or core files have no directly associated test suites:
      </div>
      <div style="display: flex; flex-wrap: wrap; gap: 4px; margin-top: 4px;">
        ${missingCoverage.map(f => `<span class="badge badge-entry" style="font-family: var(--font-mono); font-size: 10px;">${escapeHtml(f)}</span>`).join('')}
      </div>
    `;
    wrapper.appendChild(warnBox);
  }

  // 3. Suggested Tests List
  const testsSection = document.createElement('div');
  testsSection.innerHTML = `
    <div style="margin-top: 4px; margin-bottom: 8px;">
      <h3 style="font-size: 12px; font-weight: 700; text-transform: uppercase; color: var(--text-secondary); letter-spacing: 0.5px;">
        🎯 Suggested Test Suites (${tests.length})
      </h3>
    </div>
  `;

  if (tests.length === 0) {
    const emptyBox = document.createElement('div');
    emptyBox.className = 'empty-state-wrapper';
    emptyBox.style.padding = '20px 10px';
    emptyBox.innerHTML = `
      <div class="empty-icon">🧪</div>
      <div class="empty-title">No Matching Tests Found</div>
      <div class="empty-description">No test files matching the analyzed symbols or module paths were detected. Consider adding new tests.</div>
    `;
    testsSection.appendChild(emptyBox);
  } else {
    const list = document.createElement('div');
    list.style.display = 'flex';
    list.style.flexDirection = 'column';
    list.style.gap = '8px';

    tests.forEach((st, idx) => {
      const card = document.createElement('div');
      card.className = 'test-intelligence-card';

      const confClass = st.confidence === 'High' ? 'badge-conf-high' :
                        st.confidence === 'Medium' ? 'badge-conf-medium' : 'badge-conf-low';

      card.innerHTML = `
        <div class="test-header">
          <div style="display: flex; align-items: center; gap: 6px; min-width: 0;">
            <span style="font-weight: 700; font-size: 11px; color: var(--text-secondary);">#${idx + 1}</span>
            <a href="#" class="test-path file-link" data-path="${escapeHtml(st.test_file)}">${escapeHtml(st.test_file)}</a>
          </div>
          <span class="badge ${confClass}">${st.confidence} Confidence</span>
        </div>
        <div class="test-reasons">
          <strong>Match Signal:</strong> ${escapeHtml(st.reason || 'Filename or symbol correlation')}
        </div>
        <div style="display: flex; gap: 6px; margin-top: 4px;">
          <button class="btn btn-secondary btn-sm btn-ask-test-ai" data-path="${escapeHtml(st.test_file)}" style="font-size: 10px; padding: 2px 8px;">
            💬 Ask AI How to Run / Extend
          </button>
        </div>
      `;

      card.querySelector('.file-link')?.addEventListener('click', (e) => {
        e.preventDefault();
        if (onInspectFile) onInspectFile(st.test_file);
      });

      card.querySelector('.btn-ask-test-ai')?.addEventListener('click', () => {
        if (onAskAi) onAskAi(`Explain test suite ${st.test_file}. What scenarios does it cover, how should it be executed, and what new assertions are recommended for recent changes?`);
      });

      list.appendChild(card);
    });
    testsSection.appendChild(list);
  }
  wrapper.appendChild(testsSection);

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
