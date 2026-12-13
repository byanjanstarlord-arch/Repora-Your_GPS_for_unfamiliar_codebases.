/**
 * Repora Validators Utility
 * Data validation for URLs, API responses, and evidence citations.
 */

export function isValidRepoCoordinates(owner, repo) {
  if (!owner || !repo) return false;
  const regex = /^[a-zA-Z0-9_\-\.]+$/;
  return regex.test(owner) && regex.test(repo);
}

export function isValidEvidenceCitation(citation) {
  if (!citation || typeof citation !== 'string') return false;
  // Accepts 'path/to/file.py:10-25' or 'path/to/file.py:10' or '[path/to/file.py:10-25]'
  const cleaned = citation.replace(/^\[|\]$/g, '').trim();
  const parts = cleaned.split(':');
  if (parts.length !== 2) return false;
  const path = parts[0];
  const lines = parts[1];
  if (!path || !lines) return false;
  return /^(\d+)(-\d+)?$/.test(lines);
}

export function parseEvidenceCitation(citation) {
  const cleaned = citation.replace(/^\[|\]$/g, '').trim();
  const [filePath, lineRange] = cleaned.split(':');
  if (!filePath || !lineRange) return null;
  
  const [startStr, endStr] = lineRange.split('-');
  const start = parseInt(startStr, 10);
  const end = endStr ? parseInt(endStr, 10) : start;
  
  return {
    file: filePath,
    lineStart: isNaN(start) ? 1 : start,
    lineEnd: isNaN(end) ? start : end
  };
}
