import { escapeHtml, evidenceLinks, coverageNote, githubHref } from '../../utils/rendering.js';

/**
 * Repora v0.2 Issue Intelligence View
 * Displays issue metadata, multi-signal ranked related files, affected symbols,
 * suggested tests, and AI change plan generator.
 */

export function renderIssueView(container, issueData, onAskAi, onGeneratePlan, onInspectFile) {
  container.innerHTML = '';

  const wrapper = document.createElement('div');
  wrapper.className = 'view-content';

  if (!issueData || !issueData.issue) {
    wrapper.innerHTML = `
      <div class="empty-state-wrapper">
        <div class="empty-icon">🎯</div>
        <div class="empty-title">No Issue Data Found</div>
        <div class="empty-description">Navigate to any GitHub issue to see related files, affected symbols, and change intelligence.</div>
      </div>
    `;
    container.appendChild(wrapper);
    return;
  }

  const issue = issueData.issue;
  const overallConfidence = issueData.overall_confidence || 'Medium';
  const relatedFiles = issueData.related_files || [];
  const suggestedTests = issueData.suggested_tests || [];

  const confBadgeClass = overallConfidence === 'High' ? 'badge-conf-high' :
                         overallConfidence === 'Medium' ? 'badge-conf-medium' : 'badge-conf-low';

  // 1. Issue Header
  const headerCard = document.createElement('div');
  headerCard.className = 'issue-header-card';
  headerCard.innerHTML = `
    <div style="display: flex; align-items: center; justify-content: space-between; gap: 8px;">
      <span class="issue-number-badge">Issue #${issue.github_issue_number}</span>
      <span class="badge ${confBadgeClass}">${overallConfidence} Confidence</span>
    </div>
    <div class="issue-title">${escapeHtml(issue.title)}</div>
    <div class="issue-meta-row">
      <span>👤 ${escapeHtml(issue.author || 'unknown')}</span>
      <span>•</span>
      <span class="badge ${issue.state === 'open' ? 'badge-success' : 'badge-entry'}">${escapeHtml(issue.state.toUpperCase())}</span>
      ${issue.labels && issue.labels.length > 0 ? `
        <span>•</span>
        <span>🏷️ ${issue.labels.map(l => `<span class="badge badge-secondary" style="font-size: 10px;">${escapeHtml(l)}</span>`).join(' ')}</span>
      ` : ''}
    </div>
    <div style="display: flex; gap: 8px; margin-top: 6px;">
      <button class="btn btn-primary btn-sm" id="btn-issue-plan" style="flex: 1;">⚡ Generate Change Plan</button>
      <button class="btn btn-secondary btn-sm" id="btn-issue-ask-ai" style="flex: 1;">💬 Ask AI About Issue</button>
    </div>
  `;
  wrapper.appendChild(headerCard);
  wrapper.insertAdjacentHTML('beforeend', coverageNote(issueData.quality));
  const context = Object.entries(issueData.context || {});
  const related = (issueData.related_items || []).filter(item => githubHref(item.github_url));
  if (context.length || related.length) {
    wrapper.insertAdjacentHTML('beforeend', `<details class="card evidence-card">
      <summary>Issue context · ${issueData.comments_analyzed || 0} comments reviewed</summary>
      ${context.map(([label, value]) => `<h4>${escapeHtml(label.replaceAll('_', ' '))}</h4><p class="answer-text">${escapeHtml(value)}</p>`).join('')}
      ${related.map(item => `<p><a href="${githubHref(item.github_url)}" target="_blank" rel="noopener noreferrer">
        ${escapeHtml(item.type.replaceAll('_', ' '))} #${escapeHtml(item.number)}</a></p>`).join('')}
    </details>`);
  }

  // Change Plan Container (populated on click)
  const planContainer = document.createElement('div');
  planContainer.id = 'issue-ai-plan-container';
  planContainer.style.display = 'none';
  wrapper.appendChild(planContainer);

  // 2. Related Files Section
  const filesSection = document.createElement('div');
  filesSection.innerHTML = `
    <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px;">
      <h3 style="font-size: 12px; font-weight: 700; text-transform: uppercase; color: var(--text-secondary); letter-spacing: 0.5px;">
        📁 Predicted Related Files (${relatedFiles.length})
      </h3>
    </div>
  `;

  if (relatedFiles.length === 0) {
    const emptyFiles = document.createElement('div');
    emptyFiles.className = 'card';
    emptyFiles.style.padding = '12px';
    emptyFiles.style.fontSize = '12px';
    emptyFiles.style.color = 'var(--text-secondary)';
    emptyFiles.textContent = 'No high-confidence file matches detected in the issue description.';
    filesSection.appendChild(emptyFiles);
  } else {
    const filesList = document.createElement('div');
    filesList.style.display = 'flex';
    filesList.style.flexDirection = 'column';
    filesList.style.gap = '8px';

    relatedFiles.forEach((rf, idx) => {
      const item = document.createElement('div');
      item.className = 'issue-ranked-item';

      const fileConfClass = rf.confidence === 'High' ? 'badge-conf-high' :
                            rf.confidence === 'Medium' ? 'badge-conf-medium' : 'badge-conf-low';

      item.innerHTML = `
        <div class="issue-ranked-header">
          <div style="display: flex; align-items: center; gap: 6px; min-width: 0;">
            <span style="font-weight: 700; font-size: 11px; color: var(--text-secondary);">#${idx + 1}</span>
            <a href="#" class="issue-file-path file-link" data-path="${escapeHtml(rf.file)}">${escapeHtml(rf.file)}</a>
          </div>
          <span class="badge ${fileConfClass}">${rf.confidence}</span>
        </div>
        ${rf.reasons && rf.reasons.length > 0 ? `
          <div style="display: flex; flex-wrap: wrap; gap: 4px;">
            ${rf.reasons.map(r => `<span class="issue-reason-pill">🔍 ${escapeHtml(r)}</span>`).join('')}
          </div>
        ` : ''}
        ${rf.matched_symbols && rf.matched_symbols.length > 0 ? `
          <div style="font-size: 11px; color: var(--text-secondary); display: flex; flex-direction: column; gap: 3px;">
            <span>Matched Symbols:</span>
            <div class="symbol-tag-list">
              ${rf.matched_symbols.map(s => `<span class="symbol-tag">${escapeHtml(s.name)} <span style="color: var(--text-secondary); font-size: 9px;">(${escapeHtml(s.type)})</span></span>`).join('')}
            </div>
          </div>
        ` : ''}
      `;

      item.querySelector('.file-link')?.addEventListener('click', (e) => {
        e.preventDefault();
        if (onInspectFile) onInspectFile(rf.file);
      });

      filesList.appendChild(item);
    });
    filesSection.appendChild(filesList);
  }
  wrapper.appendChild(filesSection);

  // 3. Suggested Tests Section
  const testSection = document.createElement('div');
  testSection.innerHTML = `
    <div style="display: flex; align-items: center; justify-content: space-between; margin-top: 6px; margin-bottom: 8px;">
      <h3 style="font-size: 12px; font-weight: 700; text-transform: uppercase; color: var(--text-secondary); letter-spacing: 0.5px;">
        🧪 Suggested Tests (${suggestedTests.length})
      </h3>
    </div>
  `;

  if (suggestedTests.length === 0) {
    const emptyTests = document.createElement('div');
    emptyTests.className = 'card';
    emptyTests.style.padding = '12px';
    emptyTests.style.fontSize = '12px';
    emptyTests.style.color = 'var(--text-secondary)';
    emptyTests.textContent = 'No matching regression test files found in repository.';
    testSection.appendChild(emptyTests);
  } else {
    const testList = document.createElement('div');
    testList.style.display = 'flex';
    testList.style.flexDirection = 'column';
    testList.style.gap = '6px';

    suggestedTests.forEach(st => {
      const tCard = document.createElement('div');
      tCard.className = 'card';
      tCard.style.padding = '10px 12px';
      tCard.innerHTML = `
        <div style="display: flex; align-items: center; justify-content: space-between; gap: 6px;">
          <span style="font-family: var(--font-mono); font-size: 11px; font-weight: 600; color: #6b21a8;">${escapeHtml(st.test_file)}</span>
          <span class="badge ${st.confidence === 'High' ? 'badge-conf-high' : 'badge-conf-medium'}">${st.confidence}</span>
        </div>
        <div style="font-size: 11px; color: var(--text-secondary); margin-top: 4px;">
          ${escapeHtml(st.reason || 'Matches modified symbol or module path')}
        </div>
      `;
      testList.appendChild(tCard);
    });
    testSection.appendChild(testList);
  }
  wrapper.appendChild(testSection);

  // Bind Buttons
  wrapper.querySelector('#btn-issue-ask-ai')?.addEventListener('click', () => {
    if (onAskAi) {
      onAskAi(`Explain issue #${issue.github_issue_number}: "${issue.title}". Which files and symbols should be checked first, and what potential side effects should be guarded against?`);
    }
  });

  wrapper.querySelector('#btn-issue-plan')?.addEventListener('click', async (e) => {
    const btn = e.currentTarget;
    btn.disabled = true;
    btn.textContent = 'Generating Plan...';

    planContainer.style.display = 'block';
    planContainer.innerHTML = `
      <div class="ai-plan-wrapper">
        <div class="loading-wrapper" style="padding: 16px;">
          <div class="spinner" style="width: 24px; height: 24px;"></div>
          <div style="font-size: 12px; color: var(--text-secondary); margin-top: 6px;">Constructing evidence-grounded change plan...</div>
        </div>
      </div>
    `;

    try {
      const plan = await onGeneratePlan(issue.id || issue.github_issue_number);
      renderChangePlan(planContainer, plan);
    } catch (err) {
      planContainer.innerHTML = `
        <div class="ai-plan-wrapper" style="border-color: var(--danger-subtle);">
          <div style="color: var(--danger); font-size: 12px; font-weight: 600;">Failed to generate plan</div>
          <div style="color: var(--text-secondary); font-size: 11px;">${escapeHtml(err.message)}</div>
        </div>
      `;
    } finally {
      btn.disabled = false;
      btn.textContent = '⚡ Re-generate Change Plan';
    }
  });

  container.appendChild(wrapper);
}

function renderChangePlan(container, plan) {
  container.innerHTML = `
    <section class="card evidence-card">
      <h3>Issue investigation plan</h3>
      <p class="answer-text">${escapeHtml(plan.plan)}</p>
      <div class="panel-actions">${evidenceLinks(plan.evidence)}</div>
    </section>`;
}
