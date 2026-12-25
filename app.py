"""YouTube 5.1 Surround Browser & Player.

Embeds youtube.com in a native Windows WebView2 window (via pywebview) and
hands video playback off to mpv + yt-dlp configured for 5.1 surround output.
"""

from __future__ import annotations

import glob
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
    background: 'rgba(18, 18, 22, 0.92)',
    color: '#fff',
    fontFamily: 'Segoe UI, system-ui, sans-serif',
    fontSize: '13px',
    boxShadow: '0 8px 24px rgba(0,0,0,0.45)',
    border: '1px solid rgba(255,255,255,0.14)',
    backdropFilter: 'blur(8px)',
  });

  const playBtn = document.createElement('button');
  playBtn.textContent = 'Play in 5.1';
  Object.assign(playBtn.style, {
    background: '#ff2d55',
    color: '#fff',
    border: 'none',
    borderRadius: '999px',
    padding: '6px 14px',
    fontWeight: '600',
    cursor: 'pointer',
    fontSize: '13px',
  });

  const upmixLabel = document.createElement('label');
  Object.assign(upmixLabel.style, {
    display: 'flex',
    alignItems: 'center',
    gap: '5px',
    cursor: 'pointer',
    userSelect: 'none',
    color: '#d4d4d8',
  });
  const upmixChk = document.createElement('input');
  upmixChk.type = 'checkbox';
  upmixChk.checked = false;
  upmixLabel.append(upmixChk, document.createTextNode('Upmix stereo'));

  const statusSpan = document.createElement('span');
  statusSpan.style.color = '#a1a1aa';
  statusSpan.style.fontSize = '12px';

  bar.append(playBtn, upmixLabel, statusSpan);

  function mountBar() {
    if (!document.getElementById('yt51-bar') && document.body) {
      document.body.appendChild(bar);
    }
  }
  mountBar();
  setInterval(mountBar, 1500);

  function pauseWebVideo() {
    document.querySelectorAll('video').forEach(v => {
      try { v.pause(); } catch (_) {}
    });
  }

  playBtn.addEventListener('click', async () => {
    const url = window.location.href;
    if (!url.includes('/watch') && !url.includes('/shorts/')) {
      statusSpan.textContent = 'Open a video first';
      setTimeout(() => { statusSpan.textContent = ''; }, 2500);
      return;
    }
    pauseWebVideo();
    statusSpan.textContent = 'Launching 5.1...';
    try {
      const res = await window.pywebview.api.play_51(url, upmixChk.checked);
      statusSpan.textContent = res.ok ? 'Playing in mpv (5.1)' : res.error;
    } catch (err) {
      statusSpan.textContent = 'Launch failed';
    }
    setTimeout(() => { statusSpan.textContent = ''; }, 4000);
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
    """Validate that url is an http(s) YouTube watch or shorts URL."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return False
    host = (parsed.hostname or "").lower()
    if not (host == "youtube.com" or host.endswith(".youtube.com") or host == "youtu.be"):
        return False
    return "/watch" in parsed.path or "/shorts/" in parsed.path or host == "youtu.be"


class Api:
    """Bridge exposed to the YouTube WebView for launching 5.1 playback."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._proc: subprocess.Popen | None = None

    def play_51(self, url: str, upmix_stereo: bool = False, detached: bool = False) -> dict:
        """Stop any previous mpv instance and play the given YouTube URL in 5.1."""
        if not is_valid_youtube_video_url(url):
            return {"ok": False, "error": "Not a YouTube video URL"}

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
            f"--script-opts=ytdl_hook-ytdl_path={ytdlp_path},{OSC_SCRIPT_OPTS}",
            "--force-window=yes",
            "--no-border",
            "--keep-open=no",
        ]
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

        with self._lock:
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
