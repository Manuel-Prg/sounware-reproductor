# Modular Architecture Patterns (Soundwave)

This reference defines the decomposition conventions used across Soundwave's GTK4/Libadwaita UI, Python adapters, and Rust PyO3 backend.

---

## 1. GTK4 / Libadwaita Complex Views & Dialogs

When a window, view, or dialog grows past ~320 lines, organize it as a **package directory** (`<feature>/`) rather than a monolithic `<feature>.py`:

```text
<feature>/
├── __init__.py              # Public facade (__all__ = ["FeatureDialog"])
├── dialog.py (or view.py)   # Slim orchestrator: lifecycle, top/bottom bars, state init
├── widgets.py               # Self-contained Gtk.Widget controls, constants, pure formatters
├── <section_a>_panel.py     # Focused mixin or composite widget for Section A + handlers
├── <section_b>_panel.py     # Focused mixin or composite widget for Section B + handlers
├── <domain>_controller.py   # Persistence, presets, import/export, reset workflows
└── canvas.py                # Custom Cairo DrawingArea render functions (stateless)
```

### Key Rules for UI Mixins & Widgets
- **Pure Formatting & Parsing First**: Keep helpers like `format_db()`, `format_balance()`, and range clamping as standalone module functions in `widgets.py` so unit tests can exercise them without an active Wayland display.
- **State Guarding**: Every GTK signal callback that mutates engine or config state must respect `if self._is_destroying or self._loading_initial_state: return` to prevent feedback loops while loading presets or destroying widgets.
- **Single Source of Truth for Facades**: External modules import from the package root (`from soundwave.ui.player.equalizer import EqualizerDialog`). Never force callers to change their imports during an internal refactor.

---

## 2. Python Adapter <-> Rust PyO3 Boundary (`soundwave_core`)

- **Centralized Bridge**: All native Rust imports go through `src/soundwave/core/rust_bridge.py` (`RUST_AVAILABLE`, `rust_core`), preserving `SOUNDWAVE_DISABLE_RUST=1` fallback compatibility.
- **No GTK Inside Core/DSP**: `src/soundwave/player/` and `src/soundwave/library/` must remain free of `Gtk` / `Adw` widget dependencies (using only `GLib.idle_add` or `Gst` where required by the audio pipeline).
- **Rust Module Splits**: When a file in `rust/soundwave_core/src/` exceeds ~450 lines, split pure math/data structures (e.g., biquad coefficients, LRC parsers, SQL queries) from `#[pyclass]` / `#[pyfunction]` wrappers.

---

## 3. Maintenance Checklist

1. **Zero Dead Code**: Remove unused imports, orphaned callbacks, and duplicated helper functions during extraction.
2. **Explicit `__all__`**: Declare `__all__` in every package `__init__.py`.
3. **Regression Tests**: Add or update a focused `unittest` case in `tests/` covering extracted pure helpers, widget parsing logic, and facade imports.
