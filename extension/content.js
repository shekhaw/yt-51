(() => {
  const CONTAINER_ID = 'yt51-ext-wrap';
  let dismissedFloating = false;

  const state = {
    upmix: false,
    repeat: false,
    autoplay: true,
    smooth60: false,
    maxHeight: null,
  };

  function getVideoId(urlStr) {
    try {
      const u = new URL(urlStr, window.location.origin);
      return u.searchParams.get('v') || '';
    } catch (_) {
      return '';
    }
  }

  function collectUpNextQueue(currentUrl) {
    if (!state.autoplay) return [];
    const currentId = getVideoId(currentUrl);
    const seen = new Set(currentId ? [currentId] : []);
    const queue = [];
    const anchors = document.querySelectorAll(
      'ytd-playlist-panel-video-renderer a[href*="/watch"], ' +
      'ytd-watch-next-secondary-results-renderer a[href*="/watch"], ' +
      'ytd-compact-video-renderer a[href*="/watch"], ' +
      'yt-lockup-view-model a[href*="/watch"], ' +
      'ytd-rich-item-renderer a[href*="/watch"], ' +
      'ytd-video-renderer a[href*="/watch"], ' +
      'ytmusic-player-queue-item a[href*="/watch"]'
    );
    for (const a of anchors) {
      const href = a.getAttribute('href');
      if (!href) continue;
      let fullUrl;
      try {
        fullUrl = new URL(href, window.location.origin);
      } catch (_) {
        continue;
      }
      const vid = fullUrl.searchParams.get('v');
      if (!vid || seen.has(vid)) continue;
      seen.add(vid);
      queue.push(`${window.location.origin}/watch?v=${vid}`);
    }
    return queue;
  }

  function isYouTubeSite() {
    const h = window.location.hostname.toLowerCase();
    return h === 'youtube.com' || h.endsWith('.youtube.com') || h === 'youtu.be';
  }

  function isPlayablePage() {
    if (!isYouTubeSite()) {
      return document.querySelectorAll('video').length > 0;
    }
    const p = window.location.pathname;
    return p.startsWith('/watch') || p.startsWith('/shorts/') || p.startsWith('/playlist');
  }

  function hasPlaylistInPage() {
    return isYouTubeSite() && (window.location.href.includes('list=') || window.location.pathname.startsWith('/playlist'));
  }

  function getDirectVideoOrPageUrl() {
    if (isYouTubeSite()) return window.location.href;
    for (const v of document.querySelectorAll('video')) {
      const src = v.currentSrc || v.src || '';
      if (src && !src.startsWith('blob:') && /\.(mp4|webm|mkv|m3u8|mpd)(\?|$)/i.test(src)) {
        return src;
      }
    }
    return window.location.href;
  }

  function pauseBrowserVideo() {
    document.querySelectorAll('video').forEach((v) => {
      try {
        v.pause();
      } catch (_) {}
    });
  }

  function sendPlay(url, playPlaylist = null, onResult = null) {
    pauseBrowserVideo();
    const queue = isYouTubeSite() && !playPlaylist ? collectUpNextQueue(url) : [];
    chrome.runtime.sendMessage(
      {
        action: 'play_51',
        url,
        upmix: state.upmix,
        repeat: state.repeat,
        smooth_60fps: state.smooth60,
        max_height: state.maxHeight,
        play_playlist: playPlaylist,
        queue,
      },
      (res) => {
        if (onResult) {
          if (chrome.runtime.lastError) {
            onResult({ ok: false, error: 'Run install_extension.bat' });
          } else {
            onResult(res || { ok: false, error: 'Launch failed' });
          }
        }
      }
    );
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

    const plBtn = document.createElement('button');
    plBtn.type = 'button';
    plBtn.className = 'yt51-ext-chip-btn';
    plBtn.textContent = 'Playlist';
    plBtn.title = 'Play entire playlist in 5.1';
    plBtn.style.display = hasPlaylistInPage() ? 'inline-flex' : 'none';

    const upmixLabel = document.createElement('label');
    upmixLabel.className = 'yt51-ext-toggle';
    upmixLabel.title = 'Upmix stereo videos to 5.1 channels';
    const upmixChk = document.createElement('input');
    upmixChk.type = 'checkbox';
    upmixChk.checked = state.upmix;
    upmixChk.addEventListener('change', () => { state.upmix = upmixChk.checked; });
    upmixLabel.append(upmixChk, document.createTextNode('Upmix'));

    const repeatLabel = document.createElement('label');
    repeatLabel.className = 'yt51-ext-toggle';
    repeatLabel.title = 'Loop video or playlist in mpv';
    const repeatChk = document.createElement('input');
    repeatChk.type = 'checkbox';
    repeatChk.checked = state.repeat;
    repeatChk.addEventListener('change', () => { state.repeat = repeatChk.checked; });
    repeatLabel.append(repeatChk, document.createTextNode('Repeat'));

    const autoLabel = document.createElement('label');
    autoLabel.className = 'yt51-ext-toggle';
    autoLabel.title = 'Auto-queue Up Next videos from YouTube';
    const autoChk = document.createElement('input');
    autoChk.type = 'checkbox';
    autoChk.checked = state.autoplay;
    autoChk.addEventListener('change', () => { state.autoplay = autoChk.checked; });
    autoLabel.append(autoChk, document.createTextNode('Autoplay'));

    const fpsLabel = document.createElement('label');
    fpsLabel.className = 'yt51-ext-toggle';
    fpsLabel.title = 'AI 48fps RIFE interpolation on your GPU';
    const fpsChk = document.createElement('input');
    fpsChk.type = 'checkbox';
    fpsChk.checked = state.smooth60;
    fpsChk.addEventListener('change', () => { state.smooth60 = fpsChk.checked; });
    fpsLabel.append(fpsChk, document.createTextNode('48fps'));

    const resSelect = document.createElement('select');
    resSelect.className = 'yt51-ext-select';
    resSelect.title = 'Max video resolution';
    [
      { label: 'Max', value: '' },
      { label: '1080p', value: '1080' },
      { label: '720p', value: '720' },
    ].forEach((opt) => {
      const o = document.createElement('option');
      o.value = opt.value;
      o.textContent = opt.label;
      resSelect.appendChild(o);
    });
    resSelect.value = state.maxHeight ? String(state.maxHeight) : '';
    resSelect.addEventListener('change', () => {
      state.maxHeight = resSelect.value ? Number(resSelect.value) : null;
    });

    const linkBtn = document.createElement('button');
    linkBtn.type = 'button';
    linkBtn.className = 'yt51-ext-chip-btn';
    linkBtn.textContent = 'Link';
    linkBtn.title = 'Paste a YouTube or YouTube Music playlist/video link';

    const linkInput = document.createElement('input');
    linkInput.type = 'text';
    linkInput.className = 'yt51-ext-link-input';
    linkInput.placeholder = 'Paste playlist or video URL + Enter';
    linkInput.style.display = 'none';

    const status = document.createElement('span');
    status.className = 'yt51-ext-status';

    wrap.append(btn, plBtn, upmixLabel, repeatLabel, autoLabel, fpsLabel, resSelect, linkBtn, linkInput, status);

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

    function triggerPlay(url, playPlaylist = null) {
      setStatus('Launching 5.1...');
      sendPlay(url, playPlaylist, (res) => {
        setStatus(res.ok ? 'Playing in mpv (5.1)' : res.error || 'Launch failed');
      });
    }

    btn.addEventListener('click', () => {
      if (!isPlayablePage() && isYouTubeSite()) {
        setStatus('Open a video or playlist first');
        return;
      }
      const targetUrl = getDirectVideoOrPageUrl();
      triggerPlay(targetUrl, isYouTubeSite() && window.location.pathname.startsWith('/playlist'));
    });

    plBtn.addEventListener('click', () => {
      triggerPlay(window.location.href, true);
    });

    linkBtn.addEventListener('click', () => {
      const open = linkInput.style.display === 'none';
      linkInput.style.display = open ? 'inline-block' : 'none';
      if (open) linkInput.focus();
    });

    linkInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && linkInput.value.trim()) {
        const val = linkInput.value.trim();
        linkInput.value = '';
        linkInput.style.display = 'none';
        triggerPlay(val, val.includes('list=') || val.includes('/playlist'));
      } else if (e.key === 'Escape') {
        linkInput.style.display = 'none';
      }
    });

    return wrap;
  }

  function findMountTarget() {
    const selectors = [
      'ytd-watch-metadata #actions #top-level-buttons-computed',
      'ytd-watch-metadata #actions-inner',
      '#above-the-fold #actions',
      'ytd-playlist-header-renderer .metadata-buttons-wrapper',
      'ytmusic-player-bar #right-controls',
      'ytd-watch-flexy #below',
    ];
    for (const sel of selectors) {
      const el = document.querySelector(sel);
      if (el) return el;
    }
    return null;
  }

  function injectThumbnailButtons() {
    const thumbs = document.querySelectorAll(
      'ytd-thumbnail, yt-thumbnail-view-model, ytmusic-two-row-item-renderer'
    );
    thumbs.forEach((thumb) => {
      if (thumb.querySelector('.yt51-thumb-btn')) return;
      const anchor =
        thumb.querySelector('a[href*="/watch"], a[href*="/shorts/"], a[href*="/playlist"]') ||
        thumb
          .closest(
            'ytd-rich-item-renderer, ytd-video-renderer, ytd-compact-video-renderer, ytd-grid-video-renderer, ytd-playlist-video-renderer, yt-lockup-view-model'
          )
          ?.querySelector('a[href*="/watch"], a[href*="/shorts/"], a[href*="/playlist"]');
      if (!anchor) return;

      if (getComputedStyle(thumb).position === 'static') {
        thumb.style.position = 'relative';
      }

      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'yt51-thumb-btn';
      btn.textContent = '5.1';
      btn.title = 'Play in 5.1 (mpv)';
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        const url = new URL(anchor.getAttribute('href'), window.location.origin).href;
        const isPl = url.includes('/playlist');
        sendPlay(url, isPl);
      });
      thumb.appendChild(btn);
    });
  }

  function mount() {
    if (isYouTubeSite()) {
      injectThumbnailButtons();
    }

    const existing = document.getElementById(CONTAINER_ID);
    const onMusic = window.location.hostname === 'music.youtube.com';

    if (!isYouTubeSite()) {
      if (dismissedFloating || document.querySelectorAll('video').length === 0) {
        if (existing) existing.remove();
        return;
      }
      if (existing) return;
      if (!document.body) return;
      const controls = createControls();
      controls.classList.add('yt51-ext-floating');
      const closeBtn = document.createElement('button');
      closeBtn.type = 'button';
      closeBtn.className = 'yt51-ext-close';
      closeBtn.textContent = '×';
      closeBtn.title = 'Hide bar on this page';
      closeBtn.addEventListener('click', () => {
        dismissedFloating = true;
        controls.remove();
      });
      controls.appendChild(closeBtn);
      document.body.appendChild(controls);
      return;
    }

    if (!isPlayablePage() && !onMusic) {
      if (existing) existing.remove();
      return;
    }
    if (existing) {
      const plBtn = existing.querySelector('.yt51-ext-chip-btn');
      if (plBtn) plBtn.style.display = hasPlaylistInPage() ? 'inline-flex' : 'none';
      return;
    }

    const target = findMountTarget();
    if (!target) return;

    target.appendChild(createControls());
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
