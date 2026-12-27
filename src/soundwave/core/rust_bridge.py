"""Puente de integración completo con el backend nativo en Rust (soundwave_core v0.2+).

Cubre las 4 fases del backend:
- Fase 1: Escáner paralelo (walkdir + rayon), Metadatos (lofty), Waveforms (symphonia), Colores (image)
- Fase 2: SQLite WAL (rusqlite), Smart Playlists, M3U8/PLS, FolderWatcher (notify)
- Fase 3: Letras (.lrc + tags + LRCLIB), Last.fm (firma MD5 + HTTP), Sync JSON + WebDAV
- Fase 4: Gestor de cola (RustQueueManager), Ecualizador ISO, AutoEQ paramétrico, ReplayGain y Espectro

Si la extensión PyO3 no está compilada o se define SOUNDWAVE_DISABLE_RUST=1,
todos los módulos usan automáticamente la implementación Python de respaldo.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Optional

_DISABLE_ENV = os.environ.get("SOUNDWAVE_DISABLE_RUST", "").strip().lower() in {
    "1",
    "true",
    "yes",
}

_rust: Any = None
if not _DISABLE_ENV:
    try:
        import soundwave_core as _rust_mod  # type: ignore[import-not-found]

        _rust = _rust_mod
    except Exception:
        _rust = None


def is_rust_enabled() -> bool:
    """Indica si soundwave_core está cargado y habilitado."""
    if os.environ.get("SOUNDWAVE_DISABLE_RUST", "").strip().lower() in {"1", "true", "yes"}:
        return False
    return _rust is not None


def get_backend_info() -> str:
    """Devuelve una descripción legible del backend activo."""
    if is_rust_enabled():
        ver = getattr(_rust, "version", lambda: "0.2.0")()
        return f"Rust nativo (soundwave_core v{ver})"
    if os.environ.get("SOUNDWAVE_DISABLE_RUST", "").strip().lower() in {"1", "true", "yes"}:
        return "Python (Rust deshabilitado por SOUNDWAVE_DISABLE_RUST)"
    return "Python (fallback; ejecuta ./build-rust.sh para activar Rust)"


# ─── Fase 1: Metadatos, Escáner, Waveforms y Colores ─────────────────────────

def rust_is_music_file(path: Path | str) -> Optional[bool]:
    if not is_rust_enabled():
        return None
    return bool(_rust.is_music_file(str(path)))


def rust_read_metadata(filepath: str) -> Optional[dict[str, Any]]:
    if not is_rust_enabled():
        return None
    return _rust.read_metadata(filepath)


def rust_extract_embedded_art(filepath: str) -> Optional[bytes]:
    if not is_rust_enabled():
        return None
    return _rust.extract_embedded_art(filepath)


def rust_scan_directories(
    directories: list[Path],
    existing_stats: dict[str, tuple[float, int]],
) -> Optional[tuple[list[dict[str, Any]], int]]:
    if not is_rust_enabled():
        return None
    dir_strs = [str(d) for d in directories]
    clean_stats = {
        str(k): (float(v[0]), max(0, int(v[1])))
        for k, v in existing_stats.items()
    }
    return _rust.scan_directories(dir_strs, clean_stats)


def rust_generate_waveform_data(filepath: str, num_points: int = 150) -> Optional[list[float]]:
    if not is_rust_enabled():
        return None
    return list(_rust.generate_waveform_data(filepath, int(num_points)))


def rust_extract_dominant_colors(
    image_path: Path | str,
    num_colors: int = 3,
    sample_size: int = 64,
) -> Optional[list[tuple[int, int, int]]]:
    if not is_rust_enabled():
        return None
    raw = _rust.extract_dominant_colors(str(image_path), int(num_colors), int(sample_size))
    return [(int(r), int(g), int(b)) for r, g, b in raw]


def rust_get_theme_colors_from_art(
    art_path: Optional[Path | str],
) -> Optional[tuple[str, str, str]]:
    if not is_rust_enabled():
        return None
    arg = str(art_path) if art_path is not None else None
    bg, accent, fg = _rust.get_theme_colors_from_art(arg)
    return str(bg), str(accent), str(fg)


# ─── Fase 2: SQLite, Smart Playlists, M3U8 y Watcher ─────────────────────────

def create_rust_database(db_path: Path | str) -> Any:
    if _rust is None or not hasattr(_rust, "RustDatabase"):
        return None
    path_str = str(db_path)
    if path_str == ":memory:":
        return None
    return _rust.RustDatabase(path_str)


def create_rust_watcher() -> Any:
    if not is_rust_enabled() or not hasattr(_rust, "RustFolderWatcher"):
        return None
    return _rust.RustFolderWatcher()


def rust_import_playlist_from_m3u8(
    db_path: Path | str,
    m3u8_path: Path | str,
    music_dirs: list[Path | str],
) -> Optional[str]:
    if not is_rust_enabled() or str(db_path) == ":memory:":
        return None
    return str(
        _rust.import_playlist_from_m3u8(
            str(db_path),
            str(m3u8_path),
            [str(d) for d in music_dirs],
        )
    )


def rust_export_playlist_to_m3u8(
    db_path: Path | str,
    playlist_id: int,
    target_path: Path | str,
    also_export_pls: bool = False,
) -> bool:
    if not is_rust_enabled() or str(db_path) == ":memory:":
        return False
    _rust.export_playlist_to_m3u8(
        str(db_path),
        int(playlist_id),
        str(target_path),
        bool(also_export_pls),
    )
    return True


# ─── Fase 3: Letras, Last.fm y Sincronización ────────────────────────────────

def rust_parse_lrc_text(text: str) -> Optional[list[tuple[int, str]]]:
    if not is_rust_enabled():
        return None
    return _rust.parse_lrc_text(text)


def rust_parse_lrc_file(filepath: Path | str) -> Optional[list[tuple[int, str]]]:
    if not is_rust_enabled():
        return None
    return _rust.parse_lrc_file(str(filepath))


def rust_search_lrc_file(song_path: Path | str) -> Optional[list[tuple[int, str]]]:
    if not is_rust_enabled():
        return None
    return _rust.search_lrc_file(str(song_path))


def rust_extract_embedded_lyrics(filepath: Path | str) -> Optional[list[tuple[int, str]]]:
    if not is_rust_enabled():
        return None
    return _rust.extract_embedded_lyrics(str(filepath))


def rust_search_lrclib(
    artist: str,
    title: str,
    album: str = "",
    duration: int = 0,
    song_path: Optional[Path | str] = None,
    cache_dir: Optional[Path | str] = None,
) -> Optional[list[tuple[int, str]]]:
    if not is_rust_enabled():
        return None
    return _rust.search_lrclib(
        artist,
        title,
        album,
        int(duration or 0),
        str(song_path) if song_path else None,
        str(cache_dir) if cache_dir else None,
    )


def rust_get_lyrics(
    artist: str,
    title: str,
    album: str = "",
    duration: int = 0,
    song_path: Optional[Path | str] = None,
    cache_dir: Optional[Path | str] = None,
) -> Optional[list[tuple[int, str]]]:
    if not is_rust_enabled():
        return None
    return _rust.get_lyrics(
        artist,
        title,
        album,
        int(duration or 0),
        str(song_path) if song_path else None,
        str(cache_dir) if cache_dir else None,
    )


def rust_lastfm_sign(params: dict[str, Any], api_secret: str) -> Optional[str]:
    if not is_rust_enabled():
        return None
    str_params = {str(k): str(v) for k, v in params.items()}
    return str(_rust.lastfm_sign(str_params, api_secret))


def rust_lastfm_request(base_url: str, params: dict[str, Any]) -> Optional[dict[str, Any]]:
    if not is_rust_enabled():
        return None
    str_params = {str(k): str(v) for k, v in params.items()}
    raw_json = _rust.lastfm_request(base_url, str_params)
    return json.loads(raw_json)


def rust_export_library_dict(db_path: Path | str) -> Optional[dict[str, Any]]:
    if not is_rust_enabled() or str(db_path) == ":memory:":
        return None
    raw = _rust.export_library_json(str(db_path))
    return json.loads(raw)


def rust_import_library_dict(db_path: Path | str, data: dict[str, Any]) -> bool:
    if not is_rust_enabled() or str(db_path) == ":memory:":
        return False
    _rust.import_library_json(str(db_path), json.dumps(data))
    return True


def rust_sync_with_local_folder(db_path: Path | str, folder_path: str) -> Optional[bool]:
    if not is_rust_enabled() or str(db_path) == ":memory:":
        return None
    return bool(_rust.sync_with_local_folder(str(db_path), str(folder_path)))


def rust_sync_with_webdav(
    db_path: Path | str,
    webdav_url: str,
    username: str,
    password: str,
    remote_filename: str = "soundwave_sync.json",
) -> Optional[bool]:
    if not is_rust_enabled() or str(db_path) == ":memory:":
        return None
    return bool(
        _rust.sync_with_webdav(
            str(db_path),
            webdav_url,
            username or "",
            password or "",
            remote_filename,
        )
    )


# ─── Fase 4: Cola, Ecualizador, AutoEQ, ReplayGain y Espectro ────────────────

def create_rust_queue_manager() -> Any:
    if not is_rust_enabled() or not hasattr(_rust, "RustQueueManager"):
        return None
    return _rust.RustQueueManager()


def rust_clamp_gain(value: float) -> Optional[float]:
    if not is_rust_enabled():
        return None
    return float(_rust.clamp_gain(float(value)))


def rust_interpolate_gains(
    src_freqs: list[float],
    src_gains: list[float],
    dst_freqs: list[float],
) -> Optional[list[float]]:
    if not is_rust_enabled():
        return None
    return list(
        _rust.interpolate_gains(
            [float(x) for x in src_freqs],
            [float(x) for x in src_gains],
            [float(x) for x in dst_freqs],
        )
    )


def rust_get_eq_preset(
    name: str,
    n_bands: int,
    user_presets: dict[str, list[float]],
) -> Optional[list[float]]:
    if not is_rust_enabled():
        return None
    clean_custom = {
        str(k): [float(x) for x in v]
        for k, v in (user_presets or {}).items()
    }
    return list(_rust.get_eq_preset(name, int(n_bands), clean_custom))


def rust_gains_for_engine(ui_bands: list[float], n_bands: int) -> Optional[list[float]]:
    if not is_rust_enabled():
        return None
    return list(_rust.gains_for_engine([float(x) for x in ui_bands], int(n_bands)))


def rust_compute_engine_band_gains(
    eq_bands: list[float],
    n_bands: int,
    enabled: bool,
    preamp: float,
) -> Optional[list[float]]:
    if not is_rust_enabled():
        return None
    return list(
        _rust.compute_engine_band_gains(
            [float(x) for x in eq_bands],
            int(n_bands),
            bool(enabled),
            float(preamp),
        )
    )


def rust_parse_autoeq_parametric(
    text: str,
    target_freqs: list[float],
) -> Optional[tuple[list[float], float]]:
    if not is_rust_enabled():
        return None
    gains, preamp = _rust.parse_autoeq_parametric(text, [float(f) for f in target_freqs])
    return list(gains), float(preamp)


def rust_compute_replaygain_volume(
    base_volume: float,
    mode: str,
    track_gain: float,
    album_gain: float,
) -> Optional[float]:
    if not is_rust_enabled():
        return None
    return float(
        _rust.compute_replaygain_volume(
            float(base_volume),
            str(mode),
            float(track_gain),
            float(album_gain),
        )
    )


def rust_parse_spectrum_structure(struct_str: str) -> Optional[list[float]]:
    if not is_rust_enabled():
        return None
    return list(_rust.parse_spectrum_structure(struct_str))


def rust_extract_autoeq_parametric_filters(
    text: str,
) -> Optional[tuple[list[dict[str, Any]], float]]:
    if not is_rust_enabled() or not hasattr(_rust, "extract_autoeq_parametric_filters"):
        return None
    raw_filters, preamp = _rust.extract_autoeq_parametric_filters(text)
    filters = [
        {
            "enabled": True,
            "kind": str(kind),
            "freq": float(fc),
            "gain": round(float(g), 2),
            "q": round(float(q), 2),
        }
        for kind, fc, g, q in raw_filters
    ]
    return filters, float(preamp)


def rust_synthesize_dsp_snapshot(
    enabled: bool,
    eq_mode: str,
    graphic_n_bands: int,
    graphic_gains: list[float],
    parametric_bands: list[dict[str, Any]],
    preamp_db: float = 0.0,
    bass_db: float = 0.0,
    treble_db: float = 0.0,
    balance: float = 0.0,
    auto_headroom: bool = True,
    peak_limiter: bool = True,
    compressor: bool = False,
    curve_samples: int = 200,
) -> Optional[dict[str, Any]]:
    if not is_rust_enabled() or not hasattr(_rust, "synthesize_dsp_snapshot"):
        return None
    p_tuples = [
        (
            bool(b.get("enabled", True)),
            str(b.get("kind", "PK")),
            float(b.get("freq", 1000.0)),
            float(b.get("gain", 0.0)),
            float(b.get("q", 1.0)),
        )
        for b in (parametric_bands or [])
    ]
    return dict(
        _rust.synthesize_dsp_snapshot(
            bool(enabled),
            str(eq_mode),
            int(graphic_n_bands),
            [float(g) for g in (graphic_gains or [])],
            p_tuples,
            float(preamp_db),
            float(bass_db),
            float(treble_db),
            float(balance),
            bool(auto_headroom),
            bool(peak_limiter),
            bool(compressor),
            int(curve_samples),
        )
    )
