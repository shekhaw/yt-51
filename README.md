# YouTube 5.1 — Browser Extension & Surround Player

Browse YouTube in your regular browser (Chrome or Edge) and hand off playback to `mpv` + `yt-dlp` configured for **5.1 surround sound** over Windows WASAPI.

- **Chrome / Edge extension**: Adds **Play in 5.1**, **Playlist**, **Upmix**, **Repeat**, **Autoplay** (Up Next queue), **Link**, and **`5.1`** hover buttons on mini thumbnails.
- **Standalone 5.1 Player (`YouTube 5.1.exe`)**: Opens the `mpv` 5.1 player directly (no separate browser window) and stays ready for instant track switching over IPC.

---

## Why I Made This

I have a 5.1 surround sound setup connected to my PC, but YouTube in a regular web browser only outputs stereo (2.0) — even on videos that have 5.1 audio tracks or when you want stereo spread across all speakers.

I built **YouTube 5.1** so I can browse YouTube normally and, with one click, pause the browser video and hand it straight to `mpv` over Windows WASAPI with true 6-channel 5.1 output (or real-time stereo-to-5.1 upmixing when a video is stereo-only).

---

## Screenshots

### Borderless `mpv` 5.1 Player with Floating Translucent Controls
![mpv 5.1 Player](docs/screenshots/mpv-player.png)

---

## How It Works

1. Click **Play in 5.1** (under the video in Chrome/Edge, on YouTube Music, or in the desktop app), or hover any **mini thumbnail** and click its **`5.1`** pill.
2. The browser video pauses automatically.
3. `mpv` launches borderless (`--no-border`) with `--ao=wasapi --audio-channels=5.1` and requests the highest available surround audio track via `yt-dlp`:
   ```text
   bestvideo+bestaudio[audio_channels>=6] / ec-3 / ac-3 / best
   ```
4. **Controls**:
   - **Autoplay**: Enabled by default—automatically queues YouTube's Up Next videos into `mpv` so the next video plays automatically when the current one ends.
   - **48fps**: Uses VapourSynth RIFE AI on your GPU to interpolate 24/30fps videos to 48fps (pair with `1080p` or `720p` for best performance).
   - **Audio Selector**: Press **`A`** (or click **`Audio`** on the player bar) to open a selectable list for **5.1 Native**, **5.1 Upmix**, **Stereo**, **48fps AI RIFE**, or switching audio tracks.
   - **Upmix**: Routes stereo audio across all 6 channels using FFmpeg's `pan=5.1` filter (`FL`, `FR`, `FC`, `LFE`, `BL`, `BR`).
   - **Repeat**: Loops the current video or entire playlist (`--loop-playlist=inf`).
   - **Playlist**: Appears when viewing a playlist or `list=` URL to queue all tracks in `mpv`.
   - **Link**: Paste any shared YouTube or YouTube Music video/playlist URL and press `Enter` to play it directly in 5.1.

---

## Setup (Windows)

### 1. Install Dependencies
Make sure **Python 3.10+** is installed, then run **`setup.bat`** (installs `pywebview`, `yt-dlp`, `ffmpeg`, `deno`, and `mpv`):
```bat
setup.bat
```

### 2. Enable 5.1 Surround in Windows
Open **Sound settings → More sound settings**, select your speaker, S/PDIF, or HDMI/AV receiver output → **Configure** → **5.1 Surround**.

---

## Usage

### Option A: Chrome / Edge Extension (Recommended)
1. Run **`install_extension.bat`** to register the `com.yt51.player` Native Messaging Host for Chrome and Edge.
2. Open `chrome://extensions` or `edge://extensions` and enable **Developer mode**.
3. Click **Load unpacked** and select the **`extension/`** folder.
4. Open any YouTube video and click **Play in 5.1** under the player.

### Option B: Standalone Desktop App
1. Download **`YouTube 5.1.exe`** from [Releases](https://github.com/shekhaw/yt-51/releases) (or build it locally with **`build.bat`**, or run **`run.bat`** / `python app.py`).
2. Browse YouTube and click **Play in 5.1** in the bottom-right corner on any video or Short.

### Useful `mpv` Shortcuts
| Key | Action |
| :--- | :--- |
| `F` or Double-Click | Toggle fullscreen |
| `Space` | Play / Pause |
| `←` / `→` | Seek 5 seconds |
| `9` / `0` | Volume down / up |
| `Q` | Close player |

---

## Project Structure

| Path | Purpose |
| :--- | :--- |
| `app.py` | Desktop WebView2 app, binary discovery, and `mpv` 5.1 launcher |
| `extension/` | Chrome & Edge Manifest V3 extension (`manifest.json`, `content.js`, `background.js`, `styles.css`) |
| `native_host.py` / `native_host.bat` | Native Messaging bridge used by the browser extension |
| `install_extension.bat` | Registers `com.yt51.player` in Windows Registry for Chrome & Edge |
| `setup.bat` | Installs `pywebview`, `yt-dlp`, and `mpv` via `pip` and `winget` |
| `run.bat` | Launches the standalone desktop app |
| `build.bat` | Packages `app.py` into `dist\YouTube 5.1.exe` using PyInstaller |
