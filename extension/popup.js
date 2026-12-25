const playBtn = document.getElementById('playBtn');
const statusEl = document.getElementById('status');

playBtn.addEventListener('click', async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab || !tab.url || !tab.url.startsWith('http')) {
    statusEl.textContent = 'Open a video webpage first';
    return;
  }
  statusEl.textContent = 'Launching 5.1...';
  chrome.runtime.sendMessage(
    {
      action: 'play_51',
      url: tab.url,
      upmix: document.getElementById('upmix').checked,
      repeat: document.getElementById('repeat').checked,
      smooth_60fps: document.getElementById('fps48').checked,
      max_height: document.getElementById('res').value ? Number(document.getElementById('res').value) : null,
      play_playlist: null,
      queue: [],
    },
    (res) => {
      if (chrome.runtime.lastError) {
        statusEl.textContent = 'Run install_extension.bat';
        return;
      }
      statusEl.textContent = res && res.ok ? 'Playing in mpv (5.1)' : (res && res.error) || 'Launch failed';
    }
  );
});
