"""YouTube 5.1 Surround Browser & Player.

Embeds youtube.com in a native Windows WebView2 window (via pywebview) and
hands video playback off to mpv + yt-dlp configured for 5.1 surround output.
"""

from __future__ import annotations

import glob
import json
import os
import shutil
import subprocess
import sys
import threading
import urllib.parse
import webview


YOUTUBE_HOME = "https://www.youtube.com"

# Preferred format order: true 6-channel / Dolby / Opus 5.1 first, then best available.
YTDL_FORMAT = (
    "bestvideo+bestaudio[audio_channels>=6]/"
    "bestvideo+bestaudio[acodec*=ec-3]/"
    "bestvideo+bestaudio[acodec*=ac-3]/"
    "bestvideo+bestaudio/best"
)

# Minimal, translucent glassmorphic OSC styling for mpv.
OSC_SCRIPT_OPTS = (
    "osc-layout=slimbox,"
    "osc-seekbarstyle=knob,"
    "osc-boxalpha=115,"
    "osc-hidetimeout=1200,"
    "osc-fadeduration=250,"
    "osc-vidscale=no,"
    "osc-scalewindowed=0.85,"
    "osc-scalefullscreen=0.85,"
    "osc-deadzonesize=0.65,"
    "osc-barmargin=24"
)

# Standard stereo -> 5.1 upmix filter using FFmpeg's pan filter (built into mpv).
UPMIX_FILTER = (
    "lavfi=[pan=5.1|"
    "FL=FL|FR=FR|"
    "FC=0.5*FL+0.5*FR|"
    "LFE=0.5*FL+0.5*FR|"
    "BL=0.7*FL|BR=0.7*FR]"
)

OVERLAY_JS = r"""
(() => {
  if (window.__yt51Installed) return;
  window.__yt51Installed = true;

  const style = document.createElement('style');
  style.textContent = `
    .yt51-thumb-btn {
      position: absolute;
      top: 8px;
      left: 8px;
      z-index: 200;
      padding: 4px 9px;
      border: 1px solid rgba(255,255,255,0.22);
      border-radius: 999px;
      background: rgba(18, 18, 22, 0.78);
      backdrop-filter: blur(8px);
      color: #fff;
      font-family: Segoe UI, system-ui, sans-serif;
      font-size: 11px;
      font-weight: 700;
      cursor: pointer;
      opacity: 0;
      transition: opacity 0.15s ease, background-color 0.15s ease, transform 0.1s ease;
      pointer-events: auto;
    }
    ytd-thumbnail:hover .yt51-thumb-btn,
    yt-thumbnail-view-model:hover .yt51-thumb-btn,
    ytmusic-two-row-item-renderer:hover .yt51-thumb-btn,
    .yt51-thumb-btn:focus-visible {
      opacity: 1;
    }
    .yt51-thumb-btn:hover {
      background: #ff2d55;
      border-color: #ff2d55;
      transform: scale(1.05);
    }
  `;
  (document.head || document.documentElement).appendChild(style);

  const bar = document.createElement('div');
  bar.id = 'yt51-bar';
  Object.assign(bar.style, {
    position: 'fixed',
    bottom: '18px',
    right: '18px',
    zIndex: '2147483647',
    display: 'flex',
    alignItems: 'center',
    gap: '8px',
    padding: '8px 12px',
    borderRadius: '999px',
    background: 'rgba(18, 18, 22, 0.88)',
    color: '#fff',
    fontFamily: 'Segoe UI, system-ui, sans-serif',
    fontSize: '13px',
    boxShadow: '0 8px 24px rgba(0,0,0,0.45)',
    border: '1px solid rgba(255,255,255,0.14)',
    backdropFilter: 'blur(10px)',
  });

  function mkBtn(text, bg) {
    const b = document.createElement('button');
    b.textContent = text;
    Object.assign(b.style, {
      background: bg,
      color: '#fff',
      border: 'none',
      borderRadius: '999px',
      padding: '6px 12px',
      fontWeight: '600',
      cursor: 'pointer',
      fontSize: '12px',
    });
    return b;
  }

  function mkChk(labelText) {
    const lbl = document.createElement('label');
    Object.assign(lbl.style, {
      display: 'flex',
      alignItems: 'center',
      gap: '4px',
      cursor: 'pointer',
      userSelect: 'none',
      color: '#d4d4d8',
      fontSize: '12px',
    });
    const chk = document.createElement('input');
    chk.type = 'checkbox';
    chk.checked = false;
    lbl.append(chk, document.createTextNode(labelText));
    return { lbl, chk };
  }

  const playBtn = mkBtn('Play in 5.1', '#ff2d55');
  const plBtn = mkBtn('Playlist', 'rgba(255,255,255,0.14)');
  const linkBtn = mkBtn('Link', 'rgba(255,255,255,0.14)');
  const { lbl: upmixLabel, chk: upmixChk } = mkChk('Upmix');
  const { lbl: repeatLabel, chk: repeatChk } = mkChk('Repeat');

  const linkInput = document.createElement('input');
  linkInput.type = 'text';
  linkInput.placeholder = 'Paste playlist or video URL + Enter';
  Object.assign(linkInput.style, {
    display: 'none',
    width: '220px',
    padding: '5px 10px',
    borderRadius: '999px',
    border: '1px solid rgba(255,255,255,0.2)',
    background: 'rgba(255,255,255,0.08)',
    color: '#fff',
    fontSize: '12px',
    outline: 'none',
  });

  const statusSpan = document.createElement('span');
  statusSpan.style.color = '#a1a1aa';
  statusSpan.style.fontSize = '12px';

  bar.append(playBtn, plBtn, upmixLabel, repeatLabel, linkBtn, linkInput, statusSpan);

  function pauseWebVideo() {
    document.querySelectorAll('video').forEach(v => {
      try { v.pause(); } catch (_) {}
    });
  }

  async function launch51(url, playPlaylist = null) {
    pauseWebVideo();
    statusSpan.textContent = 'Launching 5.1...';
    try {
      const res = await window.pywebview.api.play_51(url, upmixChk.checked, repeatChk.checked, playPlaylist);
      statusSpan.textContent = res.ok ? 'Playing in mpv (5.1)' : res.error;
    } catch (err) {
      statusSpan.textContent = 'Launch failed';
    }
    setTimeout(() => { statusSpan.textContent = ''; }, 4000);
  }

  function updateButtons() {
    const href = window.location.href;
    const hasList = href.includes('list=') || href.includes('/playlist');
    plBtn.style.display = hasList ? 'inline-block' : 'none';
  }

  function injectThumbnails() {
    const thumbs = document.querySelectorAll('ytd-thumbnail, yt-thumbnail-view-model, ytmusic-two-row-item-renderer');
    thumbs.forEach(thumb => {
      if (thumb.querySelector('.yt51-thumb-btn')) return;
      const anchor = thumb.querySelector('a[href*="/watch"], a[href*="/shorts/"], a[href*="/playlist"]')
        || thumb.closest('ytd-rich-item-renderer, ytd-video-renderer, ytd-compact-video-renderer, ytd-grid-video-renderer, ytd-playlist-video-renderer, yt-lockup-view-model')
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
        launch51(url, isPl);
      });
      thumb.appendChild(btn);
    });
  }

  function mountBar() {
    if (!document.getElementById('yt51-bar') && document.body) {
      document.body.appendChild(bar);
    }
    updateButtons();
    injectThumbnails();
  }
  mountBar();
  setInterval(mountBar, 1200);

  playBtn.addEventListener('click', () => {
    const url = window.location.href;
    if (!url.includes('/watch') && !url.includes('/shorts/') && !url.includes('/playlist')) {
      statusSpan.textContent = 'Open a video or playlist first';
      setTimeout(() => { statusSpan.textContent = ''; }, 2500);
      return;
    }
    launch51(url, url.includes('/playlist'));
  });

  plBtn.addEventListener('click', () => {
    launch51(window.location.href, true);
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
      launch51(val, val.includes('list=') || val.includes('/playlist'));
    } else if (e.key === 'Escape') {
      linkInput.style.display = 'none';
    }
  });
})();
"""


def _find_first_existing(candidates: list[str]) -> str | None:
    """Return the first existing file path from literal paths or glob patterns."""
    for pattern in candidates:
        if "*" in pattern:
            matches = sorted(glob.glob(pattern, recursive=True))
            if matches and os.path.isfile(matches[0]):
                return matches[0]
        elif os.path.isfile(pattern):
            return pattern
    return None


def find_binaries() -> tuple[str | None, str | None]:
    """Return paths to mpv and yt-dlp from PATH or standard Windows install locations."""
    local_app = os.environ.get("LOCALAPPDATA", "")
    prog_files = os.environ.get("ProgramFiles", r"C:\Program Files")
    prog_files_x86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")

    mpv_path = shutil.which("mpv") or _find_first_existing([
        os.path.join(prog_files, "MPV Player", "mpv.exe"),
        os.path.join(prog_files_x86, "MPV Player", "mpv.exe"),
        os.path.join(local_app, "Programs", "mpv", "mpv.exe"),
        os.path.join(local_app, "Microsoft", "WinGet", "Links", "mpv.exe"),
        os.path.join(local_app, "Microsoft", "WinGet", "Packages", "shinchiro.mpv_*", "**", "mpv.exe"),
    ])

    ytdlp_path = shutil.which("yt-dlp") or _find_first_existing([
        os.path.join(local_app, "Microsoft", "WinGet", "Links", "yt-dlp.exe"),
        os.path.join(local_app, "Microsoft", "WinGet", "Packages", "yt-dlp.yt-dlp_*", "yt-dlp.exe"),
    ])

    return mpv_path, ytdlp_path


def _build_subprocess_env(ytdlp_path: str) -> dict[str, str]:
    """Ensure yt-dlp, ffmpeg, and deno directories are on PATH for mpv's ytdl_hook."""
    env = os.environ.copy()
    extra_dirs: list[str] = [os.path.dirname(ytdlp_path)]
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        for pattern in (
            os.path.join(local_app, "Microsoft", "WinGet", "Packages", "yt-dlp.FFmpeg_*", "*", "bin"),
            os.path.join(local_app, "Microsoft", "WinGet", "Packages", "DenoLand.Deno_*"),
        ):
            extra_dirs.extend(p for p in glob.glob(pattern) if os.path.isdir(p))
    current_path = env.get("PATH", "")
    env["PATH"] = os.pathsep.join(extra_dirs + ([current_path] if current_path else []))
    return env


def is_valid_youtube_video_url(url: str) -> bool:
    """Validate that url is an http(s) YouTube or YouTube Music video/playlist URL."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return False
    host = (parsed.hostname or "").lower()
    if not (host == "youtube.com" or host.endswith(".youtube.com") or host == "youtu.be"):
        return False
    return (
        "/watch" in parsed.path
        or "/shorts/" in parsed.path
        or "/playlist" in parsed.path
        or "list=" in parsed.query
        or host == "youtu.be"
    )


PIPE_PATH = r"\\.\pipe\yt51_mpv"


def _send_to_running_mpv(url: str, upmix_stereo: bool, repeat: bool, raw_opts: str) -> bool:
    """If an mpv instance is already listening on PIPE_PATH, load the new URL in-place."""
    commands = [
        {"command": ["set_property", "af", UPMIX_FILTER if upmix_stereo else ""]},
        {"command": ["set_property", "loop-playlist", "inf" if repeat else "no"]},
        {"command": ["set_property", "ytdl-raw-options", raw_opts]},
        {"command": ["loadfile", url, "replace"]},
    ]
    try:
        with open(PIPE_PATH, "r+b", buffering=0) as pipe:
            for cmd in commands:
                pipe.write((json.dumps(cmd) + "\n").encode("utf-8"))
            pipe.flush()
        return True
    except OSError:
        return False


class Api:
    """Bridge exposed to the YouTube WebView for launching 5.1 playback."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._proc: subprocess.Popen | None = None

    def play_51(
        self,
        url: str,
        upmix_stereo: bool = False,
        repeat: bool = False,
        play_playlist: bool | None = None,
        detached: bool = False,
    ) -> dict:
        """Reuse an open mpv instance via IPC or launch a new one in 5.1."""
        if not is_valid_youtube_video_url(url):
            return {"ok": False, "error": "Not a YouTube video or playlist URL"}

        parsed = urllib.parse.urlparse(url)
        use_playlist = (
            play_playlist
            if play_playlist is not None
            else ("/playlist" in parsed.path or ("list=" in parsed.query and "/watch" not in parsed.path))
        )
        raw_opts = "yes-playlist=,no-write-subs=" if use_playlist else "no-write-subs="

        with self._lock:
            if _send_to_running_mpv(url, upmix_stereo, repeat, raw_opts):
                return {"ok": True}

            mpv_path, ytdlp_path = find_binaries()
            if not mpv_path:
                return {"ok": False, "error": "mpv not found (run setup.bat)"}
            if not ytdlp_path:
                return {"ok": False, "error": "yt-dlp not found (run setup.bat)"}

            cmd = [
                mpv_path,
                "--ao=wasapi",
                "--audio-channels=5.1",
                f"--ytdl-format={YTDL_FORMAT}",
                f"--ytdl-raw-options={raw_opts}",
                f"--script-opts=ytdl_hook-ytdl_path={ytdlp_path},{OSC_SCRIPT_OPTS}",
                f"--input-ipc-server={PIPE_PATH}",
                "--force-window=yes",
                "--no-border",
                "--keep-open=no",
            ]
            if repeat:
                cmd.append("--loop-playlist=inf")
            if upmix_stereo:
                cmd.append(f"--af={UPMIX_FILTER}")
            cmd.append(url)

            env = _build_subprocess_env(ytdlp_path)
            popen_kwargs: dict = {"env": env}
            if detached:
                popen_kwargs.update(
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
                )

            if self._proc and self._proc.poll() is None:
                self._proc.terminate()
            self._proc = subprocess.Popen(cmd, **popen_kwargs)

        return {"ok": True}


def on_loaded(window: webview.Window) -> None:
    """Inject the floating 5.1 control bar whenever a page finishes loading."""
    try:
        window.evaluate_js(OVERLAY_JS)
    except Exception:
        pass


def main() -> int:
    mpv_path, ytdlp_path = find_binaries()
    if not mpv_path or not ytdlp_path:
        print("Warning: mpv or yt-dlp was not found on PATH. Run setup.bat first.")

    api = Api()
    window = webview.create_window(
        "YouTube 5.1",
        YOUTUBE_HOME,
        js_api=api,
        width=1280,
        height=820,
    )
    window.events.loaded += lambda: on_loaded(window)
    webview.start()
    return 0


if __name__ == "__main__":
    sys.exit(main())
