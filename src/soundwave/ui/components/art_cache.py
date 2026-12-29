"""Caché LRU en memoria para carátulas escaladas y selección aleatoria de portada para listas."""

from __future__ import annotations

from collections import OrderedDict
import json
import os
from pathlib import Path
import random
import threading
from typing import Any, Optional, Sequence

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf

from soundwave.library.metadata.album_art import CACHE_DIR as ART_CACHE_DIR, get_art_path

_MAX_TEXTURE_CACHE = 320
_LOCK = threading.Lock()
_TEXTURE_LRU: OrderedDict[tuple[str, int, int, bool], Gdk.Texture] = OrderedDict()
_PLAYLIST_COVERS_MEM: Optional[dict[str, dict[str, int]]] = None


def _playlist_covers_file() -> Path:
    base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return base / "soundwave" / "playlist_covers.json"


def _load_playlist_cover_map() -> dict[str, dict[str, int]]:
    global _PLAYLIST_COVERS_MEM
    if _PLAYLIST_COVERS_MEM is not None:
        return _PLAYLIST_COVERS_MEM
    p = _playlist_covers_file()
    if p.exists():
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                _PLAYLIST_COVERS_MEM = {
                    str(k): v for k, v in raw.items() if isinstance(v, dict)
                }
                return _PLAYLIST_COVERS_MEM
        except Exception:
            pass
    _PLAYLIST_COVERS_MEM = {}
    return _PLAYLIST_COVERS_MEM


def _save_playlist_cover_map(mapping: dict[str, dict[str, int]]) -> None:
    try:
        p = _playlist_covers_file()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(mapping), encoding="utf-8")
    except Exception:
        pass


def clear_texture_cache() -> None:
    global _PLAYLIST_COVERS_MEM
    with _LOCK:
        _TEXTURE_LRU.clear()
        _PLAYLIST_COVERS_MEM = None


def load_cached_scaled_texture(
    path: Path | str,
    size: int = 136,
    preserve_aspect: bool = False,
) -> Optional[Gdk.Texture]:
    """Carga y escala una imagen a Gdk.Texture reutilizando una caché LRU en RAM."""
    p = Path(path)
    if not p.exists():
        return None
    try:
        mtime_ns = p.stat().st_mtime_ns
    except OSError:
        return None

    key = (str(p), mtime_ns, int(size), bool(preserve_aspect))
    with _LOCK:
        hit = _TEXTURE_LRU.get(key)
        if hit is not None:
            _TEXTURE_LRU.move_to_end(key)
            return hit

    try:
        pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
            str(p), int(size), int(size), bool(preserve_aspect)
        )
        if not pixbuf:
            return None
        texture = Gdk.Texture.new_for_pixbuf(pixbuf)
    except Exception:
        return None

    with _LOCK:
        _TEXTURE_LRU[key] = texture
        _TEXTURE_LRU.move_to_end(key)
        while len(_TEXTURE_LRU) > _MAX_TEXTURE_CACHE:
            _TEXTURE_LRU.popitem(last=False)
    return texture


def _resolve_song_art_file(db: Any, song_id: int) -> Optional[Path]:
    for ext in (".jpg", ".png"):
        cand = ART_CACHE_DIR / f"{song_id}{ext}"
        if cand.exists():
            return cand
    try:
        art_path = get_art_path(song_id, db)
        if art_path and Path(art_path).exists():
            return Path(art_path)
    except Exception:
        pass
    return None


def load_representative_art_texture(
    db: Any,
    song_or_id: Any,
    size: int = 136,
    preserve_aspect: bool = False,
) -> Optional[Gdk.Texture]:
    """Resuelve rápidamente la portada cacheada en disco o embebida y devuelve su Gdk.Texture desde LRU."""
    if song_or_id is None:
        return None
    rep_id = getattr(song_or_id, "id", song_or_id)
    if isinstance(rep_id, int):
        art_file = _resolve_song_art_file(db, rep_id)
        if art_file is not None:
            return load_cached_scaled_texture(art_file, size=size, preserve_aspect=preserve_aspect)
    try:
        art_path = get_art_path(song_or_id, db)
        if art_path and Path(art_path).exists():
            return load_cached_scaled_texture(art_path, size=size, preserve_aspect=preserve_aspect)
    except Exception:
        pass
    return None


def resolve_random_playlist_cover_song_id(
    db: Any,
    playlist_id: Optional[int],
    song_ids: Sequence[int],
    force_repick: bool = False,
) -> Optional[int]:
    """
    Elige al azar una canción con carátula válida dentro de la lista de reproducción.
    Se vuelve a sortear automáticamente cuando se agregan canciones nuevas, cuando la pista
    elegida sale de la lista o cuando el usuario solicita otra carátula al azar.
    """
    valid_ids = [int(sid) for sid in song_ids if sid is not None]
    if not valid_ids:
        return None

    key = str(playlist_id) if playlist_id is not None else ""
    with _LOCK:
        mapping = _load_playlist_cover_map()
        entry = mapping.get(key) if key else None

    stored_sid = int(entry["song_id"]) if (entry and "song_id" in entry) else None
    stored_count = int(entry.get("count", 0)) if entry else 0

    needs_pick = (
        force_repick
        or stored_sid is None
        or stored_sid not in valid_ids
        or len(valid_ids) > stored_count
    )

    if not needs_pick and stored_sid is not None:
        if _resolve_song_art_file(db, stored_sid) is not None:
            return stored_sid

    pool = list(dict.fromkeys(valid_ids))
    if force_repick and stored_sid in pool and len(pool) > 1:
        pool = [sid for sid in pool if sid != stored_sid]
    random.SystemRandom().shuffle(pool)

    chosen_sid: Optional[int] = None
    # 1. Priorizar pistas cuya carátula ya está extraída en caché para respuesta instantánea
    for sid in pool:
        if any((ART_CACHE_DIR / f"{sid}{ext}").exists() for ext in (".jpg", ".png")):
            chosen_sid = sid
            break

    # 2. Si ninguna está pre-extraída aún, inspeccionar una muestra aleatoria de hasta 18 pistas
    if chosen_sid is None:
        for sid in pool[:18]:
            if _resolve_song_art_file(db, sid) is not None:
                chosen_sid = sid
                break

    if chosen_sid is None and stored_sid in valid_ids and _resolve_song_art_file(db, stored_sid):
        chosen_sid = stored_sid

    if chosen_sid is not None and key:
        with _LOCK:
            mapping = _load_playlist_cover_map()
            mapping[key] = {"song_id": chosen_sid, "count": len(valid_ids)}
            _save_playlist_cover_map(mapping)
    return chosen_sid


def load_random_playlist_art_texture(
    db: Any,
    playlist_id: Optional[int],
    song_ids: Sequence[int],
    size: int = 148,
    force_repick: bool = False,
) -> Optional[Gdk.Texture]:
    """Devuelve la textura de portada escalada de una canción aleatoria de la lista."""
    chosen_sid = resolve_random_playlist_cover_song_id(
        db, playlist_id, song_ids, force_repick=force_repick
    )
    if chosen_sid is None:
        return None
    return load_representative_art_texture(db, chosen_sid, size=size, preserve_aspect=False)
