---
name: modular-refactoring
description: >-
  Guides modular refactoring, file decomposition, and ongoing codebase maintenance
  using Single Responsibility, clean public facades, and strict module size budgets.
  Use this skill whenever the user asks to refactor oversized files, split large
  GTK4/Python dialogs or Rust modules, clean up technical debt, audit code health,
  or enforce modular architecture best practices.
---

# Modular Refactoring & Codebase Maintenance

Follow this workflow to audit, decompose, and maintain cohesive modules across the Python (`src/soundwave/`) and Rust (`rust/soundwave_core/`) codebase without breaking public imports or runtime behavior.

## Size & Cohesion Budgets

- **Python UI / Services (`src/soundwave/**/*.py`)**: Target **120–280 lines** per file. Flag files over **350 lines** for decomposition; treat **>500 lines** as mandatory refactoring targets.
- **Rust Native Core (`rust/soundwave_core/src/**/*.rs`)**: Target **150–350 lines** per file. Split modules exceeding **450 lines** into domain submodules (`dsp/`, `database/`, etc.).
- **Methods & Functions**: Keep UI builders and event handlers focused on one section or interaction (<60 lines where practical).

## Step-by-Step Workflow

### 1. Audit Hotspots & Coupling

Run the hotspot scanner script on the target path (or the entire repo):

- [find_hotspots.py](./scripts/find_hotspots.py)

```bash
python3 .agents/skills/modular-refactoring/scripts/find_hotspots.py
# Or audit a specific package with a strict max-lines assertion:
python3 .agents/skills/modular-refactoring/scripts/find_hotspots.py src/soundwave/ui/player/equalizer --max-lines 320 --check
```

### 2. Map Responsibilities Before Splitting

Read the target module completely and group every constant, helper, widget, and method into cohesive vertical slices. Consult [architecture-patterns.md](./references/architecture-patterns.md) for the project's canonical decomposition patterns:

1. **Pure Helpers & Custom Atomic Widgets** (`widgets.py` or `controls.py`): Reusable `Gtk.Widget` subclasses, value parsers/formatters, and constants with zero dependency on the parent window/dialog.
2. **UI Section Panels / Domain Mixins** (`*_panel.py`, `*_sidebar.py`, `*_controller.py`): Focused mixins or child composite widgets owning one visual section and its callbacks.
3. **Drawing & CSS Styling** (`canvas.py`, `*_styles/`): Cairo `DrawingArea` renderers and CSS class definitions isolated from state mutation.
4. **Slim Orchestrator & Public Facade** (`dialog.py` / `window.py` + `__init__.py`): Top-level lifecycle, dependency injection, layout assembly, and backward-compatible `__all__` exports.

### 3. Execute Non-Breaking Extraction

1. **Preserve Public Imports**: Keep `__init__.py` (and the original entry module) exporting the exact public symbols (`__all__`) expected by callers and tests.
2. **Eliminate Circular Imports**: Ensure dependency direction flows strictly one way:
   `orchestrator (dialog.py) -> panels/controllers -> atomic widgets/canvas -> core models/engine`.
3. **Guard GTK4 Headless & Lifecycle Safety**:
   - Guard signal callbacks against teardown/initialization races (`if self._is_destroying or self._loading_initial_state: return`).
   - Do not instantiate `Adw.Dialog` or `Gtk.Window` at module import time so headless CLI unit tests can import every module safely.

### 4. Validate Compilation, Budgets, and Tests

Always run all four checks before completing a refactoring task:

1. **Module Size Check**:
   ```bash
   python3 .agents/skills/modular-refactoring/scripts/find_hotspots.py <target_dir> --max-lines 320 --check
   ```
2. **Syntax & Import Verification**:
   ```bash
   PYTHONPATH=src ./.venv/bin/python -m py_compile <refactored_files.py>
   ```
3. **Python Unit Test Suite** (use isolated XDG directories in sandboxed runs):
   ```bash
   XDG_DATA_HOME=/tmp/sw_test_data XDG_CONFIG_HOME=/tmp/sw_test_cfg PYTHONPATH=src ./.venv/bin/python -m unittest discover -s tests
   ```
4. **Rust Core Tests** (whenever `rust/` or `rust_bridge.py` is touched):
   ```bash
   cargo test --offline --manifest-path rust/soundwave_core/Cargo.toml
   ```
