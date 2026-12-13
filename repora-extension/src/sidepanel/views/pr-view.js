import { escapeHtml, evidenceLinks, coverageNote, githubHref } from '../../utils/rendering.js';

/**
 * Repora v0.2 Pull Request Impact View
 * Displays PR metadata, explainable risk assessment, changed files with diff stats & patches,
 * changed symbols, and AI PR impact summary.
 */

export function renderPRView(container, prData, onAskAi, onGenerateSummary, onInspectFile, onInspectImpact, onLoadPatch) {
  container.innerHTML = '';

  const wrapper = document.createElement('div');
  wrapper.className = 'view-content';

  if (!prData || !prData.pull_request) {
    wrapper.innerHTML = `
      <div class="empty-state-wrapper">
        <div class="empty-icon">🔀</div>
        <div class="empty-title">No Pull Request Data Found</div>
        <div class="empty-description">Navigate to any GitHub pull request to see changed symbols, risk score, and downstream impact.</div>
      </div>
    `;
    container.appendChild(wrapper);
    return;
  }

  const pr = prData.pull_request;
  const risk = prData.risk_assessment || {};
  const changedFiles = pr.changed_files || [];
  const changedSymbols = changedFiles.flatMap(file => (file.changed_symbols || []).map(symbol => ({ ...symbol, file: file.file_path })));
  const riskLevel = risk.risk_level || 'unknown';

  const riskBadgeClass = riskLevel === 'critical' ? 'badge-risk-critical' :
                         riskLevel === 'high' ? 'badge-risk-high' :
                         riskLevel === 'medium' ? 'badge-risk-medium' : 'badge-risk-low';

  // 1. PR Header
  const headerCard = document.createElement('div');
  headerCard.className = 'issue-header-card';
  headerCard.innerHTML = `
    <div style="display: flex; align-items: center; justify-content: space-between; gap: 8px;">
      <span class="issue-number-badge">PR #${pr.github_pr_number}</span>
      <span class="badge ${pr.state === 'open' ? 'badge-success' : 'badge-secondary'}">${escapeHtml(pr.state.toUpperCase())}</span>
    </div>
    <div class="issue-title">${escapeHtml(pr.title)}</div>
    <div class="issue-meta-row">
      <span>👤 ${escapeHtml(pr.author || 'unknown')}</span>
      <span>•</span>
      <span style="font-family: var(--font-mono);">${escapeHtml(pr.base_branch || 'main')} &larr; ${escapeHtml(pr.head_branch || '')}</span>
    </div>
    <div style="display: flex; align-items: center; gap: 12px; margin-top: 4px; font-size: 11px;">
      <span class="diff-stat">
        <span class="diff-add">+${pr.additions || 0}</span>
        <span class="diff-del">-${pr.deletions || 0}</span>
      </span>
      <span>•</span>
      <span>${prData.changed_files_count || changedFiles.length} files changed</span>
      <span>•</span>
      <span>${prData.changed_symbols_count || changedSymbols.length} symbols modified</span>
    </div>
    <div style="display: flex; gap: 8px; margin-top: 8px;">
      <button class="btn btn-primary btn-sm" id="btn-pr-summary" style="flex: 1;">⚡ AI Impact Summary</button>
      <button class="btn btn-secondary btn-sm" id="btn-pr-ask-ai" style="flex: 1;">💬 Ask AI About PR</button>
    </div>
  `;
  wrapper.appendChild(headerCard);
  wrapper.insertAdjacentHTML('beforeend', coverageNote(prData.quality));
  const snapshot = pr.analysis_snapshot || {};
  const contextLinks = [...(snapshot.related_items || []).map(item => ({ url: item.github_url, label: '#' + item.number })),
    ...(snapshot.reviews || []).map(review => ({ url: review.url, label: review.state })),
    ...(snapshot.review_comments || []).map(comment => ({ url: comment.url, label: comment.path }))];
  wrapper.insertAdjacentHTML('beforeend', `<details class="card evidence-card">
    <summary>Commits and review context</summary>
    <p>Merge base ${escapeHtml(snapshot.merge_base_sha?.slice(0, 12))} · Head ${escapeHtml(snapshot.head_sha?.slice(0, 12))}</p>
    <p>${escapeHtml((snapshot.labels || []).join(', '))}</p>
    <ul>${(snapshot.commits || []).slice(0, 20).map(commit => `<li><code>${escapeHtml(commit.sha?.slice(0, 12))}</code> ${escapeHtml(commit.subject)}</li>`).join('')}</ul>
    ${contextLinks.slice(0, 30).filter(item => githubHref(item.url)).map(item => `<p>
      <a href="${githubHref(item.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(item.label)}</a></p>`).join('')}
  </details>`);

  // AI Summary Drawer Container
  const summaryContainer = document.createElement('div');
  summaryContainer.id = 'pr-ai-summary-container';
  summaryContainer.style.display = 'none';
  wrapper.appendChild(summaryContainer);

  // 2. Explainable Risk Hero Card
  const riskCard = document.createElement('div');
  riskCard.className = 'pr-risk-hero';
  riskCard.style.backgroundColor = riskLevel === 'critical' ? '#fff1f2' :
                                  riskLevel === 'high' ? '#fff7ed' :
                                  riskLevel === 'medium' ? '#fefce8' : '#f0fdf4';
  riskCard.innerHTML = `
    <div class="risk-level-row">
      <div style="display: flex; align-items: center; gap: 8px;">
        <span style="font-size: 14px;">🛡️</span>
        <span style="font-size: 13px; font-weight: 700; color: var(--text-primary);">Change Risk Assessment</span>
      </div>
      <span class="badge ${riskBadgeClass}">${escapeHtml(riskLevel.toUpperCase())} RISK</span>
    </div>

    <p>Confidence ${escapeHtml(risk.confidence || "unknown")}</p>
    ${risk.reasons && risk.reasons.length > 0 ? `
      <div>
        <span style="font-size: 11px; font-weight: 700; text-transform: uppercase; color: var(--text-secondary);">Explainable Factors:</span>
        <ul class="risk-reasons-list" style="margin-top: 4px;">
          ${risk.reasons.map(r => `<li>${escapeHtml(r)}</li>`).join('')}
        </ul>
      </div>
    ` : ''}

    ${risk.disclaimer ? `
      <div style="font-size: 10px; color: var(--text-muted); line-height: 1.4; border-top: 1px solid rgba(0,0,0,0.06); padding-top: 6px;">
        ⚠️ ${escapeHtml(risk.disclaimer)}
      </div>
    ` : ''}
  `;
  wrapper.appendChild(riskCard);

  // 3. Changed Files Section
  const filesSection = document.createElement('div');
  filesSection.innerHTML = `
    <div style="display: flex; align-items: center; justify-content: space-between; margin-top: 4px; margin-bottom: 8px;">
      <h3 style="font-size: 12px; font-weight: 700; text-transform: uppercase; color: var(--text-secondary); letter-spacing: 0.5px;">
        📝 Changed Files (${changedFiles.length})
      </h3>
      <div style="display: flex; gap: 4px;" id="file-filter-chips">
        <button type="button" class="chip active" data-filter="all">All</button>
        <button type="button" class="chip" data-filter="source">Source</button>
        <button type="button" class="chip" data-filter="tests">Tests</button>
      </div>
    </div>
  `;

  const filesContainer = document.createElement('div');
  filesContainer.style.display = 'flex';
  filesContainer.style.flexDirection = 'column';
  filesContainer.style.gap = '8px';

  function renderFileList(filter = 'all', limit = 30) {
    filesContainer.innerHTML = '';

    const filtered = changedFiles.filter(f => {
      if (filter === 'tests') return f.is_test;
      if (filter === 'source') return !f.is_test && !f.is_config && !f.is_generated;
      return true;
    });

    if (filtered.length === 0) {
      filesContainer.innerHTML = `<div class="card" style="padding: 10px; font-size: 11px; color: var(--text-secondary);">No files match this filter.</div>`;
      return;
    }

    filtered.slice(0, limit).forEach(file => {
      const fCard = document.createElement('div');
      fCard.className = 'pr-file-card';

      const changeBadge = file.change_type === 'added' ? '<span class="badge badge-success">Added</span>' :
                          file.change_type === 'deleted' ? '<span class="badge badge-danger">Deleted</span>' :
                          `<span class="badge badge-entry">${escapeHtml(file.change_type)}</span>`;

      fCard.innerHTML = `
        <div class="pr-file-header">
          ${file.change_type === 'added' || file.analysis_status === 'excluded' || !prData.analysis_id
            ? `<span class="pr-file-path">${escapeHtml(file.file_path)}</span>`
            : `<button type="button" class="pr-file-path file-link text-button">${escapeHtml(file.file_path)}</button>`}
          <div style="display: flex; align-items: center; gap: 6px;">
            ${changeBadge}
            <span class="diff-stat">
              <span class="diff-add">+${file.additions}</span>
              <span class="diff-del">-${file.deletions}</span>
            </span>
          </div>
        </div>

        ${file.previous_path ? `<p>Previous path <code>${escapeHtml(file.previous_path)}</code></p>` : ''}
        <p>${escapeHtml((file.analysis_status || '').replaceAll('_', ' '))}</p>
        <div style="display: flex; align-items: center; justify-content: space-between; margin-top: 4px;">
          <button ${file.change_type === 'added' || file.analysis_status === 'excluded' || !prData.analysis_id ? 'disabled' : ''} class="btn btn-secondary btn-sm btn-inspect-impact" data-path="${escapeHtml(file.file_path)}" style="font-size: 10px; padding: 2px 6px;">
            🕸️ View Blast Radius
          </button>
          ${file.has_patch ? `<button class="btn btn-icon btn-sm toggle-patch" style="font-size: 10px;">Show Patch ▾</button>` : ''}
        </div>

        ${file.has_patch ? `
          <div class="patch-container" style="display: none; margin-top: 6px;">
            <p>Patch preview</p><pre class="patch-snippet"><code></code></pre>
          </div>
        ` : ''}
      `;

      fCard.querySelector('.file-link')?.addEventListener('click', (e) => {
        e.preventDefault();
        if (onInspectFile) onInspectFile(file.previous_path || file.file_path);
      });

      fCard.querySelector('.btn-inspect-impact')?.addEventListener('click', (e) => {
        e.preventDefault();
        if (onInspectImpact) onInspectImpact(file.previous_path || file.file_path);
      });

      const patchBtn = fCard.querySelector('.toggle-patch');
      const patchBox = fCard.querySelector('.patch-container');
      if (patchBtn && patchBox) {
        patchBtn.addEventListener('click', async () => {
          const isOpen = patchBox.style.display !== 'none';
          patchBox.style.display = isOpen ? 'none' : 'block';
          patchBtn.textContent = isOpen ? 'Show patch' : 'Hide patch';
          if (isOpen || patchBox.dataset.loaded) return;
          const code = patchBox.querySelector('code');
          code.textContent = 'Loading patch preview…';
          patchBtn.disabled = true;
          try {
            const preview = await onLoadPatch(file.id);
            code.textContent = preview.patch;
            patchBox.dataset.loaded = 'true';
          } catch (err) {
            code.textContent = err.message;
          } finally {
            patchBtn.disabled = false;
          }
        });
      }

      filesContainer.appendChild(fCard);
    });
    if (filtered.length > limit) {
      const more = document.createElement('button');
      more.className = 'btn btn-secondary btn-sm';
      more.textContent = 'Show more files (' + limit + ' of ' + filtered.length + ')';
      more.onclick = () => renderFileList(filter, limit + 30);
      filesContainer.append(more);
    }
  }

  renderFileList('all');
  filesSection.appendChild(filesContainer);
  wrapper.appendChild(filesSection);

  // Filter chips interaction
  filesSection.querySelectorAll('#file-filter-chips .chip').forEach(chip => {
    chip.addEventListener('click', () => {
      filesSection.querySelectorAll('#file-filter-chips .chip').forEach(c => c.classList.remove('active'));
      chip.classList.add('active');
      renderFileList(chip.getAttribute('data-filter'));
    });
  });

  // 4. Changed Symbols Section
  if (changedSymbols.length > 0) {
    const symSection = document.createElement('div');
    symSection.innerHTML = `
      <div style="margin-top: 6px; margin-bottom: 8px;">
        <h3 style="font-size: 12px; font-weight: 700; text-transform: uppercase; color: var(--text-secondary); letter-spacing: 0.5px;">
          ⚙️ Modified Symbols (${changedSymbols.length})
        </h3>
      </div>
    `;

    const symList = document.createElement('div');
    symList.style.display = 'flex';
    symList.style.flexDirection = 'column';
    symList.style.gap = '6px';

    changedSymbols.slice(0, 100).forEach(sym => {
      const sCard = document.createElement('div');
      sCard.className = 'card';
      sCard.style.padding = '8px 12px';
      sCard.innerHTML = `
        <div style="display: flex; align-items: center; justify-content: space-between; gap: 6px;">
          <span style="font-family: var(--font-mono); font-size: 11px; font-weight: 700; color: var(--text-primary);">${escapeHtml(sym.symbol_name)}</span>
          <span class="badge ${sym.change_type === 'added' ? 'badge-success' : 'badge-entry'}">${escapeHtml(sym.change_type)}</span>
        </div>
        ${sym.previous_signature && sym.previous_signature !== sym.signature ? `<div>Previous <code>${escapeHtml(sym.previous_signature)}</code></div>` : ''}
        ${sym.signature ? `
          <div style="font-family: var(--font-mono); font-size: 10px; color: var(--text-secondary); overflow-x: auto; margin-top: 2px;">
            <code>${escapeHtml(sym.signature)}</code>
          </div>
        ` : ''}
        <div style="font-size: 10px; color: var(--text-muted); margin-top: 2px;">
          ${escapeHtml(sym.file)} · ${escapeHtml(sym.symbol_type)} · ${escapeHtml((sym.line_side || "").replaceAll("_", " "))} lines ${sym.start_line}–${sym.end_line}
        </div>
      `;
      symList.appendChild(sCard);
    });

    symSection.appendChild(symList);
    wrapper.appendChild(symSection);
  }

  // Bind Buttons
  wrapper.querySelector('#btn-pr-ask-ai')?.addEventListener('click', () => {
    if (onAskAi) {
      onAskAi(`Analyze PR #${pr.github_pr_number}: "${pr.title}". What components does it modify, what is its downstream impact, and what are the primary risks?`);
    }
  });

  wrapper.querySelector('#btn-pr-summary')?.addEventListener('click', async (e) => {
    const btn = e.currentTarget;
    btn.disabled = true;
    btn.textContent = 'Analyzing PR...';

    summaryContainer.style.display = 'block';
    summaryContainer.innerHTML = `
      <div class="ai-plan-wrapper">
        <div class="loading-wrapper" style="padding: 16px;">
          <div class="spinner" style="width: 24px; height: 24px;"></div>
          <div style="font-size: 12px; color: var(--text-secondary); margin-top: 6px;">Synthesizing PR impact intelligence...</div>
        </div>
      </div>
    `;

    try {
      const summary = await onGenerateSummary(pr.id || pr.github_pr_number);
      renderPRSummary(summaryContainer, summary);
    } catch (err) {
      summaryContainer.innerHTML = `
        <div class="ai-plan-wrapper" style="border-color: var(--danger-subtle);">
          <div style="color: var(--danger); font-size: 12px; font-weight: 600;">Failed to generate summary</div>
          <div style="color: var(--text-secondary); font-size: 11px;">${escapeHtml(err.message)}</div>
        </div>
      `;
    } finally {
      btn.disabled = false;
      btn.textContent = '⚡ Re-generate AI Summary';
    }
  });

  container.appendChild(wrapper);
}

function renderPRSummary(container, summaryData) {
  container.innerHTML = `
    <section class="card evidence-card">
      <h3>Pull request summary</h3>
      <p class="answer-text">${escapeHtml(summaryData.summary)}</p>
      <div class="panel-actions">${evidenceLinks(summaryData.evidence)}</div>
    </section>`;
}
