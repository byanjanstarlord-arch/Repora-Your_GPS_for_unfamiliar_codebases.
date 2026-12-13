import { escapeHtml, githubHref } from '../../utils/rendering.js';
import { pinFile } from './workspace-view.js';

export function renderFileView(container, file, actions) {
  const href = githubHref(file.github_url);
  const links = (file.relationships || []).map(edge => {
    const outgoing = edge.source_file === file.path;
    const related = outgoing ? edge.target_file : edge.source_file;
    return `<li><strong>${outgoing ? 'Imports' : 'Imported by'}</strong>
      <button type="button" class="text-button" data-related="${escapeHtml(related)}">${escapeHtml(related)}</button>
      <div>${escapeHtml(edge.evidence)}${edge.is_inferred ? ' (inferred)' : ''}</div></li>`;
  }).join('');
  container.innerHTML = `
    <section class="view-content">
      <div class="panel-actions">
        <button type="button" class="btn btn-secondary btn-sm" id="file-back">Overview</button>
        ${href ? `<a class="btn btn-secondary btn-sm" href="${href}" target="_blank" rel="noopener noreferrer">GitHub</a>` : ''}
      </div>
      <header class="card evidence-card">
        <h2>${escapeHtml(file.path)}</h2>
        <p>${escapeHtml(file.language || 'File')} · ${escapeHtml((file.metadata?.parser || 'not indexed').replaceAll('_', ' '))}</p>
        <div class="panel-actions">
          <button type="button" class="btn btn-secondary btn-sm" id="file-copy">Copy path</button>
          <button type="button" class="btn btn-secondary btn-sm" id="file-pin">Pin file</button>
          <button type="button" class="btn btn-secondary btn-sm" id="file-impact">Trace impact</button>
          <button type="button" class="btn btn-primary btn-sm" id="file-ask">Ask Repora</button>
        </div>
        <p id="file-feedback" role="status"></p>
      </header>
      <section class="card evidence-card">
        <h3>Indexed symbols</h3>
        ${file.symbols.length ? file.symbols.slice(0, 100).map(symbol => `
          <details><summary>${escapeHtml(symbol.name)} <span class="badge">${escapeHtml(symbol.symbol_type)}</span></summary>
          <code>${escapeHtml(symbol.signature)}</code>
          ${href && symbol.line_start > 0 ? `<p><a href="${href}#L${symbol.line_start}-L${symbol.line_end}" target="_blank" rel="noopener noreferrer">Lines ${symbol.line_start}–${symbol.line_end}</a></p>` : ''}
          ${symbol.metadata?.docstring ? `<p>${escapeHtml(symbol.metadata.docstring.slice(0, 400))}</p>` : ''}
          ${symbol.metadata?.handler_expression ? `<p>Handler expression <code>${escapeHtml(symbol.metadata.handler_expression)}</code></p>` : ''}
          ${(symbol.metadata?.routes || []).map(route => `<p><code>${escapeHtml(route)}</code></p>`).join('')}
          </details>`).join('') : '<p>No symbols were indexed for this file.</p>'}
        ${file.symbols.length > 100 ? '<p>Showing 100 declarations. Use Find Code to search for others.</p>' : ''}
      </section>
      <section class="card evidence-card">
        <h3>Indexed imports</h3>
        ${links ? '<ul>' + links + '</ul>' : '<p>No internal imports were resolved for this file.</p>'}
        ${(file.metadata?.unresolved_dynamic_imports || []).map(item => `<p>${escapeHtml(item)}</p>`).join('')}
      </section>
      <section class="card evidence-card">
        <h3>Suggested tests</h3>
        ${file.suggested_tests?.length ? '<ul>' + file.suggested_tests.map(test => `<li>
          <button type="button" class="text-button" data-related="${escapeHtml(test.test_file)}">${escapeHtml(test.test_file)}</button>
          <div>${escapeHtml(test.reason)}</div></li>`).join('') + '</ul>' : '<p>No related tests were found in this index.</p>'}
      </section>
    </section>`;
  const feedback = container.querySelector('#file-feedback');
  container.querySelector('#file-back').onclick = actions.back;
  container.querySelector('#file-impact').onclick = () => actions.impact(file.path);
  container.querySelector('#file-ask').onclick = () => actions.ask('Explain the purpose and behavior of ' + file.path);
  container.querySelector('#file-copy').onclick = async () => {
    try {
      await navigator.clipboard.writeText(file.path);
      feedback.textContent = 'Path copied.';
    } catch {
      feedback.textContent = 'Clipboard access failed.';
    }
  };
  container.querySelector('#file-pin').onclick = async () => {
    try {
      await pinFile(actions.repo, file);
      feedback.textContent = 'File saved to this investigation.';
    } catch {
      feedback.textContent = 'Could not save the file.';
    }
  };
  container.querySelectorAll('[data-related]').forEach(button => {
    button.onclick = () => actions.inspect(button.dataset.related, file.analysis_id);
  });
}
