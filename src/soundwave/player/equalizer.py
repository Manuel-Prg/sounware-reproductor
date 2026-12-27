"""
Definición de frecuencias, presets genéricos y funciones de utilidad
para el ecualizador gráfico de Soundwave.
"""
from __future__ import annotations

from soundwave.core.rust_bridge import (
    is_rust_enabled,
    rust_clamp_gain,
    rust_gains_for_engine,
    rust_get_eq_preset,
    rust_interpolate_gains,
)

# ──────────────────────────────────────────────────────────────────
# Frecuencias estándar ISO por número de bandas (incluye 31 bandas 1/3 octava)
# ──────────────────────────────────────────────────────────────────

BANDS_31 = [
    ("20",     20.0),  ("25",     25.0),  ("31.5",   31.5),  ("40",     40.0),
    ("50",     50.0),  ("63",     63.0),  ("80",     80.0),  ("100",   100.0),
    ("125",   125.0),  ("160",   160.0),  ("200",   200.0),  ("250",   250.0),
    ("315",   315.0),  ("400",   400.0),  ("500",   500.0),  ("630",   630.0),
    ("800",   800.0),  ("1k",   1000.0),  ("1.25k", 1250.0), ("1.6k",  1600.0),
    ("2k",   2000.0),  ("2.5k", 2500.0),  ("3.15k", 3150.0), ("4k",    4000.0),
    ("5k",   5000.0),  ("6.3k", 6300.0),  ("8k",    8000.0), ("10k",  10000.0),
    ("12.5k", 12500.0), ("16k", 16000.0), ("20k",  20000.0),
]

BANDS_15 = [
    ("25",    25),   ("40",    40),   ("63",    63),
    ("100",  100),   ("160",  160),   ("250",  250),
    ("400",  400),   ("630",  630),   ("1k",  1000),
    ("1.6k", 1600),  ("2.5k", 2500),  ("4k",  4000),
    ("6.3k", 6300),  ("10k", 10000),  ("16k", 16000),
]

BANDS_10 = [
    ("31",    31),   ("63",    63),   ("125",  125),
    ("250",  250),   ("500",  500),   ("1k",  1000),
    ("2k",  2000),   ("4k",  4000),   ("8k",  8000),
    ("16k", 16000),
]

BANDS_5 = [
    ("63",    63),   ("250",  250),   ("1k",  1000),
    ("4k",  4000),   ("16k", 16000),
]

BANDS_3 = [
    ("250",  250),   ("1k",  1000),   ("4k",  4000),
]

# Map n_bands → frequency table
BANDS_BY_MODE: dict[int, list[tuple[str, float]]] = {
    3:  BANDS_3,
    5:  BANDS_5,
    10: BANDS_10,
    15: BANDS_15,
    31: BANDS_31,
}

BAND_MODES = [3, 5, 10, 15, 31]
UI_BAND_MODES = [5, 10, 15, 31]

DEFAULT_PARAMETRIC_BANDS: list[dict] = [
    {"enabled": True, "kind": "LSC", "freq": 80.0,   "gain": 0.0, "q": 0.71},
    {"enabled": True, "kind": "PK",  "freq": 250.0,  "gain": 0.0, "q": 1.20},
    {"enabled": True, "kind": "PK",  "freq": 1000.0, "gain": 0.0, "q": 1.40},
    {"enabled": True, "kind": "PK",  "freq": 3500.0, "gain": 0.0, "q": 1.60},
    {"enabled": True, "kind": "HSC", "freq": 9500.0, "gain": 0.0, "q": 0.71},
]

# Default (legacy) 10-band alias for engine compatibility
BAND_FREQUENCIES = BANDS_10


# ──────────────────────────────────────────────────────────────────
# Generic genre presets (10 bands, mapped up/down for other modes)
# ──────────────────────────────────────────────────────────────────

_PRESETS_10: dict[str, list[float]] = {
    "Plano":   [0.0] * 10,
    "Clásica": [4.0, 2.0, 0.0, -1.0, -1.0,  1.0,  2.0,  3.0,  4.0,  5.0],
    "Club":    [2.0, 2.0, 4.0,  4.0,  4.0,  2.0,  0.0,  0.0,  0.0,  0.0],
    "Dance":   [6.0, 4.0, 0.0, -2.0,  0.0,  2.0,  4.0,  4.0,  4.0,  4.0],
    "Bajo":    [6.0, 4.0,-2.0, -4.0, -2.0,  0.0,  2.0,  4.0,  4.0,  4.0],
    "Jazz":    [3.0, 2.0, 0.0,  2.0,  3.0,  3.0,  2.0,  1.0,  2.0,  3.0],
    "Metal":   [4.0, 2.0,-2.0, -4.0, -2.0,  0.0,  2.0,  4.0,  4.0,  4.0],
    "Pop":     [-2.0, 0.0, 2.0, 4.0,  4.0,  2.0,  0.0, -1.0, -1.0, -1.0],
    "Rock":    [4.0, 2.0,-4.0, -4.0, -2.0,  2.0,  4.0,  4.0,  4.0,  4.0],
    "Voz":     [-2.0,-2.0,-2.0,-1.0,  2.0,  4.0,  4.0,  2.0,  0.0, -2.0],
}


def _interpolate_gains(src_freqs: list[float], src_gains: list[float],
                       dst_freqs: list[float]) -> list[float]:
    """Log-linear interpolation of gains from one frequency grid to another."""
    if is_rust_enabled():
        res = rust_interpolate_gains(src_freqs, src_gains, dst_freqs)
        if res is not None:
            return res
    import math
    result = []
    for f in dst_freqs:
        if f <= src_freqs[0]:
            result.append(src_gains[0])
        elif f >= src_freqs[-1]:
            result.append(src_gains[-1])
        else:
            # Find surrounding points
            for i in range(len(src_freqs) - 1):
                if src_freqs[i] <= f <= src_freqs[i + 1]:
                    # Log interpolation
                    t = (math.log(f) - math.log(src_freqs[i])) / (
                        math.log(src_freqs[i + 1]) - math.log(src_freqs[i]))
                    result.append(src_gains[i] * (1 - t) + src_gains[i + 1] * t)
                    break
    return result


def get_preset_names() -> list[str]:
    return list(_PRESETS_10.keys())


def get_preset(name: str, n_bands: int = 10) -> list[float]:
    """Return preset gains re-sampled to the requested number of bands."""
    user_presets = get_user_presets()
    if is_rust_enabled():
        res = rust_get_eq_preset(name, n_bands, user_presets)
        if res is not None:
            return res
    if name in user_presets:
        stored_gains = user_presets[name]
        if len(stored_gains) == n_bands:
            return list(stored_gains)
        # Interpolate from stored gains (assuming 10-band or stored length)
        stored_n = len(stored_gains)
        if stored_n in BANDS_BY_MODE:
            src_freqs = [f for _, f in BANDS_BY_MODE[stored_n]]
        else:
            src_freqs = [f for _, f in BANDS_10]
        dst_freqs = [f for _, f in BANDS_BY_MODE[n_bands]]
        return [round(clamp_gain(g), 2) for g in _interpolate_gains(src_freqs, stored_gains, dst_freqs)]

    gains_10 = list(_PRESETS_10.get(name, [0.0] * 10))
    if n_bands == 10:
        return gains_10

    src_freqs = [f for _, f in BANDS_10]
    dst_freqs = [f for _, f in BANDS_BY_MODE[n_bands]]
    return [round(g, 2) for g in _interpolate_gains(src_freqs, gains_10, dst_freqs)]


def get_user_presets() -> dict[str, list[float]]:
    from soundwave.library.config.config import load_settings
    settings = load_settings()
    return settings.get("custom_equalizer_presets", {})


def save_user_preset(name: str, gains: list[float]) -> None:
    from soundwave.library.config.config import save_setting
    presets = get_user_presets()
    presets[name] = [round(clamp_gain(g), 2) for g in gains]
    save_setting("custom_equalizer_presets", presets)


def get_full_user_presets() -> dict[str, dict]:
    from soundwave.library.config.config import load_settings
    settings = load_settings()
    return dict(settings.get("custom_equalizer_profiles", {}))


def save_full_eq_preset(name: str, profile: dict) -> None:
    """Guarda un perfil completo de ecualización (Gráfico o Paramétrico + Preamp + Tono)."""
    from soundwave.library.config.config import save_setting
    profiles = get_full_user_presets()
    profiles[name] = dict(profile)
    save_setting("custom_equalizer_profiles", profiles)
    # Mantener sincronizado custom_equalizer_presets para compatibilidad
    bands = profile.get("bands")
    if isinstance(bands, list) and bands:
        save_user_preset(name, bands)


def delete_user_preset(name: str) -> None:
    from soundwave.library.config.config import save_setting
    presets = get_user_presets()
    if name in presets:
        del presets[name]
        save_setting("custom_equalizer_presets", presets)
    profiles = get_full_user_presets()
    if name in profiles:
        del profiles[name]
        save_setting("custom_equalizer_profiles", profiles)


def gains_for_engine(ui_bands: list[float], n_bands: int) -> list[float]:
    """
    Convert UI gains (n_bands long) to a 10-element list suitable for
    the engine's equalizer-10bands element.
    """
    if is_rust_enabled():
        res = rust_gains_for_engine(ui_bands, n_bands)
        if res is not None:
            return res
    if n_bands == 10:
        return list(ui_bands)

    src_freqs = [f for _, f in BANDS_BY_MODE[n_bands]]
    dst_freqs = [f for _, f in BANDS_10]
    return [round(g, 2) for g in _interpolate_gains(src_freqs, ui_bands, dst_freqs)]


# ──────────────────────────────────────────────────────────────────
# Gain clamping
# ──────────────────────────────────────────────────────────────────

GAIN_MIN = -24.0
GAIN_MAX = 12.0
GAIN_STEP = 0.5


def clamp_gain(value: float) -> float:
    if is_rust_enabled():
        res = rust_clamp_gain(value)
        if res is not None:
            return res
    return max(GAIN_MIN, min(GAIN_MAX, value))

