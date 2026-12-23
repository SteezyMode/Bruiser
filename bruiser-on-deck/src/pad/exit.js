chrome.runtime.onMessage.addListener((message, sender) => {
  if (message === 'back-to-bruiser' && sender.tab && sender.frameId === 0 &&
      new URL(sender.url).origin === 'https://media.monumentrisk.com') {
    chrome.tabs.remove(sender.tab.id);
  }
});
