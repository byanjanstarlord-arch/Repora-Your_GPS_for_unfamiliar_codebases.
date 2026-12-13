export function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);
}

export function githubHref(value) {
  try {
    const url = new URL(value);
    if (url.origin === 'https://github.com' && !url.username && !url.password) {
      return escapeHtml(url.href);
    }
  } catch {
    // Invalid links have no destination.
  }
  return '';
}

export function evidenceLinks(evidence = []) {
  return evidence.map(item => {
    const href = githubHref(item.github_url);
    const label = escapeHtml(item.file + (item.line_start ? '#' + item.line_start : ''));
    return href ? '<a class="evidence-chip" href="' + href + '" target="_blank" rel="noopener noreferrer">' + label + '</a>' : label;
  }).join(' ');
}

export function coverageNote(quality) {
  if (!quality || quality.completeness === 'complete') return '';
  return '<details class="coverage-note" open><summary>Analysis coverage is ' +
    escapeHtml(quality.completeness || 'unknown') + '</summary><ul>' +
    (quality.limitations || []).map(item => '<li>' + escapeHtml(item) + '</li>').join('') +
    '</ul></details>';
}
