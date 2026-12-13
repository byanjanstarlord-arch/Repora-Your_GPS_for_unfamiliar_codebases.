/**
 * Repora Content Script - GitHub Repository Detector
 * Observes GitHub dynamic PJAX and Turbo navigation events to notify the side panel.
 */

(function () {
  let lastReportedUrl = location.href;

  function notifyNavigation() {
    const currentUrl = location.href;
    if (currentUrl !== lastReportedUrl) {
      lastReportedUrl = currentUrl;
      try {
        chrome.runtime.sendMessage({
          type: 'GITHUB_PAGE_NAVIGATED',
          url: currentUrl
        }).catch(() => {});
      } catch (e) {
        // Extension context might be invalidated if updated
      }
    }
  }

  // GitHub uses Turbo / PJAX for client-side navigation
  window.addEventListener('turbo:load', notifyNavigation);
  window.addEventListener('turbo:render', notifyNavigation);
  window.addEventListener('pjax:end', notifyNavigation);
  window.addEventListener('popstate', notifyNavigation);

  // Initial notification on script injection
  try {
    chrome.runtime.sendMessage({
      type: 'GITHUB_PAGE_NAVIGATED',
      url: location.href
    }).catch(() => {});
  } catch (e) {}
})();
