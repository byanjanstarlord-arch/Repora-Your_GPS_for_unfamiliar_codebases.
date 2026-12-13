/**
 * Repora Formatters Utility
 * Formatting numbers, dates, file sizes, and language labels.
 */

export function formatNumber(num) {
  if (num === null || num === undefined) return '0';
  if (num >= 1000000) {
    return (num / 1000000).toFixed(1).replace(/\.0$/, '') + 'M';
  }
  if (num >= 1000) {
    return (num / 1000).toFixed(1).replace(/\.0$/, '') + 'k';
  }
  return num.toLocaleString();
}

export function formatBytes(bytes) {
  if (bytes === 0) return '0 B';
  if (!bytes) return '-';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
}

export function formatDate(dateString) {
  if (!dateString) return '-';
  try {
    const d = new Date(dateString);
    return d.toLocaleDateString(undefined, {
      year: 'numeric',
      month: 'short',
      day: 'numeric'
    });
  } catch {
    return dateString;
  }
}

export function getLanguageColor(language) {
  const colors = {
    Python: '#3572A5',
    JavaScript: '#f1e05a',
    TypeScript: '#3178c6',
    HTML: '#e34c26',
    CSS: '#563d7c',
    Java: '#b07219',
    'C++': '#f34b7d',
    C: '#555555',
    Go: '#00ADD8',
    Rust: '#dea584',
    PHP: '#4F5D95',
    Ruby: '#701516',
    Shell: '#89e051',
    JSON: '#292929',
    Markdown: '#083fa1'
  };
  return colors[language] || '#64748b';
}

export function getFileIcon(filename, isDirectory = false) {
  if (isDirectory) return '📁';
  const ext = filename.split('.').pop()?.toLowerCase();
  switch (ext) {
    case 'js':
    case 'jsx':
    case 'mjs':
      return '📜';
    case 'ts':
    case 'tsx':
      return '📘';
    case 'py':
      return '🐍';
    case 'java':
      return '☕';
    case 'go':
      return '🐹';
    case 'rs':
      return '🦀';
    case 'c':
    case 'h':
      return '🔷';
    case 'cpp':
    case 'hpp':
      return '💠';
    case 'json':
      return '📋';
    case 'md':
      return '📝';
    case 'html':
      return '🌐';
    case 'css':
    case 'scss':
      return '🎨';
    case 'yml':
    case 'yaml':
    case 'toml':
      return '⚙️';
    case 'sh':
    case 'bash':
      return '💻';
    case 'sql':
      return '🗄️';
    default:
      return '📄';
  }
}
