"""YouTube 5.1 Surround Player.

Launches mpv + yt-dlp configured for 5.1 surround output over Windows WASAPI,
and supports instant track switching & Up Next queueing via named-pipe IPC.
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


def build_ytdl_format(max_height: int | None = None) -> str:
    """Build yt-dlp format selector prioritizing 60fps + 5.1 audio, optionally capped by height."""
    h = f"[height<={int(max_height)}]" if max_height in (720, 1080) else ""
    return (
        f"bestvideo[fps>=50]{h}+bestaudio[audio_channels>=6]/"
        f"bestvideo[fps>=50]{h}+bestaudio[acodec*=ec-3]/"
        f"bestvideo[fps>=50]{h}+bestaudio[acodec*=ac-3]/"
        f"bestvideo{h}+bestaudio[audio_channels>=6]/"
        f"bestvideo{h}+bestaudio[acodec*=ec-3]/"
        f"bestvideo{h}+bestaudio[acodec*=ac-3]/"
        f"bestvideo[fps>=50]{h}+bestaudio/"
        f"bestvideo{h}+bestaudio/"
        f"best{h}/best"
    )


YTDL_FORMAT = build_ytdl_format()

# Minimal, translucent glassmorphic OSC styling for mpv.
OSC_SCRIPT_OPTS = (
    "osc-layout=box,"
    "osc-seekbarstyle=knob,"
    "osc-boxalpha=115,"
    "osc-hidetimeout=1200,"
    "osc-fadeduration=250,"
    "osc-vidscale=no,"
    "osc-scalewindowed=0.9,"
    "osc-scalefullscreen=0.9,"
    "osc-deadzonesize=0.65,"
    "osc-barmargin=20"
)

# Standard stereo -> 5.1 upmix filter using FFmpeg's pan filter (built into mpv).
UPMIX_FILTER = (
    "lavfi=[pan=5.1|"
    "FL=FL|FR=FR|"
    "FC=0.5*FL+0.5*FR|"
    "LFE=0.5*FL+0.5*FR|"
    "BL=0.7*FL|BR=0.7*FR]"
)

PIPE_PATH = r"\\.\pipe\yt51_mpv"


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
    """Ensure yt-dlp, ffmpeg, deno, and VapourSynth directories are on PATH for mpv."""
    env = os.environ.copy()
    extra_dirs: list[str] = [os.path.dirname(ytdlp_path)]
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        for pattern in (
            os.path.join(local_app, "Microsoft", "WinGet", "Packages", "yt-dlp.FFmpeg_*", "*", "bin"),
            os.path.join(local_app, "Microsoft", "WinGet", "Packages", "DenoLand.Deno_*"),
            os.path.join(local_app, "Programs", "Python", "Python3*", "Lib", "site-packages", "vapoursynth"),
            os.path.join(local_app, "Programs", "Python", "Python3*"),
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


def _rife_vf_arg() -> str:
    """Return the mpv VapourSynth RIFE 60fps video filter string if rife_60fps.vpy exists."""
    vpy = _resource_path("rife_60fps.vpy")
    if os.path.isfile(vpy):
        escaped = vpy.replace("\\", "/")
        return f"vapoursynth=file=%{len(escaped)}%{escaped}:buffered-frames=4:concurrent-frames=4"
    return ""


def _send_to_running_mpv(
    url: str,
    upmix_stereo: bool,
    repeat: bool,
    smooth_60fps: bool,
    ytdl_fmt: str,
    raw_opts: str,
    queue: list[str] | None = None,
) -> bool:
    """If an mpv instance is already listening on PIPE_PATH, load the new URL and queue in-place."""
    vf_val = _rife_vf_arg() if smooth_60fps else ""
    commands: list[dict] = [
        {"command": ["set_property", "af", UPMIX_FILTER if upmix_stereo else ""]},
        {"command": ["set_property", "loop-playlist", "inf" if repeat else "no"]},
        {"command": ["set_property", "vf", vf_val]},
        {"command": ["set_property", "ytdl-format", ytdl_fmt]},
        {"command": ["set_property", "ytdl-raw-options", raw_opts]},
        {"command": ["loadfile", url, "replace"]},
    ]
    for next_url in queue or []:
        if is_valid_youtube_video_url(next_url):
            commands.append({"command": ["loadfile", next_url, "append"]})

    try:
        with open(PIPE_PATH, "r+b", buffering=0) as pipe:
            for cmd in commands:
                pipe.write((json.dumps(cmd) + "\n").encode("utf-8"))
            pipe.flush()
        return True
    except OSError:
        return False


def _resource_path(filename: str) -> str:
    """Resolve bundled data files both in source mode and PyInstaller onefile mode."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, filename)


def _base_mpv_cmd(
    mpv_path: str,
    ytdlp_path: str,
    raw_opts: str = "no-write-subs=",
    upmix_stereo: bool = False,
    repeat: bool = False,
    smooth_60fps: bool = False,
    ytdl_fmt: str = YTDL_FORMAT,
) -> list[str]:
    """Build the common mpv command-line arguments for 5.1 WASAPI playback."""
    cmd = [
        mpv_path,
        "--ao=wasapi",
        "--audio-channels=5.1",
        "--hwdec=auto-copy",
        f"--ytdl-format={ytdl_fmt}",
        f"--ytdl-raw-options={raw_opts}",
        f"--script-opts=ytdl_hook-ytdl_path={ytdlp_path},{OSC_SCRIPT_OPTS}",
        f"--input-ipc-server={PIPE_PATH}",
        "--force-window=immediate",
        "--no-border",
        "--keep-open=no",
    ]
    audio_lua = _resource_path("mpv_audio_menu.lua")
    if os.path.isfile(audio_lua):
        cmd.append(f"--script={audio_lua}")
    if repeat:
        cmd.append("--loop-playlist=inf")
    if smooth_60fps:
        vf_arg = _rife_vf_arg()
        if vf_arg:
            cmd.append(f"--vf={vf_arg}")
    if upmix_stereo:
        cmd.append(f"--af={UPMIX_FILTER}")
    return cmd


class Api:
    """Controller for launching and queuing 5.1 playback in mpv."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._proc: subprocess.Popen | None = None

    def play_51(
        self,
        url: str,
        upmix_stereo: bool = False,
        repeat: bool = False,
        smooth_60fps: bool = False,
        max_height: int | None = None,
        play_playlist: bool | None = None,
        queue: list[str] | None = None,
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
        ytdl_fmt = build_ytdl_format(max_height)
        clean_queue = [] if use_playlist else [u for u in (queue or []) if is_valid_youtube_video_url(u)]

        with self._lock:
            if _send_to_running_mpv(url, upmix_stereo, repeat, smooth_60fps, ytdl_fmt, raw_opts, clean_queue):
                return {"ok": True}

            mpv_path, ytdlp_path = find_binaries()
            if not mpv_path:
                return {"ok": False, "error": "mpv not found (run setup.bat)"}
            if not ytdlp_path:
                return {"ok": False, "error": "yt-dlp not found (run setup.bat)"}

            cmd = _base_mpv_cmd(mpv_path, ytdlp_path, raw_opts, upmix_stereo, repeat, smooth_60fps, ytdl_fmt)
            cmd.append(url)
            cmd.extend(clean_queue)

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


def main() -> int:
    """Open the standalone 5.1 mpv player (or play a URL passed via CLI)."""
    if len(sys.argv) > 1 and is_valid_youtube_video_url(sys.argv[1]):
        res = Api().play_51(sys.argv[1], detached=True)
        if not res.get("ok"):
            print(res.get("error", "Launch failed"))
            return 1
        return 0

    mpv_path, ytdlp_path = find_binaries()
    if not mpv_path or not ytdlp_path:
        print("mpv or yt-dlp was not found. Run setup.bat first.")
        return 1

    cmd = _base_mpv_cmd(mpv_path, ytdlp_path)
    cmd.extend(["--idle=yes", "--geometry=1280x720"])
    subprocess.Popen(cmd, env=_build_subprocess_env(ytdlp_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
