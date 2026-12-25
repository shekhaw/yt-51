# YouTube 5.1 Browser & Player

Browse real YouTube inside a desktop window and play videos in **5.1 surround sound** using `mpv` + `yt-dlp` over Windows WASAPI.

## Setup (Windows)

1. Make sure **Python 3.10+** is installed.
2. Double-click **`setup.bat`** (installs `pywebview`, `yt-dlp`, and `mpv`).
3. In Windows **Sound settings → More sound settings**, select your speaker/HDMI/AV receiver → **Configure** → **5.1 Surround**.

## Usage (Desktop App)

1. Double-click **`run.bat`**.
2. Browse or search YouTube normally.
3. Open any video and click **`Play in 5.1`** in the bottom-right corner.
   - If the video has a native 5.1 audio track, `mpv` will play all 6 channels.
   - If the video is stereo-only, check **`Upmix stereo`** to spread it across your 5.1 speakers.

## Usage (Chrome / Edge Extension)

1. Double-click **`install_extension.bat`** (already registered if setup was run).
2. Open `chrome://extensions` or `edge://extensions` and enable **Developer mode**.
3. Click **Load unpacked** and select the **`extension`** folder.
4. Open any YouTube video — a **`Play in 5.1`** button (and **`Upmix`** toggle) will appear under the video. Clicking it pauses the browser video and opens it in `mpv` with 5.1 sound.
