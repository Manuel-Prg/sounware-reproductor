import gi
gi.require_version("Gst", "1.0")
from gi.repository import Gst
from typing import Optional
from soundwave.core.rust_bridge import is_rust_enabled, rust_compute_engine_band_gains
from soundwave.player.equalizer import gains_for_engine, clamp_gain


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


def attach_equalizer_to_playbin(playbin: Gst.Element, eq_name: str, spec_name: str):
    eq = Gst.ElementFactory.make("equalizer-10bands", eq_name)
    spec = Gst.ElementFactory.make("spectrum", spec_name)
    if eq and spec:
        spec.set_property("bands", 64)
        spec.set_property("threshold", -75)
        spec.set_property("post-messages", True)
        spec.set_property("message-magnitude", True)
        spec.set_property("interval", 33 * Gst.MSECOND)

        filt_bin = Gst.Bin.new(f"audio-filter-bin-{eq_name}")
        filt_bin.add(eq)
        filt_bin.add(spec)
        eq.link(spec)

        sink_pad = Gst.GhostPad.new("sink", eq.get_static_pad("sink"))
        filt_bin.add_pad(sink_pad)

        src_pad = Gst.GhostPad.new("src", spec.get_static_pad("src"))
        filt_bin.add_pad(src_pad)

        playbin.set_property("audio-filter", filt_bin)
        return eq, spec
    elif eq:
        playbin.set_property("audio-filter", eq)
        return eq, None
    return None, None


def apply_equalizer_gains_to_elements(eq_list: tuple, eq_bands: list[float], n_bands: int, enabled: bool, preamp: float):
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
                except Exception as e:
                    print(f"Error al aplicar banda {i}: {e}")
