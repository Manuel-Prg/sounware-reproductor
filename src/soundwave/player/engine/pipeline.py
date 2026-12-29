from dataclasses import dataclass
from typing import Any, Optional
import math

import gi
gi.require_version("Gst", "1.0")
from gi.repository import Gst

from soundwave.core.rust_bridge import (
    is_rust_enabled,
    rust_compute_engine_band_gains,
    rust_synthesize_dsp_snapshot,
)
from soundwave.player.equalizer import BANDS_BY_MODE, clamp_gain, gains_for_engine


@dataclass
class DspChain:
    amp: Optional[Gst.Element] = None
    eq: Optional[Gst.Element] = None
    comp: Optional[Gst.Element] = None
    lim: Optional[Gst.Element] = None
    pan: Optional[Gst.Element] = None
    spec: Optional[Gst.Element] = None
    is_nbands: bool = False


def create_playbin_element(name: str, initial_volume: float, on_bus_msg_cb, on_about_finish_cb) -> Gst.Element:
    playbin = Gst.ElementFactory.make("playbin", name)
    if playbin is None:
        playbin = Gst.ElementFactory.make("playbin3", name)
    if playbin is None:
        raise RuntimeError(f"No se pudo crear {name}. Verifica gstreamer1.0-plugins-base.")

    playbin.set_property("volume", initial_volume)
    playbin.set_property("buffer-size", 2 * 1024 * 1024)

    try:
        playbin.set_property("flags", 2)
    except Exception:
        pass

    bus = playbin.get_bus()
    bus.add_signal_watch()
    bus.connect("message", on_bus_msg_cb)

    playbin.connect("about-to-finish", on_about_finish_cb)
    return playbin


def attach_dsp_chain_to_playbin(playbin: Gst.Element, eq_name: str, spec_name: str) -> DspChain:
    """
    Construye una cadena DSP nativa de alta precisión en GStreamer:
    audioamplify (Preamp + Auto-Headroom) -> equalizer-nbands (Biquads 64-bit IIR: 5/10/15/31 o Paramétrico + Tono)
    -> audiodynamic (Compresor soft-knee) -> rglimiter (Peak Limiter -0.5 dBFS)
    -> audiopanorama (Balance Estéreo) -> spectrum (FFT 64 bandas).
    """
    chain = DspChain()

    amp = Gst.ElementFactory.make("audioamplify", f"amp_{eq_name}")
    if amp is not None:
        try:
            amp.set_property("clipping-method", 3)  # none (float headroom limpio antes del limitador)
            amp.set_property("amplification", 1.0)
        except Exception:
            pass
        chain.amp = amp

    eq = Gst.ElementFactory.make("equalizer-nbands", eq_name)
    if eq is not None:
        chain.eq = eq
        chain.is_nbands = True
    else:
        eq = Gst.ElementFactory.make("equalizer-10bands", eq_name)
        chain.eq = eq
        chain.is_nbands = False

    comp = Gst.ElementFactory.make("audiodynamic", f"comp_{eq_name}")
    if comp is not None:
        try:
            comp.set_property("characteristics", 1)  # soft-knee
            comp.set_property("mode", 0)             # compressor
            comp.set_property("threshold", 1.0)
            comp.set_property("ratio", 1.0)
        except Exception:
            pass
        chain.comp = comp

    lim = Gst.ElementFactory.make("rglimiter", f"lim_{eq_name}")
    if lim is not None:
        try:
            lim.set_property("enabled", True)
        except Exception:
            pass
        chain.lim = lim

    pan = Gst.ElementFactory.make("audiopanorama", f"pan_{eq_name}")
    if pan is not None:
        try:
            pan.set_property("method", 1)  # simple true L/R stereo balance
            pan.set_property("panorama", 0.0)
        except Exception:
            pass
        chain.pan = pan

    spec = Gst.ElementFactory.make("spectrum", spec_name)
    if spec is not None:
        try:
            spec.set_property("bands", 64)
            spec.set_property("threshold", -75)
            # Desactivado por defecto para ahorrar CPU/bus; Player lo activa solo cuando el Visualizador está visible
            spec.set_property("post-messages", False)
            spec.set_property("message-magnitude", True)
            spec.set_property("interval", 33 * Gst.MSECOND)
        except Exception:
            pass
        chain.spec = spec

    ordered = [el for el in (chain.amp, chain.eq, chain.comp, chain.lim, chain.pan, chain.spec) if el is not None]
    if not ordered:
        return chain

    if len(ordered) == 1:
        playbin.set_property("audio-filter", ordered[0])
        return chain

    filt_bin = Gst.Bin.new(f"audio-dsp-bin-{eq_name}")
    for el in ordered:
        filt_bin.add(el)

    for prev_el, next_el in zip(ordered, ordered[1:]):
        prev_el.link(next_el)

    sink_pad = Gst.GhostPad.new("sink", ordered[0].get_static_pad("sink"))
    filt_bin.add_pad(sink_pad)

    src_pad = Gst.GhostPad.new("src", ordered[-1].get_static_pad("src"))
    filt_bin.add_pad(src_pad)

    playbin.set_property("audio-filter", filt_bin)
    return chain


def attach_equalizer_to_playbin(playbin: Gst.Element, eq_name: str, spec_name: str):
    """Wrapper de compatibilidad que devuelve (eq, spec)."""
    chain = attach_dsp_chain_to_playbin(playbin, eq_name, spec_name)
    return chain.eq, chain.spec


def build_fallback_dsp_snapshot(
    enabled: bool,
    eq_mode: str,
    graphic_n_bands: int,
    graphic_gains: list[float],
    parametric_bands: list[dict[str, Any]],
    preamp_db: float,
    bass_db: float,
    treble_db: float,
    balance: float,
    auto_headroom: bool,
    peak_limiter: bool,
    compressor: bool,
    curve_samples: int = 160,
) -> dict[str, Any]:
    """Fallback puro en Python si soundwave_core aún no está compilado."""
    stages = []
    nodes = []
    max_boost = 0.0

    if eq_mode == "parametric":
        for b in parametric_bands:
            if not b.get("enabled", True):
                continue
            fc = max(20.0, min(20000.0, float(b.get("freq", 1000.0))))
            g = clamp_gain(float(b.get("gain", 0.0)))
            q = max(0.1, min(18.0, float(b.get("q", 1.0))))
            kind = str(b.get("kind", "PK")).upper()
            btype = 1 if kind == "LSC" else (2 if kind == "HSC" else 0)
            stages.append((fc, max(5.0, fc / q), g, btype))
            nodes.append((fc, g))
            max_boost = max(max_boost, g)
    else:
        freqs = [f for _, f in BANDS_BY_MODE.get(graphic_n_bands, BANDS_BY_MODE[10])]
        q_default = {3: 0.75, 5: 1.0, 10: 1.41, 15: 2.14, 31: 4.31}.get(graphic_n_bands, 1.41)
        for i, fc in enumerate(freqs):
            g = clamp_gain(float(graphic_gains[i]) if i < len(graphic_gains) else 0.0)
            stages.append((fc, max(5.0, fc / q_default), g, 0))
            nodes.append((fc, g))
            max_boost = max(max_boost, g)

    if abs(bass_db) >= 0.05:
        stages.append((95.0, 95.0 / 0.707, clamp_gain(bass_db), 1))
        max_boost = max(max_boost, bass_db)
    if abs(treble_db) >= 0.05:
        stages.append((8500.0, 8500.0 / 0.707, clamp_gain(treble_db), 2))
        max_boost = max(max_boost, treble_db)

    headroom_red = (max_boost + max(0.0, preamp_db) + 0.5) if (enabled and auto_headroom and (max_boost + max(0.0, preamp_db)) > 0) else 0.0
    eff_preamp = (preamp_db - headroom_red) if enabled else 0.0
    lin_preamp = (10.0 ** (eff_preamp / 20.0)) if enabled else 1.0

    curve_pts = []
    for k in range(curve_samples + 1):
        f = 20.0 * (1000.0 ** (k / curve_samples))
        curve_pts.append((f, eff_preamp))

    if not enabled or not stages:
        stages = [(1000.0, 700.0, 0.0, 0)]

    return {
        "stages": stages,
        "effective_preamp_db": eff_preamp,
        "headroom_reduction_db": headroom_red,
        "linear_preamp": lin_preamp,
        "balance": max(-1.0, min(1.0, balance)) if enabled else 0.0,
        "peak_limiter_enabled": bool(enabled and peak_limiter),
        "compressor_threshold": 0.25 if (enabled and compressor) else 1.0,
        "compressor_ratio": 0.35 if (enabled and compressor) else 1.0,
        "curve_points": curve_pts,
        "node_points": [(f, (g + eff_preamp) if enabled else 0.0) for f, g in nodes],
    }


def compute_dsp_snapshot(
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
) -> dict[str, Any]:
    snap = rust_synthesize_dsp_snapshot(
        enabled=enabled,
        eq_mode=eq_mode,
        graphic_n_bands=graphic_n_bands,
        graphic_gains=graphic_gains,
        parametric_bands=parametric_bands,
        preamp_db=preamp_db,
        bass_db=bass_db,
        treble_db=treble_db,
        balance=balance,
        auto_headroom=auto_headroom,
        peak_limiter=peak_limiter,
        compressor=compressor,
        curve_samples=curve_samples,
    )
    if snap is not None:
        return snap
    return build_fallback_dsp_snapshot(
        enabled,
        eq_mode,
        graphic_n_bands,
        graphic_gains,
        parametric_bands,
        preamp_db,
        bass_db,
        treble_db,
        balance,
        auto_headroom,
        peak_limiter,
        compressor,
        curve_samples,
    )


def apply_dsp_snapshot_to_chains(chains: tuple[Optional[DspChain], ...], snapshot: dict[str, Any], eq_enabled: bool, graphic_gains: list[float], graphic_n_bands: int):
    stages = snapshot.get("stages", [])
    lin_preamp = float(snapshot.get("linear_preamp", 1.0))
    balance = float(snapshot.get("balance", 0.0))
    limiter_on = bool(snapshot.get("peak_limiter_enabled", False))
    comp_thresh = float(snapshot.get("compressor_threshold", 1.0))
    comp_ratio = float(snapshot.get("compressor_ratio", 1.0))

    for chain in chains:
        if chain is None:
            continue

        if chain.amp is not None:
            try:
                chain.amp.set_property("amplification", lin_preamp)
            except Exception:
                pass

        if chain.eq is not None:
            if chain.is_nbands:
                try:
                    n_stages = max(1, len(stages))
                    if chain.eq.get_property("num-bands") != n_stages:
                        chain.eq.set_property("num-bands", n_stages)
                    for idx, (freq_hz, bw_hz, gain_db, band_type) in enumerate(stages):
                        band_obj = chain.eq.get_child_by_index(idx)
                        if band_obj is not None:
                            band_obj.set_property("type", int(band_type))
                            band_obj.set_property("freq", float(freq_hz))
                            band_obj.set_property("bandwidth", float(bw_hz))
                            band_obj.set_property("gain", clamp_gain(float(gain_db)))
                except Exception as e:
                    print(f"[DSP] Error configurando equalizer-nbands: {e}")
            else:
                # Fallback para equalizer-10bands clásico
                fallback_bands = gains_for_engine(graphic_gains, graphic_n_bands) if eq_enabled else [0.0] * 10
                for i, val in enumerate(fallback_bands[:10]):
                    try:
                        chain.eq.set_property(f"band{i}", clamp_gain(val))
                    except Exception:
                        pass

        if chain.comp is not None:
            try:
                chain.comp.set_property("threshold", comp_thresh)
                chain.comp.set_property("ratio", comp_ratio)
            except Exception:
                pass

        if chain.lim is not None:
            try:
                chain.lim.set_property("enabled", limiter_on)
            except Exception:
                pass

        if chain.pan is not None:
            try:
                chain.pan.set_property("panorama", balance)
            except Exception:
                pass


def apply_equalizer_gains_to_elements(eq_list: tuple, eq_bands: list[float], n_bands: int, enabled: bool, preamp: float):
    """Compatibilidad con llamadas directas legadas."""
    bands_to_apply = None
    if is_rust_enabled():
        bands_to_apply = rust_compute_engine_band_gains(eq_bands, n_bands, enabled, preamp)
    if bands_to_apply is None:
        if len(eq_bands) != n_bands:
            eq_bands = list(eq_bands) + [0.0] * (n_bands - len(eq_bands))
            eq_bands = eq_bands[:n_bands]
        engine_bands = gains_for_engine(eq_bands, n_bands)
        preamp_offset = preamp if enabled else 0.0
        bands_to_apply = [clamp_gain(val + preamp_offset) for val in engine_bands] if enabled else [0.0] * 10

    for eq in eq_list:
        if eq:
            for i, val in enumerate(bands_to_apply):
                try:
                    eq.set_property(f"band{i}", val)
                except Exception:
                    pass
