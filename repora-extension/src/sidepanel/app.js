/**
 * Repora Side Panel Main Application Controller (v0.2 Change Intelligence)
 * Orchestrates repository detection, backend communication, tab switching, and view rendering:
 * - Repository Overview & Architecture
 * - Issue Intelligence & Multi-Signal Related Files
 * - Pull Request Impact, AST Changed Symbols & Explainable Risk
 * - Change Impact Explorer (Direct, Reverse, Dependency, Test, Runtime)
 * - Circular Dependency & High Fan-In/Fan-Out Explorer
 * - Test Intelligence & Gap Discovery
 * - Evidence-Grounded AI Change Planning
 */

import { parseGitHubUrl } from '../utils/repository-parser.js';
import { BackendApi } from '../api/backend-api.js';
import { renderFileView } from './views/file-view.js';
import { renderWorkspace, bindReportActions } from './views/workspace-view.js';
import { Storage } from '../utils/storage.js';

import { renderLoading } from './components/loading.js';
import { renderNonRepoState, renderDetectedReady, renderErrorState } from './components/errors.js';

import { renderOverviewView } from './views/overview-view.js';
import { renderArchitectureView } from './views/architecture-view.js';
import { renderStartHereView } from './views/start-here-view.js';
import { renderFindCodeView } from './views/find-code-view.js';
import { renderChatView } from './views/chat-view.js';

import { renderIssueView } from './views/issue-view.js';
import { renderPRView } from './views/pr-view.js';
import { renderImpactView } from './views/impact-view.js';
import { renderDependencyView } from './views/dependency-view.js';
import { renderTestView } from './views/test-view.js';

export class ReporaApp {
  constructor() {
    this.currentRepo = null;
    this.currentRepoId = null;
    this.currentAnalysisId = null;
    this.activeTab = 'overview';
    this.repoKey = null;
    this.contextKey = null;
    this.contextVersion = 0;
    this.analysisRequest = 0;
    this.impactRequest = 0;
    this.fileRequest = 0;
    this.fileData = null;
    this.busy = false;

    // Cached Intelligence Data
    this.analysisData = null;
    this.treeData = null;
    this.archData = null;
    this.startHereData = null;
    this.depsData = null;
    this.impactData = null;
    this.targetImpactFile = null;
    this.issueData = null;
    this.prData = null;
    this.testsData = null;
    this.chatHistory = [];

    // DOM Elements
    this.mainView = document.getElementById('main-view');
    this.navContainer = document.getElementById('nav-container');
    this.errorBanner = document.getElementById('error-banner');
    this.errorBannerText = document.getElementById('error-banner-text');
    this.repoTitle = document.getElementById('header-repo-title');
    this.repoSubtitle = document.getElementById('header-repo-subtitle');
    this.refreshBtn = document.getElementById('btn-refresh');
    this.ghLink = document.getElementById('btn-github-link');

    // Contextual Tab Elements
    this.tabIssue = document.getElementById('tab-issue');
    this.tabPR = document.getElementById('tab-pr');
  }

  async init() {
    this.bindEvents();
    await this.detectActiveTab();
  }

  bindEvents() {
    // Navigation tabs
    const tabs = document.querySelectorAll('.nav-tab');
    tabs.forEach(tab => {
      tab.addEventListener('click', () => {
        this.switchTab(tab.getAttribute('data-tab'));
      });
    });

    // Refresh action
    this.refreshBtn.addEventListener('click', () => {
      if (this.currentRepo) {
        this.runAnalysis(true);
      } else {
        this.detectActiveTab();
      }
    });

    // Message listener for tab navigation from service worker
    if (typeof chrome !== 'undefined' && chrome.runtime?.onMessage) {
      chrome.runtime.onMessage.addListener((message) => {
        if (message.type === 'TAB_CHANGED' || message.type === 'URL_UPDATED') {
          if (message.url) {
            this.detectActiveTab();
          }
        }
      });
    }
  }

  switchTab(tabName) {
    const tabs = document.querySelectorAll('.nav-tab');
    tabs.forEach(t => {
      t.classList.remove('active');
      t.removeAttribute('aria-current');
    });
    const targetTab = document.querySelector(`.nav-tab[data-tab="${tabName}"]`);
    if (targetTab) {
      targetTab.classList.add('active');
      targetTab.setAttribute('aria-current', 'page');
    }
    this.activeTab = tabName;
    this.renderCurrentTab();
  }

  showErrorBanner(message) {
    this.errorBanner.style.display = 'block';
    this.errorBannerText.textContent = message;
  }

  hideErrorBanner() {
    this.errorBanner.style.display = 'none';
  }

  async detectActiveTab() {
    this.hideErrorBanner();
    if (typeof chrome !== 'undefined' && chrome.tabs?.query) {
      try {
        const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
        if (tabs && tabs[0]?.url) {
          await this.handleUrlChange(tabs[0].url);
          return;
        }
      } catch (e) {
        console.warn('Error querying active tab:', e);
      }
    }

    // Default development fallback
    await this.handleUrlChange(window.location.href);
  }

  async handleUrlChange(url) {
    const repo = parseGitHubUrl(url).data || null;
    const key = repo && (repo.full_name.toLowerCase() + '/' + (repo.refCandidates?.[0] || repo.branch || ''));
    const context = key && (key + '/' + repo.pageType + '/' + (repo.issueNumber || repo.prNumber || ''));
    if (this.contextKey === context && (repo || this.currentRepo === null && this.contextVersion)) return;

    const version = ++this.contextVersion;
    const sameSnapshot = this.repoKey === key;
    this.contextKey = context;
    this.currentRepo = repo;
    this.issueData = null;
    this.prData = null;
    this.testsData = null;
    this.chatHistory = [];
    this.targetImpactFile = null;
    this.impactData = null;
    this.hideErrorBanner();

    if (!sameSnapshot) {
      this.repoKey = key;
      ++this.analysisRequest;
      this.busy = false;
      this.currentAnalysisId = null;
      this.currentRepoId = null;
      this.analysisData = null;
      this.fileData = null;
      this.navContainer.style.display = 'none';
    }
    if (!repo) {
      this.repoTitle.textContent = 'Repora';
      this.repoSubtitle.textContent = 'GPS for unfamiliar codebases';
      this.ghLink.href = 'https://github.com';
      renderNonRepoState(this.mainView);
      return;
    }

    this.repoTitle.textContent = repo.full_name;
    this.ghLink.href = repo.url;
    this.repoSubtitle.textContent = repo.issueNumber ? 'Issue #' + repo.issueNumber :
      repo.prNumber ? 'Pull request #' + repo.prNumber :
      repo.branch ? 'Branch ' + repo.branch : 'Public GitHub repository';

    if (sameSnapshot && this.analysisData) {
      this.impactData = this.baseImpactData;
      await this.syncPageContext();
      return;
    }
    if (this.busy) return;

    const cachedId = await Storage.get('analysis_' + key);
    if (version !== this.contextVersion || this.busy) return;
    if (cachedId) {
      await this.loadAnalysis(cachedId, ++this.analysisRequest, true);
    } else {
      renderDetectedReady(this.mainView, repo, () => this.runAnalysis());
    }
  }

  async syncPageContext() {
    const repo = this.currentRepo;
    const version = this.contextVersion;
    const issue = Boolean(repo?.issueNumber);
    const pr = Boolean(repo?.prNumber);
    this.tabIssue.style.display = issue ? 'inline-block' : 'none';
    this.tabPR.style.display = pr ? 'inline-block' : 'none';
    if (!issue && !pr) {
      this.switchTab('overview');
      return;
    }

    const request = this.analysisRequest;
    const tab = issue ? 'issue' : 'pr';
    this.switchTab(tab);
    const number = issue ? repo.issueNumber : repo.prNumber;
    const label = issue ? 'issue' : 'pull request';
    renderLoading(this.mainView, 'Analyzing ' + label + ' #' + number + '...');
    try {
      const data = issue ? await BackendApi.analyzeIssue(this.currentRepoId, number) :
        await BackendApi.analyzePullRequest(this.currentRepoId, number);
      if (version !== this.contextVersion || request !== this.analysisRequest) return;
      if (issue) {
        this.issueData = data;
      } else {
        this.prData = data;
        this.impactData = data.impact;
      }
      this.testsData = { suggested_tests: data.suggested_tests || [] };
      if ([tab, 'tests', 'impact'].includes(this.activeTab)) this.renderCurrentTab();
    } catch (err) {
      if (version !== this.contextVersion || request !== this.analysisRequest) return;
      if (this.activeTab === tab) {
        renderErrorState(this.mainView, 'Could not analyze this ' + label, err.message, () => this.syncPageContext());
      } else {
        this.showErrorBanner(err.message);
      }
    }
  }

  async runAnalysis(force = false) {
    const repo = this.currentRepo;
    if (!repo || this.busy) return;
    const request = ++this.analysisRequest;
    this.busy = true;
    this.hideErrorBanner();
    this.navContainer.style.display = 'none';
    renderLoading(this.mainView, 'Checking the GitHub commit and repository index...');
    try {
      const res = await BackendApi.analyze(repo.owner, repo.repository, repo.branch || null, force, repo.refCandidates);
      if (request !== this.analysisRequest) return;
      const saved = await Storage.set('analysis_' + this.repoKey, res.analysis_id).then(() => true, () => false);
      if (request !== this.analysisRequest) return;
      await this.loadAnalysis(res.analysis_id, request);
      if (!saved && request === this.analysisRequest) this.showErrorBanner('Could not save this analysis on the device.');
    } catch (err) {
      if (request !== this.analysisRequest) return;
      renderErrorState(this.mainView, err.isConnectionError ? 'Backend server offline' : 'Analysis failed',
        err.message, () => this.runAnalysis(force));
    } finally {
      if (request === this.analysisRequest) this.busy = false;
    }
  }

  async loadAnalysis(analysisId, request, checkStatus = false) {
    this.busy = true;
    renderLoading(this.mainView, 'Loading repository intelligence...');
    try {
      const [overview, tree, arch, startHere, deps, impact] = await Promise.all([
        BackendApi.getOverview(analysisId),
        BackendApi.getTree(analysisId),
        BackendApi.getArchitecture(analysisId),
        BackendApi.getStartHere(analysisId),
        BackendApi.getDependencies(analysisId),
        BackendApi.getImpact(analysisId)
      ]);
      if (request !== this.analysisRequest) return;
      if (overview.repository.full_name.toLowerCase() !== this.currentRepo.full_name.toLowerCase()) {
        throw new Error('The saved analysis belongs to a different repository. Refresh to rebuild it.');
      }
      if (this.currentAnalysisId !== analysisId) this.chatHistory = [];
      this.currentAnalysisId = analysisId;
      this.currentRepoId = overview.repository.id;
      this.analysisData = overview;
      this.treeData = tree;
      this.archData = arch;
      this.startHereData = startHere;
      this.depsData = deps;
      this.baseImpactData = impact.impact;
      this.impactData = this.baseImpactData;
      this.navContainer.style.display = 'flex';
      if (checkStatus) this.checkSnapshot(analysisId, request);
      await this.syncPageContext();
    } catch (err) {
      if (request !== this.analysisRequest) return;
      renderErrorState(this.mainView, 'Could not load analysis', err.message, () => this.runAnalysis(true));
    } finally {
      if (request === this.analysisRequest) this.busy = false;
    }
  }

  async checkSnapshot(analysisId, request) {
    try {
      const status = await BackendApi.getAnalysisStatus(analysisId);
      if (request === this.analysisRequest && status.state === 'stale') {
        this.showErrorBanner('A newer revision is available. Refresh to update this index.');
      }
    } catch (err) {
      if (request !== this.analysisRequest) return;
      if (err.status === 404) {
        this.currentAnalysisId = null;
        this.analysisData = null;
        this.navContainer.style.display = 'none';
        renderErrorState(this.mainView, 'Snapshot unavailable', err.message, () => this.runAnalysis(true));
      } else {
        this.showErrorBanner('Could not check the latest GitHub revision.');
      }
    }
  }

  get changeAnalysisId() {
    return this.prData?.analysis_id || this.issueData?.analysis_id || this.currentAnalysisId;
  }

  async inspectFile(path, analysisId = this.currentAnalysisId) {
    const request = ++this.fileRequest;
    const context = this.contextVersion;
    this.fileData = null;
    this.switchTab('file');
    renderLoading(this.mainView, 'Loading indexed file evidence...');
    try {
      const data = await BackendApi.getFileDetails(analysisId, path);
      if (request !== this.fileRequest || context !== this.contextVersion) return;
      this.fileData = data;
      if (this.activeTab === 'file') this.renderCurrentTab();
    } catch (err) {
      if (request === this.fileRequest && context === this.contextVersion && this.activeTab === 'file') {
        renderErrorState(this.mainView, 'File evidence unavailable', err.message, () => this.inspectFile(path, analysisId));
      }
    }
  }

  renderCurrentTab() {
    if (!this.analysisData && this.activeTab !== 'issue' && this.activeTab !== 'pr') return;

    const askQuestionHandler = (questionText) => {
      this.switchTab('chat');
      const input = this.mainView.querySelector('#chat-input-text');
      if (input) {
        input.value = questionText;
        input.focus();
      }
    };

    const inspectFileHandler = (filePath) => this.inspectFile(filePath, this.changeAnalysisId);
    const inspectRepositoryFile = (filePath) => this.inspectFile(filePath);
    const inspectImpactHandler = async (filePath, depth = 2, analysisId = this.changeAnalysisId) => {
      const request = ++this.impactRequest;
      const context = this.contextVersion;
      this.targetImpactFile = filePath;
      this.switchTab('impact');
      try {
        const res = await BackendApi.getImpact(analysisId, filePath, depth);
        if (request !== this.impactRequest || context !== this.contextVersion) return;
        this.impactData = res.impact;
        if (this.activeTab === 'impact') this.renderCurrentTab();
      } catch (err) {
        if (request === this.impactRequest && context === this.contextVersion) this.showErrorBanner(err.message);
      }
    };

    switch (this.activeTab) {
      case 'issue':
        renderIssueView(
          this.mainView,
          this.issueData,
          askQuestionHandler,
          (issueId) => BackendApi.getIssuePlan(issueId, this.changeAnalysisId),
          inspectFileHandler
        );
        if (this.issueData) bindReportActions(this.mainView, this.currentRepo, this.issueData);
        break;

      case 'pr':
        renderPRView(
          this.mainView,
          this.prData,
          askQuestionHandler,
          (prId) => BackendApi.getPRImpactSummary(prId, this.changeAnalysisId),
          inspectFileHandler,
          inspectImpactHandler,
          fileId => BackendApi.getPRFilePatch(this.currentRepoId, this.currentRepo.prNumber, fileId)
        );
        if (this.prData) bindReportActions(this.mainView, this.currentRepo, this.prData);
        break;

      case 'impact':
        renderImpactView(
          this.mainView,
          this.impactData,
          this.targetImpactFile ? [this.targetImpactFile] : [],
          inspectImpactHandler,
          inspectFileHandler,
          askQuestionHandler
        );
        break;

      case 'dependencies':
        renderDependencyView(
          this.mainView,
          this.depsData,
          inspectRepositoryFile,
          inspectImpactHandler,
          askQuestionHandler
        );
        break;

      case 'tests':
        renderTestView(
          this.mainView,
          this.testsData || { suggested_tests: [] },
          inspectFileHandler,
          askQuestionHandler
        );
        break;

      case 'overview':
        renderOverviewView(
          this.mainView,
          this.analysisData,
          this.treeData,
          (file) => this.inspectFile(file)
        );
        break;

      case 'architecture':
        renderArchitectureView(
          this.mainView,
          this.archData,
          inspectRepositoryFile
        );
        break;

      case 'start-here':
        renderStartHereView(
          this.mainView,
          this.startHereData,
          (file) => askQuestionHandler(`Explain why ${file} is a recommended entry point to understand this codebase`)
        );
        break;

      case 'find-code':
        renderFindCodeView(
          this.mainView,
          (query, filters) => BackendApi.search(this.currentAnalysisId, query, filters),
          (file) => this.inspectFile(file)
        );
        break;

      case 'file':
        if (this.fileData) {
          renderFileView(this.mainView, this.fileData, {
            ask: askQuestionHandler,
            impact: path => inspectImpactHandler(path, 2, this.fileData.analysis_id),
            back: () => this.switchTab('overview'),
            inspect: (path, id) => this.inspectFile(path, id),
            repo: this.currentRepo
          });
        }
        break;

      case 'workspace':
        renderWorkspace(this.mainView, this.currentRepo, (path, id) => this.inspectFile(path, id));
        break;

      case 'chat':
        renderChatView(
          this.mainView,
          this.chatHistory,
          (question, history) => {
            const context = this.issueData ? { issue_number: this.currentRepo.issueNumber } :
              this.prData ? { pr_number: this.currentRepo.prNumber } : {};
            return BackendApi.ask(this.changeAnalysisId, question, history, context);
          },
          () => {
            this.chatHistory = [];
            this.renderCurrentTab();
          }
        );
        break;

      default:
        renderOverviewView(this.mainView, this.analysisData, this.treeData, inspectRepositoryFile);
    }
  }
}

// Instantiate and boot app on DOM load
document.addEventListener('DOMContentLoaded', () => {
  const app = new ReporaApp();
  app.init();
});
