/**
 * Repora Background Service Worker (Manifest V3)
 * Manages side panel behavior and tab change broadcasts.
 */

// Configure side panel to open on extension icon click
chrome.runtime.onInstalled.addListener(() => {
  if (chrome.sidePanel && chrome.sidePanel.setPanelBehavior) {
    chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true })
      .catch((err) => console.warn('Failed to set side panel behavior:', err));
  }
  console.log('Repora v0.1 Extension installed successfully.');
});

// Broadcast tab changes to any open side panel
chrome.tabs.onActivated.addListener(async (activeInfo) => {
  try {
    const tab = await chrome.tabs.get(activeInfo.tabId);
    if (tab && tab.url) {
      chrome.runtime.sendMessage({
        type: 'TAB_CHANGED',
        url: tab.url,
        tabId: tab.id
      }).catch(() => {
        // Ignored if side panel is not currently open
      });
    }
  } catch (err) {
    // Ignore tab get errors
  }
});

chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (changeInfo.url) {
    chrome.runtime.sendMessage({
      type: 'URL_UPDATED',
      url: changeInfo.url,
      tabId: tabId
    }).catch(() => {
      // Ignored if side panel is not open
    });
  }
});

// Relay messages from content scripts if needed
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.type === 'GITHUB_PAGE_NAVIGATED') {
    chrome.runtime.sendMessage({
      type: 'TAB_CHANGED',
      url: message.url,
      tabId: sender.tab?.id
    }).catch(() => {});
  }
  sendResponse({ status: 'acknowledged' });
  return true;
});
