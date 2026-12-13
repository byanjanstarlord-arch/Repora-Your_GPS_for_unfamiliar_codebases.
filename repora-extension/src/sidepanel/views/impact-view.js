import { escapeHtml } from '../../utils/rendering.js';

export function renderImpactView(container, impact, targets, explore, inspect, ask) {
  const categories = impact?.categories || {};
  const groups = [
    ['Change targets', categories.direct_impact],
    ['Downstream dependents', categories.dependency_impact],
    ['Upstream dependencies', categories.reverse_dependency_impact],
    ['Suggested tests', categories.test_impact],
    ['Routing and model conventions', categories.runtime_impact],
    ['Deployment paths', categories.deployment_impact]
  ];
  const target = targets[0] || categories.direct_impact?.[0]?.identifier || '';
  const depth = impact?.depth || 2;
  container.innerHTML = `
    <section class="view-content">
      <header class="evidence-card"><h2>Change impact</h2><p>Trace imports and inspect related tests.</p></header>
      <form id="impact-form" class="card evidence-card">
        <label for="impact-path">File path</label>
        <input class="search-input" id="impact-path" value="${escapeHtml(target)}" placeholder="Enter an indexed path" required maxlength="1024">
        <div class="panel-actions">
          <label for="impact-depth">Depth</label>
          <select id="impact-depth">${[1, 2, 3, 4].map(value => `<option value="${value}" ${value === depth ? 'selected' : ''}>${value}</option>`).join('')}</select>
          <button type="submit" class="btn btn-primary btn-sm">Trace impact</button>
          ${target ? '<button type="button" class="btn btn-secondary btn-sm" id="impact-ask">Ask Repora</button>' : ''}
        </div>
      </form>
      ${impact?.limited ? '<p role="status">The traversal reached its result limit.</p>' : ''}
      ${impact?.graph?.edges?.length ? '<details class="card evidence-card"><summary>Import graph</summary><div class="impact-graph-scroll" id="impact-graph"></div></details>' : ''}
      ${groups.map(([label, items = []]) => `
        <details class="card evidence-card" ${items.length && ['Downstream dependents', 'Upstream dependencies'].includes(label) ? 'open' : ''}>
          <summary>${label} <span class="badge">${items.length}</span></summary>
          ${items.length ? '<ul>' + items.slice(0, 100).map(item => `
            <li>
              <button type="button" class="text-button" data-inspect="${escapeHtml(item.identifier)}">${escapeHtml(item.identifier)}</button>
              <div>${escapeHtml(item.reason)} ${item.depth ? '· ' + (item.depth > 1 ? 'Indirect' : 'Direct') : ''}</div>
              ${item.trace?.length ? `<code>${escapeHtml(item.trace.join(' → '))}</code>` : ''}
              ${item.evidence ? `<div>${escapeHtml(item.evidence)}</div>` : ''}
            </li>`).join('') + '</ul>' : '<p>No results in this index.</p>'}
          ${items.length > 100 ? '<p>Showing the first 100 results.</p>' : ''}
        </details>`).join('')}
    </section>`;
  container.querySelector('#impact-form').onsubmit = event => {
    event.preventDefault();
    const path = container.querySelector('#impact-path').value.trim();
    if (path) explore(path, Number(container.querySelector('#impact-depth').value));
  };
  const askButton = container.querySelector('#impact-ask');
  if (askButton) askButton.onclick = () => ask('What depends on ' + target + '?');
  container.querySelectorAll('[data-inspect]').forEach(button => {
    button.onclick = () => inspect(button.dataset.inspect);
  });
  const graph = container.querySelector('#impact-graph');
  if (graph) renderGraph(graph, impact.graph, inspect);
}

function renderGraph(container, graph, inspect) {
  const height = graph.nodes.length * 34 + 20;
  const positions = new Map(graph.nodes.map((node, index) => [node.id, index * 34 + 25]));
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', '0 0 300 ' + height);
  svg.setAttribute('aria-label', 'Indexed import paths');
  for (const edge of graph.edges) {
    const from = positions.get(edge.source);
    const to = positions.get(edge.target);
    if (from === undefined || to === undefined) continue;
    const curve = document.createElementNS(ns, 'path');
    curve.setAttribute('d', 'M 78 ' + from + ' C 5 ' + from + ', 5 ' + to + ', 78 ' + to);
    curve.setAttribute('fill', 'none');
    curve.setAttribute('stroke', 'currentColor');
    curve.setAttribute('opacity', '0.45');
    const title = document.createElementNS(ns, 'title');
    title.textContent = edge.source + ' ' + edge.relationship + ' ' + edge.target;
    curve.append(title);
    svg.append(curve);
  }
  for (const node of graph.nodes) {
    const link = document.createElementNS(ns, 'a');
    link.setAttribute('href', '#');
    link.addEventListener('click', event => {
      event.preventDefault();
      inspect(node.id);
    });
    const label = document.createElementNS(ns, 'text');
    label.setAttribute('x', '85');
    label.setAttribute('y', String(positions.get(node.id) + 4));
    label.setAttribute('font-size', '12');
    label.setAttribute('fill', 'currentColor');
    label.textContent = node.label.length > 28 ? node.label.slice(0, 26) + '…' : node.label;
    const title = document.createElementNS(ns, 'title');
    title.textContent = node.id;
    link.append(label, title);
    svg.append(link);
  }
  container.append(svg);
}
