from pathlib import Path
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, GLib, Gio

from soundwave.player.equalizer import (
    save_user_preset,
    save_full_eq_preset,
    BANDS_BY_MODE,
    clamp_gain,
)
from soundwave.player.headphone_presets import (
    extract_autoeq_parametric_filters,
    import_autoeq_file,
)


def show_save_preset_dialog(parent_window, current_bands: list[float], on_saved_cb, full_profile: dict | None = None):
    dialog = Adw.MessageDialog(transient_for=parent_window, modal=True)
    dialog.set_heading("Guardar preset de ecualización")
    dialog.set_body("Ingresa un nombre para guardar todos los parámetros actuales (filtros, preamp y tono):")

    entry = Gtk.Entry()
    entry.set_placeholder_text("Ej. Mis Audífonos AutoEQ")
    entry.set_activates_default(True)
    dialog.set_extra_child(entry)

    dialog.add_response("cancel", "Cancelar")
    dialog.add_response("save", "Guardar preset")
    dialog.set_default_response("save")
    dialog.set_response_appearance("save", Adw.ResponseAppearance.SUGGESTED)

    def on_response(dlg, resp):
        if resp == "save":
            name = entry.get_text().strip()
            if name:
                if full_profile is not None:
                    save_full_eq_preset(name, full_profile)
                else:
                    save_user_preset(name, current_bands)
                if on_saved_cb:
                    on_saved_cb(name)

    dialog.connect("response", on_response)
    dialog.present()


def show_import_autoeq_dialog(parent_window, band_mode: int, on_imported_cb):
    if hasattr(Gtk, "FileDialog"):
        dialog = Gtk.FileDialog.new()
        dialog.set_title("Importar perfil AutoEQ (ParametricEq.txt)")
        f = Gtk.FileFilter()
        f.set_name("Archivos de texto AutoEQ (*.txt)")
        f.add_pattern("*.txt")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(f)
        dialog.set_filters(filters)

        def on_file(dialog, result):
            try:
                file = dialog.open_finish(result)
                if file and file.get_path():
                    _do_import_autoeq(parent_window, Path(file.get_path()), band_mode, on_imported_cb)
            except GLib.Error:
                pass

        dialog.open(parent_window, None, on_file)
    else:
        chooser = Gtk.FileChooserNative.new(
            "Importar perfil AutoEQ",
            parent_window,
            Gtk.FileChooserAction.OPEN,
            "Importar",
            "Cancelar",
        )
        f = Gtk.FileFilter()
        f.set_name("Archivos de texto (*.txt)")
        f.add_pattern("*.txt")
        chooser.add_filter(f)

        def on_response(dlg, resp):
            if resp == Gtk.ResponseType.ACCEPT:
                file = dlg.get_file()
                if file and file.get_path():
                    _do_import_autoeq(parent_window, Path(file.get_path()), band_mode, on_imported_cb)

        chooser.connect("response", on_response)
        chooser.show()


def _do_import_autoeq(parent_window, filepath: Path, band_mode: int, on_imported_cb):
    preset_name = filepath.stem
    target_freqs = [f for _, f in BANDS_BY_MODE.get(band_mode, BANDS_BY_MODE[10])]
    try:
        raw_text = filepath.read_text(encoding="utf-8", errors="replace")
        param_filters, preamp_db = extract_autoeq_parametric_filters(raw_text)
        gains = import_autoeq_file(str(filepath), preset_name, target_freqs)
        clamped_gains = [round(clamp_gain(g), 2) for g in gains]
        if on_imported_cb:
            try:
                on_imported_cb(preset_name, clamped_gains, param_filters, preamp_db)
            except TypeError:
                on_imported_cb(preset_name, clamped_gains)
    except Exception as e:
        print(f"[EQ] Error importando AutoEQ: {e}")
        info = Adw.MessageDialog(transient_for=parent_window, modal=True)
        info.set_heading("Error al importar")
        info.set_body(str(e))
        info.add_response("ok", "OK")
        info.present()
