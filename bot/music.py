"""Music search and download helpers using yt-dlp."""

from __future__ import annotations

import asyncio
import logging
import random
from pathlib import Path
from typing import Tuple

import yt_dlp

from .config import CONFIG

LOGGER = logging.getLogger(__name__)


def _ydl_opts(output_path: Path) -> dict:
    return {
        "format": "bestaudio/best",
        "outtmpl": str(output_path / "%(title)s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "ignoreerrors": True,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ],
    }


def _download_track_sync(query: str, output_dir: Path) -> Tuple[Path, dict]:
    output_dir.mkdir(parents=True, exist_ok=True)

    search_query = f"ytsearch1:{query}"
    opts = _ydl_opts(output_dir)

    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(search_query, download=True)
        if not info:
            raise RuntimeError("Не удалось найти трек")

        entries = info.get("entries") or []
        entry = entries[0] if entries else info
        filename = ydl.prepare_filename(entry).rsplit(".", 1)[0] + ".mp3"
        path = Path(filename)

        return path, entry


async def download_track(query: str, output_dir: Path | None = None) -> Tuple[Path, dict]:
    output_dir = output_dir or CONFIG.download_dir
    try:
        return await asyncio.to_thread(_download_track_sync, query, output_dir)
    except Exception as exc:  # pragma: no cover
        LOGGER.exception("Failed to download track via yt-dlp: %s", exc)
        raise


def pick_ad_message() -> str:
    return random.choice(CONFIG.ad_messages)
