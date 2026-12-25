const NATIVE_HOST = 'com.yt51.player';

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (!message || message.action !== 'play_51') {
    return false;
  }

  chrome.runtime.sendNativeMessage(
    NATIVE_HOST,
    {
      url: message.url,
      upmix: Boolean(message.upmix),
      repeat: Boolean(message.repeat),
      smooth_60fps: Boolean(message.smooth_60fps),
      max_height: message.max_height ? Number(message.max_height) : null,
      play_playlist: message.play_playlist ?? null,
      queue: Array.isArray(message.queue) ? message.queue : [],
    },
    (response) => {
      if (chrome.runtime.lastError) {
        sendResponse({
          ok: false,
          error: chrome.runtime.lastError.message || 'Native host not connected (run install_extension.bat)',
        });
        return;
      }
      sendResponse(response || { ok: false, error: 'No response from native host' });
    }
  );

  return true;
});
