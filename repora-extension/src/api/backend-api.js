/**
 * Repora Backend API Client
 * Facilitates communication between Chrome Extension Side Panel and Django REST Framework.
 */

const DEFAULT_BACKEND_URL = 'http://localhost:8000';

class ReporaApiClient {
  constructor() {
    this.baseUrl = DEFAULT_BACKEND_URL;
  }

  async setBaseUrl(url) {
    this.baseUrl = url.replace(/\/+$/, '');
  }

  async request(endpoint, options = {}) {
    const url = `${this.baseUrl}${endpoint.startsWith('/') ? endpoint : '/' + endpoint}`;
    const headers = {
      'Content-Type': 'application/json',
      'Accept': 'application/json',
      ...(options.headers || {})
    };

    try {
      const response = await fetch(url, {
        ...options,
        headers,
        signal: options.signal || AbortSignal.timeout(options.method === 'POST' ? 180000 : 30000)
      });

      const data = await response.json().catch(() => null);

      if (!response.ok) {
        const errorMsg = data?.error || data?.detail || `HTTP ${response.status}: ${response.statusText}`;
        const err = new Error(errorMsg);
        err.status = response.status;
        err.data = data;
        throw err;
      }

      if (data === null) throw new Error('The backend returned an invalid JSON response.');
      return data;
    } catch (error) {
      if (error.name === 'TimeoutError') throw new Error('The backend timed out. Retry the request.');
      if (error.name === 'TypeError' && error.message.includes('fetch')) {
        const connErr = new Error('Cannot connect to Repora backend server. Ensure Django server is running at ' + this.baseUrl);
        connErr.isConnectionError = true;
        throw connErr;
      }
      throw error;
    }
  }

  // Health check
  async checkHealth() {
    return this.request('/api/health/', { method: 'GET' });
  }

  // Resolve repository URL
  async resolve(url) {
    return this.request('/api/repositories/resolve/', {
      method: 'POST',
      body: JSON.stringify({ url })
    });
  }

  // Start analysis
  async analyze(owner, repository, branch = null, force = false, refCandidates) {
    return this.request('/api/repositories/analyze/', {
      method: 'POST',
      body: JSON.stringify({ owner, repository, branch, force, ref_candidates: refCandidates })
    });
  }

  // Get full overview and intelligence
  async getOverview(id) {
    return this.request(`/api/repositories/${id}/overview/`, { method: 'GET' });
  }

  async getAnalysisStatus(id) {
    return this.request('/api/repositories/' + id + '/status/', { method: 'GET' });
  }

  // Get repository file tree
  async getTree(id) {
    return this.request(`/api/repositories/${id}/tree/`, { method: 'GET' });
  }

  // Get architecture layers & relationships
  async getArchitecture(id) {
    return this.request(`/api/repositories/${id}/architecture/`, { method: 'GET' });
  }

  // Get Start Here reading recommendations
  async getStartHere(id) {
    return this.request(`/api/repositories/${id}/start-here/`, { method: 'GET' });
  }

  // Code search (keyword + structural)
  async search(id, query, filters = {}) {
    return this.request(`/api/repositories/${id}/search/`, {
      method: 'POST',
      body: JSON.stringify({ query, filters })
    });
  }

  // Ask AI with evidence grounding
  async ask(id, question, conversation = [], context = {}) {
    return this.request(`/api/repositories/${id}/ask/`, {
      method: 'POST',
      body: JSON.stringify({ question, conversation, ...context })
    });
  }

  // Get file symbol details
  async getFileDetails(id, filePath) {
    const encodedPath = encodeURIComponent(filePath);
    return this.request(`/api/repositories/${id}/files/${encodedPath}/`, { method: 'GET' });
  }

  // --- v0.2 Dependencies & Impact Methods ---
  async getDependencies(analysisId) {
    return this.request(`/api/repositories/${analysisId}/dependencies/`, { method: 'GET' });
  }

  async getImpact(analysisId, filePath = null, depth = 2) {
    const params = new URLSearchParams({ depth });
    if (filePath) params.set('file', filePath);
    const queryParam = '?' + params.toString();
    return this.request(`/api/repositories/${analysisId}/impact/${queryParam}`, { method: 'GET' });
  }

  // --- v0.2 Issue Intelligence Methods ---
  async getIssue(repoId, issueNumber) {
    return this.request(`/api/repositories/${repoId}/issues/${issueNumber}/`, { method: 'GET' });
  }

  async analyzeIssue(repoId, issueNumber) {
    return this.request(`/api/repositories/${repoId}/issues/${issueNumber}/analyze/`, { method: 'POST' });
  }

  async getIssueRelatedFiles(repoId, issueNumber) {
    return this.request(`/api/repositories/${repoId}/issues/${issueNumber}/related-files/`, { method: 'GET' });
  }

  async getIssueRelatedTests(repoId, issueNumber) {
    return this.request(`/api/repositories/${repoId}/issues/${issueNumber}/related-tests/`, { method: 'GET' });
  }

  // --- v0.2 Pull Request Impact Methods ---
  async getPullRequest(repoId, prNumber) {
    return this.request(`/api/repositories/${repoId}/pull-requests/${prNumber}/`, { method: 'GET' });
  }

  async analyzePullRequest(repoId, prNumber) {
    return this.request(`/api/repositories/${repoId}/pull-requests/${prNumber}/analyze/`, { method: 'POST' });
  }

  async getPRChangedFiles(repoId, prNumber) {
    return this.request(`/api/repositories/${repoId}/pull-requests/${prNumber}/changed-files/`, { method: 'GET' });
  }

  async getPRFilePatch(repoId, prNumber, fileId) {
    return this.request(`/api/repositories/${repoId}/pull-requests/${prNumber}/changed-files/${fileId}/patch/`);
  }

  async getPRChangedSymbols(repoId, prNumber) {
    return this.request(`/api/repositories/${repoId}/pull-requests/${prNumber}/changed-symbols/`, { method: 'GET' });
  }

  async getPRImpact(repoId, prNumber) {
    return this.request(`/api/repositories/${repoId}/pull-requests/${prNumber}/impact/`, { method: 'GET' });
  }

  async getPRRisk(repoId, prNumber) {
    return this.request(`/api/repositories/${repoId}/pull-requests/${prNumber}/risk/`, { method: 'GET' });
  }

  async getPRTests(repoId, prNumber) {
    return this.request(`/api/repositories/${repoId}/pull-requests/${prNumber}/tests/`, { method: 'GET' });
  }

  // --- v0.2 AI Change Planning Methods ---
  async getIssuePlan(issueId, analysisId) {
    return this.request('/api/ai/issue-plan/', {
      method: 'POST',
      body: JSON.stringify({ issue_id: issueId, analysis_id: analysisId })
    });
  }

  async getPRImpactSummary(prId, analysisId) {
    return this.request('/api/ai/pr-impact-summary/', {
      method: 'POST',
      body: JSON.stringify({ pr_id: prId, analysis_id: analysisId })
    });
  }

  async getChangePlan(analysisId, filePath, symbolName = '') {
    return this.request('/api/ai/change-plan/', {
      method: 'POST',
      body: JSON.stringify({ analysis_id: analysisId, file_path: filePath, symbol_name: symbolName })
    });
  }

  async explainRisk(prId, analysisId) {
    return this.request('/api/ai/explain-risk/', {
      method: 'POST',
      body: JSON.stringify({ pr_id: prId, analysis_id: analysisId })
    });
  }

  async suggestTestsAI(analysisId, files = []) {
    return this.request('/api/ai/suggest-tests/', {
      method: 'POST',
      body: JSON.stringify({ changed_files: changedFiles, symbols: symbols })
    });
  }
}

export const BackendApi = new ReporaApiClient();
