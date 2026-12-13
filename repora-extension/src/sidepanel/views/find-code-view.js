import { escapeHtml, githubHref } from '../../utils/rendering.js';

export function renderFindCodeView(container, search, inspect) {
  container.innerHTML = `
    <section class="view-content">
      <header class="evidence-card"><h2>Find code</h2>
        <p>Search paths, symbols, routes, imports and indexed text.</p></header>
      <form class="card evidence-card" id="search-form">
        <label for="search-input-field">Search this snapshot</label>
        <input class="search-input" id="search-input-field" name="query" maxlength="500" placeholder="File, symbol, route or exact text" autocomplete="off">
        <div class="panel-actions">
          <button type="submit" class="btn btn-primary btn-sm">Search</button>
          <button type="reset" class="btn btn-secondary btn-sm">Clear</button>
        </div>
        <details>
          <summary>Filters</summary>
          <div class="search-filters">
            <label>Language <input name="language" maxlength="100" placeholder="Python"></label>
            <label>Directory <input name="directory" maxlength="1024" placeholder="src/api"></label>
            <label>File extension <input name="extension" maxlength="50" placeholder="py"></label>
            <label>Result type <select name="type"><option value="">Any</option>${[
              'file', 'function', 'class', 'method', 'route', 'model', 'import', 'text'
            ].map(type => '<option>' + type + '</option>').join('')}</select></label>
            <label><input type="checkbox" name="is_test_file"> Tests only</label>
            <label><input type="checkbox" name="is_config_file"> Configuration only</label>
          </div>
        </details>
      </form>
      <p id="search-status" role="status">Enter a query to search the repository index.</p>
      <div id="search-results-list" class="view-content"></div>
    </section>`;
  const form = container.querySelector('#search-form');
  const input = form.elements.query;
  const results = container.querySelector('#search-results-list');
  const status = container.querySelector('#search-status');
  let timer;
  let sequence = 0;

  async function execute() {
    const request = ++sequence;
    const { query, ...values } = Object.fromEntries(new FormData(form));
    results.replaceChildren();
    if (!query.trim()) {
      status.textContent = 'Enter a query to search the repository index.';
      return;
    }
    const filters = Object.fromEntries(Object.entries(values).filter(([, value]) => value.trim()));
    for (const flag of ['is_test_file', 'is_config_file']) {
      if (filters[flag]) filters[flag] = true;
    }
    if (filters.extension) filters.extension = filters.extension.trim().replace(/^\./, '');
    status.textContent = 'Searching indexed evidence…';
    try {
      const response = await search(query.trim(), filters);
      if (request !== sequence || !form.isConnected) return;
      status.textContent = response.results.length ?
        'Showing ' + response.results.length + ' matches, up to 25 per search.' : 'No matches in this index.';
      results.innerHTML = response.results.map((row, index) => {
        const href = githubHref(row.github_url);
        return `<article class="search-result-card evidence-card">
          <span class="badge">${escapeHtml(row.match_type)}</span>
          <h3>${escapeHtml(row.symbol)}</h3>
          <code>${escapeHtml(row.file)}${row.line_start ? ':' + row.line_start : ''}</code>
          <p>${escapeHtml(row.reason)}</p>
          ${row.signature ? `<code>${escapeHtml(row.signature)}</code>` : ''}
          <div class="panel-actions">
            <button type="button" class="btn btn-primary btn-sm" data-inspect="${index}">Inspect file</button>
            ${href ? `<a class="btn btn-secondary btn-sm" href="${href}" target="_blank" rel="noopener noreferrer">GitHub</a>` : ''}
          </div>
        </article>`;
      }).join('');
      results.querySelectorAll('[data-inspect]').forEach(button => {
        button.onclick = () => inspect(response.results[Number(button.dataset.inspect)].file);
      });
    } catch (err) {
      if (request === sequence && form.isConnected) status.textContent = err.message;
    }
  }

  form.onsubmit = event => {
    event.preventDefault();
    clearTimeout(timer);
    execute();
  };
  form.oninput = () => {
    clearTimeout(timer);
    ++sequence;
    timer = setTimeout(execute, 300);
  };
  form.onreset = () => {
    clearTimeout(timer);
    ++sequence;
    results.replaceChildren();
    status.textContent = 'Enter a query to search the repository index.';
    input.focus();
  };
}
