"""Cliente YouTube Music InnerTube con verificación estricta de título, artista y duración."""

from __future__ import annotations

from typing import Any, Callable, Optional

from soundwave.library.lyrics.track_matcher import (
    lyrics_span_plausible,
    primary_artist,
    select_matching_ytmusic_candidates,
)
from soundwave.library.lyrics.ttml import http_post_json

YTMUSIC_API_BASE = "https://music.youtube.com/youtubei/v1"
_YTM_SONGS_FILTER = "EgWKAQIIAWoKEAkQBRAKEAMQBA%3D%3D"


def _find_values_by_key(obj: Any, target_key: str) -> list[Any]:
    found: list[Any] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == target_key:
                found.append(v)
            found.extend(_find_values_by_key(v, target_key))
    elif isinstance(obj, list):
        for item in obj:
            found.extend(_find_values_by_key(item, target_key))
    return found


def query_ytmusic_lyrics(
    artist: str,
    title: str,
    duration: int = 0,
    post_json_fn: Callable[[str, dict[str, Any], float], Optional[dict[str, Any]]] = http_post_json,
) -> Optional[list[tuple[int, str]]]:
    if not title:
        return None
    query = f"{primary_artist(artist) or artist} {title}".strip()
    web_ctx = {
        "context": {
            "client": {"clientName": "WEB_REMIX", "clientVersion": "1.20241118.01.00", "hl": "es", "gl": "US"}
        }
    }
    search_resp = post_json_fn(
        f"{YTMUSIC_API_BASE}/search",
        {**web_ctx, "query": query, "params": _YTM_SONGS_FILTER},
        5.0,
    )
    if not search_resp:
        return None

    candidates = select_matching_ytmusic_candidates(search_resp, title, artist, duration)
    if not candidates:
        return None

    for candidate in candidates[:2]:
        next_resp = post_json_fn(
            f"{YTMUSIC_API_BASE}/next",
            {**web_ctx, "videoId": candidate.video_id},
            5.0,
        )
        if not next_resp:
            continue

        browse_ids = [
            b for b in _find_values_by_key(next_resp, "browseId")
            if isinstance(b, str) and b.upper().startswith("MPLY")
        ]
        if not browse_ids:
            continue

        android_ctx = {
            "context": {
                "client": {
                    "clientName": "ANDROID_MUSIC",
                    "clientVersion": "7.27.52",
                    "androidSdkVersion": 34,
                    "hl": "es",
                    "gl": "US",
                }
            },
            "browseId": browse_ids[0],
        }
        browse_resp = post_json_fn(f"{YTMUSIC_API_BASE}/browse", android_ctx, 5.5)
        if not browse_resp:
            continue

        for t_list in _find_values_by_key(browse_resp, "timedLyricsData"):
            if not isinstance(t_list, list):
                continue
            synced: list[tuple[int, str]] = []
            for item in t_list:
                if not isinstance(item, dict):
                    continue
                txt = str(item.get("lyricLine") or "").strip()
                cue = item.get("cueRange") or {}
                try:
                    start_ms = int(cue.get("startTimeMilliseconds", 0))
                except (TypeError, ValueError):
                    start_ms = 0
                if txt:
                    synced.append((max(0, start_ms), txt))
            if synced:
                synced.sort(key=lambda x: x[0])
                if lyrics_span_plausible(synced, duration):
                    return synced

        for shelf in _find_values_by_key(browse_resp, "description"):
            if isinstance(shelf, dict) and isinstance(shelf.get("runs"), list):
                full_txt = "".join(str(r.get("text", "")) for r in shelf["runs"] if isinstance(r, dict)).strip()
                if full_txt:
                    return [(0, ln.strip()) for ln in full_txt.splitlines() if ln.strip()]
    return None
