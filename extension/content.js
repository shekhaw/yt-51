(() => {
  const CONTAINER_ID = 'yt51-ext-wrap';

  function isWatchPage() {
    return (
      window.location.pathname.startsWith('/watch') ||
      window.location.pathname.startsWith('/shorts/')
    );
  }

  function pauseBrowserVideo() {
    document.querySelectorAll('video').forEach((v) => {
      try {
        v.pause();
      } catch (_) {}
    });
  }

  function createControls() {
    const wrap = document.createElement('div');
    wrap.id = CONTAINER_ID;
    wrap.className = 'yt51-ext-wrap';

    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'yt51-ext-btn';
    btn.innerHTML =
      '<svg class="yt51-ext-icon" viewBox="0 0 24 24" aria-hidden="true">' +
      '<path fill="currentColor" d="M3 9v6h4l5 5V4L7 9H3zm13.5 3c0-1.77-1.02-3.29-2.5-4.03v8.05c1.48-.73 2.5-2.25 2.5-4.02zM14 3.23v2.06c2.89.86 5 3.54 5 6.71s-2.11 5.85-5 6.71v2.06c4.01-.91 7-4.49 7-8.77s-2.99-7.86-7-8.77z"/>' +
      '</svg>' +
      '<span>Play in 5.1</span>';

    const upmixLabel = document.createElement('label');
    upmixLabel.className = 'yt51-ext-upmix';
    upmixLabel.title = 'Upmix stereo videos to 5.1 channels';
    const upmixChk = document.createElement('input');
    upmixChk.type = 'checkbox';
    upmixLabel.append(upmixChk, document.createTextNode('Upmix'));

    const status = document.createElement('span');
    status.className = 'yt51-ext-status';

    wrap.append(btn, upmixLabel, status);

    let clearTimer = null;
    function setStatus(text) {
      status.textContent = text;
      if (clearTimer) clearTimeout(clearTimer);
      if (text) {
        clearTimer = setTimeout(() => {
          status.textContent = '';
        }, 4500);
      }
    }

    btn.addEventListener('click', () => {
      if (!isWatchPage()) {
        setStatus('Open a video first');
        return;
      }
      pauseBrowserVideo();
      setStatus('Launching 5.1...');
      chrome.runtime.sendMessage(
        { action: 'play_51', url: window.location.href, upmix: upmixChk.checked },
        (res) => {
          if (chrome.runtime.lastError) {
            setStatus('Run install_extension.bat');
            return;
          }
          setStatus(res && res.ok ? 'Playing in mpv (5.1)' : (res && res.error) || 'Launch failed');
        }
      );
    });

    return wrap;
  }

  function findMountTarget() {
    const selectors = [
      'ytd-watch-metadata #actions #top-level-buttons-computed',
      'ytd-watch-metadata #actions-inner',
      '#above-the-fold #actions',
      'ytd-watch-flexy #below',
    ];
    for (const sel of selectors) {
      const el = document.querySelector(sel);
      if (el) return el;
    }
    return null;
  }

  function mount() {
    const existing = document.getElementById(CONTAINER_ID);
    if (!isWatchPage()) {
      if (existing) existing.remove();
      return;
    }
    if (existing) return;

    const target = findMountTarget();
    if (!target) return;

    const controls = createControls();
    target.appendChild(controls);
  }

  mount();
  window.addEventListener('yt-navigate-finish', () => setTimeout(mount, 250));

  let debounce = null;
  const observer = new MutationObserver(() => {
    if (debounce) return;
    debounce = setTimeout(() => {
      debounce = null;
      mount();
    }, 400);
  });
  observer.observe(document.documentElement, { childList: true, subtree: true });
})();
