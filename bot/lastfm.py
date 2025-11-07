"""Last.fm API client for MelodyForge."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import aiohttp

from .config import CONFIG

LOGGER = logging.getLogger(__name__)

API_URL = "https://ws.audioscrobbler.com/2.0/"


class LastFMClient:
    """Thin async wrapper around the Last.fm API."""

    def __init__(self, api_key: str) -> None:
        self._api_key = api_key
        self._session: aiohttp.ClientSession | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10))
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    async def _request(self, params: dict[str, Any]) -> dict[str, Any]:
        session = await self._get_session()
        query = params | {"api_key": self._api_key, "format": "json"}
        async with session.get(API_URL, params=query) as response:
            response.raise_for_status()
            data = await response.json()
            if "error" in data:
                LOGGER.warning("Last.fm API error: %s", data)
            return data

    async def search_tracks(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        params = {"method": "track.search", "track": query, "limit": limit}
        data = await self._request(params)
        matches = data.get("results", {}).get("trackmatches", {}).get("track", [])
        return matches if isinstance(matches, list) else [matches]

    async def get_similar_tracks(self, artist: str, track: str, limit: int = 5) -> list[dict[str, Any]]:
        params = {"method": "track.getsimilar", "artist": artist, "track": track, "limit": limit}
        data = await self._request(params)
        matches = data.get("similartracks", {}).get("track", [])
        return matches if isinstance(matches, list) else [matches]

    async def get_artist_top_tracks(self, artist: str, limit: int = 5) -> list[dict[str, Any]]:
        params = {"method": "artist.gettoptracks", "artist": artist, "limit": limit}
        data = await self._request(params)
        matches = data.get("toptracks", {}).get("track", [])
        return matches if isinstance(matches, list) else [matches]

    async def get_tag_top_tracks(self, tag: str, limit: int = 5) -> list[dict[str, Any]]:
        params = {"method": "tag.gettoptracks", "tag": tag, "limit": limit}
        data = await self._request(params)
        matches = data.get("tracks", {}).get("track", [])
        return matches if isinstance(matches, list) else [matches]


_client: LastFMClient | None = None
_lock = asyncio.Lock()


async def get_lastfm_client() -> LastFMClient:
    global _client
    async with _lock:
        if _client is None:
            _client = LastFMClient(CONFIG.lastfm_api_key)
        return _client

