"""Native Messaging Host for the YouTube 5.1 Chrome/Edge extension."""

from __future__ import annotations

import json
import struct
import sys

from app import Api


def read_message() -> dict | None:
    """Read a length-prefixed JSON message from stdin."""
    raw_len = sys.stdin.buffer.read(4)
    if len(raw_len) < 4:
        return None
    msg_len = struct.unpack("<I", raw_len)[0]
    raw_msg = sys.stdin.buffer.read(msg_len)
    if len(raw_msg) < msg_len:
        return None
    return json.loads(raw_msg.decode("utf-8"))


def send_message(payload: dict) -> None:
    """Write a length-prefixed JSON response to stdout."""
    encoded = json.dumps(payload).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("<I", len(encoded)))
    sys.stdout.buffer.write(encoded)
    sys.stdout.buffer.flush()


def main() -> int:
    msg = read_message()
    if not msg:
        send_message({"ok": False, "error": "Empty request"})
        return 1

    url = msg.get("url", "")
    upmix = bool(msg.get("upmix", False))
    repeat = bool(msg.get("repeat", False))
    smooth_60fps = bool(msg.get("smooth_60fps", False))
    max_height = msg.get("max_height")
    play_playlist = msg.get("play_playlist")
    queue = msg.get("queue") or []
    res = Api().play_51(
        url,
        upmix_stereo=upmix,
        repeat=repeat,
        smooth_60fps=smooth_60fps,
        max_height=max_height,
        play_playlist=play_playlist,
        queue=queue,
        detached=True,
    )
    send_message(res)
    return 0


if __name__ == "__main__":
    sys.exit(main())
