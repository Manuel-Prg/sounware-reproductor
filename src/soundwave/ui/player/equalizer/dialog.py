import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw

from soundwave.player.engine import Player
from soundwave.player.equalizer import (
    BANDS_BY_MODE, BAND_MODES,
    get_preset_names, get_preset,
    get_user_presets, delete_user_preset,
    GAIN_MIN, GAIN_MAX, clamp_gain,
    _interpolate_gains,
)
from soundwave.player.headphone_presets import (
    get_headphone_preset_names, get_headphone_preset,
    delete_headphone_preset,
)
from soundwave.library.config.config import load_settings, save_setting
from .canvas import draw_response_curve
from .presets_modal import show_save_preset_dialog, show_import_autoeq_dialog


class EqualizerDialog(Adw.Window):
    def __init__(self, player: Player, parent):
        super().__init__()
        self._player = player
        self.set_transient_for(parent)
        self.set_modal(True)
        self.set_title("Ecualizador de Audio")
        self.set_default_size(760, 620)

        self._loading_initial_state = True
        self._is_destroying = False
        self._band_mode: int = player._equalizer_n_bands
        self._bands: list[float] = list(player.get_equalizer_bands())
        self._preamp: float = player.get_equalizer_preamp()
        self._sliders: list[Gtk.Scale] = []
        self._labels: list[Gtk.Label] = []
        self._chip_buttons: dict[str, Gtk.Button] = {}
        self._preset_items: list[str] = []

        self._build_ui()
        self._setup_initial_state()

        self.connect("destroy", self._on_destroy)

    def _build_ui(self):
        toolbar_view = Adw.ToolbarView()
        self.set_content(toolbar_view)

        header = Adw.HeaderBar()
        toolbar_view.add_top_bar(header)

        # Band-mode selector
        mode_labels = [f"{m} bandas" for m in BAND_MODES]
        mode_store = Gtk.StringList.new(mode_labels)
        self._mode_dropdown = Gtk.DropDown(model=mode_store)
        initial_mode_idx = BAND_MODES.index(self._band_mode) if self._band_mode in BAND_MODES else 2
        self._mode_dropdown.set_selected(initial_mode_idx)
        self._mode_dropdown.set_tooltip_text("Número de bandas del ecualizador")
        self._mode_dropdown.connect("notify::selected", self._on_mode_changed)
        header.pack_start(self._mode_dropdown)

        # Import AutoEQ button
        import_btn = Gtk.Button()
        import_btn.set_icon_name("document-open-symbolic")
        import_btn.set_tooltip_text("Importar perfil AutoEQ (.txt)")
        import_btn.connect("clicked", self._on_import_autoeq_clicked)
        header.pack_end(import_btn)

        # Save Custom Preset button
        save_preset_btn = Gtk.Button.new_from_icon_name("document-save-symbolic")
        save_preset_btn.set_tooltip_text("Guardar preset personalizado")
        save_preset_btn.connect("clicked", self._on_save_preset_clicked)
        header.pack_end(save_preset_btn)

        # Reset button
        reset_btn = Gtk.Button.new_from_icon_name("edit-undo-symbolic")
        reset_btn.set_tooltip_text("Resetear bandas y preamp a 0 dB")
        reset_btn.connect("clicked", self._on_reset)
        header.pack_end(reset_btn)

        # Main scroll container
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        outer.set_margin_top(16)
        outer.set_margin_bottom(16)
        outer.set_margin_start(16)
        outer.set_margin_end(16)

        # 1. Interactive Frequency Response Canvas
        self._curve_area = Gtk.DrawingArea()
        self._curve_area.set_content_height(140)
        self._curve_area.set_hexpand(True)
        self._curve_area.set_css_classes(["eq-curve-card"])
        self._curve_area.set_draw_func(self._on_draw_canvas)
        outer.append(self._curve_area)

        # 2. Quick Preset Chips Bar
        chips_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        chips_box.set_halign(Gtk.Align.CENTER)
        quick_presets = ["Plano", "Bajo", "Rock", "Pop", "Voz", "Clásica"]
        for qp in quick_presets:
            btn = Gtk.Button(label=qp)
            btn.set_css_classes(["eq-chip-btn"])
            btn.connect("clicked", lambda b, p=qp: self._select_preset_by_name(p))
            chips_box.append(btn)
            self._chip_buttons[qp] = btn
        outer.append(chips_box)

        # 3. Preset Selectors Section
        selectors_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        selectors_box.set_halign(Gtk.Align.CENTER)

        presets_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        presets_box.append(Gtk.Label(label="Preset:"))
        self._preset_dropdown = Gtk.DropDown()
        self._refresh_preset_dropdown()
        self._preset_dropdown.connect("notify::selected", self._on_preset_changed)
        presets_box.append(self._preset_dropdown)

        delete_user_preset_btn = Gtk.Button.new_from_icon_name("user-trash-symbolic")
        delete_user_preset_btn.set_tooltip_text("Eliminar preset personalizado seleccionado")
        delete_user_preset_btn.connect("clicked", self._on_delete_custom_preset)
        presets_box.append(delete_user_preset_btn)
        selectors_box.append(presets_box)

        hp_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        hp_box.append(Gtk.Label(label="Audífonos:"))
        self._hp_dropdown = Gtk.DropDown()
        self._hp_dropdown.connect("notify::selected", self._on_headphone_preset_changed)
        hp_box.append(self._hp_dropdown)
        delete_hp_btn = Gtk.Button.new_from_icon_name("user-trash-symbolic")
        delete_hp_btn.set_tooltip_text("Eliminar preset de audífonos seleccionado")
        delete_hp_btn.connect("clicked", self._on_delete_headphone_preset)
        hp_box.append(delete_hp_btn)
        selectors_box.append(hp_box)
        self._refresh_hp_dropdown()

        outer.append(selectors_box)

        # 4. Controls Area (Preamp + Band Sliders)
        controls_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        controls_box.set_halign(Gtk.Align.CENTER)
        controls_box.set_hexpand(True)

        preamp_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        preamp_box.set_size_request(54, -1)
        
        self._preamp_label = Gtk.Label(label=f"{self._preamp:+.1f}")
        self._preamp_label.set_css_classes(["caption"])
        preamp_box.append(self._preamp_label)

        self._preamp_slider = Gtk.Scale.new_with_range(
            Gtk.Orientation.VERTICAL, GAIN_MIN, GAIN_MAX, 0.5
        )
        self._preamp_slider.set_size_request(-1, 200)
        self._preamp_slider.set_inverted(True)
        self._preamp_slider.set_draw_value(False)
        self._preamp_slider.set_value(self._preamp)
        self._preamp_slider.set_css_classes(["equalizer-slider"])
        self._preamp_slider.set_tooltip_text("Preamp (Pre-amplificación general)")
        self._preamp_slider.connect("change-value", self._on_preamp_changed)
        
        preamp_gesture = Gtk.GestureClick.new()
        preamp_gesture.set_button(0)
        preamp_gesture.connect("pressed", lambda g, n_press, x, y: self._on_preamp_double_clicked(n_press))
        self._preamp_slider.add_controller(preamp_gesture)
        
        preamp_box.append(self._preamp_slider)

        preamp_title = Gtk.Label(label="Preamp")
        preamp_title.set_css_classes(["caption", "accent"])
        preamp_box.append(preamp_title)

        controls_box.append(preamp_box)

        sep = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
        sep.set_margin_start(4)
        sep.set_margin_end(4)
        controls_box.append(sep)

        self._sliders_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self._sliders_box.set_hexpand(True)
        self._sliders_box.set_halign(Gtk.Align.CENTER)
        controls_box.append(self._sliders_box)

        outer.append(controls_box)

        self._rebuild_sliders()

        # 5. Enable Switch
        toggle_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        toggle_box.set_margin_top(8)
        toggle_box.set_halign(Gtk.Align.CENTER)
        self._enable_switch = Gtk.Switch()
        self._enable_switch.set_active(True)
        toggle_box.append(self._enable_switch)
        lbl = Gtk.Label(label="Activar ecualizador")
        lbl.set_css_classes(["title-4"])
        toggle_box.append(lbl)
        outer.append(toggle_box)

        scroll.set_child(outer)
        toolbar_view.set_content(scroll)

    def _on_draw_canvas(self, area, cr, width, height):
        draw_response_curve(
            area, cr, width, height,
            self._band_mode, self._bands, self._preamp,
            self._player.get_equalizer_enabled()
        )

    def _rebuild_sliders(self):
        child = self._sliders_box.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self._sliders_box.remove(child)
            child = nxt
        self._sliders.clear()
        self._labels.clear()

        freqs = BANDS_BY_MODE.get(self._band_mode, BANDS_BY_MODE[10])
        n = len(freqs)
        if len(self._bands) != n:
            self._bands = [0.0] * n

        slider_w = max(24, min(48, 620 // n))

        for i, (freq_name, _) in enumerate(freqs):
            band_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            band_box.set_size_request(slider_w, -1)

            value_label = Gtk.Label(label=f"{self._bands[i]:+.1f}")
            value_label.set_css_classes(["caption"])
            band_box.append(value_label)
            self._labels.append(value_label)

            slider = Gtk.Scale.new_with_range(
                Gtk.Orientation.VERTICAL, GAIN_MIN, GAIN_MAX, 0.5
            )
            slider.set_size_request(-1, 200)
            slider.set_inverted(True)
            slider.set_draw_value(False)
            slider.set_value(self._bands[i])
            slider.set_css_classes(["equalizer-slider"])
            slider._band_index = i
            slider.connect("change-value", self._on_slider_changed)

            gesture = Gtk.GestureClick.new()
            gesture.set_button(0)
            gesture.connect("pressed", lambda g, n_press, x, y, idx=i: self._on_slider_double_clicked(n_press, idx))
            slider.add_controller(gesture)

            band_box.append(slider)
            self._sliders.append(slider)

            freq_label = Gtk.Label(label=freq_name)
            freq_label.set_css_classes(["caption"])
            freq_label.set_ellipsize(3)
            band_box.append(freq_label)

            self._sliders_box.append(band_box)

        self._curve_area.queue_draw()

    def _refresh_preset_dropdown(self):
        genre_presets = get_preset_names()
        user_presets = list(get_user_presets().keys())

        items = ["Personalizado"]
        for p in genre_presets:
            items.append(p)
        if user_presets:
            items.append("─── Presets Usuario ───")
            for up in user_presets:
                items.append(up)

        self._preset_items = items
        preset_store = Gtk.StringList.new(items)
        self._preset_dropdown.set_model(preset_store)

    def _refresh_hp_dropdown(self):
        names = get_headphone_preset_names()
        hp_store = Gtk.StringList.new(["Ninguno"] + names)
        self._hp_dropdown.set_model(hp_store)
        self._hp_dropdown.set_selected(0)

    def _select_preset_by_name(self, name: str):
        if name in self._preset_items:
            idx = self._preset_items.index(name)
            self._preset_dropdown.set_selected(idx)

    def _update_quick_chip_active_state(self, current_name: str):
        for name, btn in self._chip_buttons.items():
            if name == current_name:
                btn.add_css_class("active")
            else:
                btn.remove_css_class("active")

    def _on_mode_changed(self, dropdown, pspec):
        if getattr(self, "_is_destroying", False) or getattr(self, "_loading_initial_state", False):
            return
        idx = dropdown.get_selected()
        new_mode = BAND_MODES[idx]
        if new_mode == self._band_mode:
            return
        
        src_freqs = [f for _, f in BANDS_BY_MODE[self._band_mode]]
        dst_freqs = [f for _, f in BANDS_BY_MODE[new_mode]]
        self._bands = _interpolate_gains(src_freqs, self._bands, dst_freqs)
        self._bands = [round(clamp_gain(g), 2) for g in self._bands]
        self._band_mode = new_mode
        self._rebuild_sliders()
        self._player.set_equalizer_bands(self._bands, self._band_mode)
        
        save_setting("equalizer_preset", "Personalizado")
        save_setting("equalizer_headphone_preset", "Ninguno")
        self._preset_dropdown.set_selected(0)
        self._hp_dropdown.set_selected(0)
        self._update_quick_chip_active_state("")

    def _on_slider_changed(self, slider, scroll, value):
        if getattr(self, "_is_destroying", False) or getattr(self, "_loading_initial_state", False):
            return
        i = slider._band_index
        self._bands[i] = clamp_gain(value)
        self._labels[i].set_label(f"{value:+.1f}")
        self._player.set_equalizer_bands(self._bands, self._band_mode)
        self._curve_area.queue_draw()
        
        save_setting("equalizer_preset", "Personalizado")
        save_setting("equalizer_headphone_preset", "Ninguno")
        self._preset_dropdown.set_selected(0)
        self._hp_dropdown.set_selected(0)
        self._update_quick_chip_active_state("")

    def _on_slider_double_clicked(self, n_press: int, band_idx: int):
        if n_press == 2 and 0 <= band_idx < len(self._bands):
            self._bands[band_idx] = 0.0
            self._sliders[band_idx].set_value(0.0)
            self._labels[band_idx].set_label("+0.0")
            self._player.set_equalizer_bands(self._bands, self._band_mode)
            self._curve_area.queue_draw()

    def _on_preamp_changed(self, slider, scroll, value):
        if getattr(self, "_is_destroying", False) or getattr(self, "_loading_initial_state", False):
            return
        self._preamp = clamp_gain(value)
        self._preamp_label.set_label(f"{self._preamp:+.1f}")
        self._player.set_equalizer_preamp(self._preamp)
        self._curve_area.queue_draw()

    def _on_preamp_double_clicked(self, n_press: int):
        if n_press == 2:
            self._preamp = 0.0
            self._preamp_slider.set_value(0.0)
            self._preamp_label.set_label("+0.0")
            self._player.set_equalizer_preamp(0.0)
            self._curve_area.queue_draw()

    def _on_preset_changed(self, dropdown, pspec):
        if getattr(self, "_is_destroying", False) or getattr(self, "_loading_initial_state", False):
            return
        selected = dropdown.get_selected()
        if selected == 0 or selected >= len(self._preset_items):
            self._update_quick_chip_active_state("")
            save_setting("equalizer_preset", "Personalizado")
            return

        name = self._preset_items[selected]
        if name.startswith("───"):
            return

        self._bands = get_preset(name, self._band_mode)
        self._apply_bands_to_sliders()
        self._player.set_equalizer_bands(self._bands, self._band_mode)
        self._curve_area.queue_draw()
        self._update_quick_chip_active_state(name)
        
        save_setting("equalizer_preset", name)
        save_setting("equalizer_headphone_preset", "Ninguno")
        self._hp_dropdown.set_selected(0)

    def _on_save_preset_clicked(self, btn):
        def on_saved(preset_name):
            self._refresh_preset_dropdown()
            self._select_preset_by_name(preset_name)

        show_save_preset_dialog(self, self._bands, on_saved)

    def _on_delete_custom_preset(self, btn):
        selected = self._preset_dropdown.get_selected()
        if selected == 0 or selected >= len(self._preset_items):
            return
        name = self._preset_items[selected]
        user_presets = get_user_presets()
        if name in user_presets:
            delete_user_preset(name)
            save_setting("equalizer_preset", "Personalizado")
            self._refresh_preset_dropdown()
            self._preset_dropdown.set_selected(0)

    def _on_headphone_preset_changed(self, dropdown, pspec):
        if getattr(self, "_is_destroying", False) or getattr(self, "_loading_initial_state", False):
            return
        selected = dropdown.get_selected()
        if selected == 0:
            save_setting("equalizer_headphone_preset", "Ninguno")
            return
        names = get_headphone_preset_names()
        if selected - 1 >= len(names):
            return
        name = names[selected - 1]
        gains_stored = get_headphone_preset(name)
        if gains_stored is None:
            return
        
        stored_n = len(gains_stored)
        if stored_n in BANDS_BY_MODE:
            src_freqs = [f for _, f in BANDS_BY_MODE[stored_n]]
        else:
            src_freqs = [f for _, f in BANDS_BY_MODE[10]]
        dst_freqs = [f for _, f in BANDS_BY_MODE[self._band_mode]]
        self._bands = [round(clamp_gain(g), 2) for g in _interpolate_gains(src_freqs, gains_stored, dst_freqs)]
        self._apply_bands_to_sliders()
        self._player.set_equalizer_bands(self._bands, self._band_mode)
        self._curve_area.queue_draw()
        
        save_setting("equalizer_preset", "Personalizado")
        save_setting("equalizer_headphone_preset", name)
        self._preset_dropdown.set_selected(0)
        self._update_quick_chip_active_state("")

    def _on_delete_headphone_preset(self, btn):
        selected = self._hp_dropdown.get_selected()
        if selected == 0:
            return
        names = get_headphone_preset_names()
        if selected - 1 >= len(names):
            return
        name = names[selected - 1]
        delete_headphone_preset(name)
        save_setting("equalizer_headphone_preset", "Ninguno")
        self._refresh_hp_dropdown()

    def _on_reset(self, button):
        self._bands = [0.0] * len(BANDS_BY_MODE[self._band_mode])
        self._preamp = 0.0
        self._preamp_slider.set_value(0.0)
        self._preamp_label.set_label("+0.0")
        self._player.set_equalizer_preamp(0.0)

        self._apply_bands_to_sliders()
        self._player.set_equalizer_bands(self._bands, self._band_mode)
        self._curve_area.queue_draw()
        
        save_setting("equalizer_preset", "Personalizado")
        save_setting("equalizer_headphone_preset", "Ninguno")
        self._preset_dropdown.set_selected(0)
        self._hp_dropdown.set_selected(0)
        self._update_quick_chip_active_state("Plano")

    def _on_import_autoeq_clicked(self, btn):
        def on_imported(preset_name, clamped_gains):
            self._bands = clamped_gains
            self._apply_bands_to_sliders()
            self._player.set_equalizer_bands(self._bands, self._band_mode)
            self._curve_area.queue_draw()
            self._refresh_hp_dropdown()
            
            save_setting("equalizer_preset", "Personalizado")
            save_setting("equalizer_headphone_preset", preset_name)
            
            names = get_headphone_preset_names()
            if preset_name in names:
                self._hp_dropdown.set_selected(names.index(preset_name) + 1)
            self._preset_dropdown.set_selected(0)
            self._update_quick_chip_active_state("")

        show_import_autoeq_dialog(self, self._band_mode, on_imported)

    def _apply_bands_to_sliders(self):
        for i, slider in enumerate(self._sliders):
            if i < len(self._bands):
                slider.set_value(self._bands[i])
                self._labels[i].set_label(f"{self._bands[i]:+.1f}")

    def _setup_initial_state(self):
        self._loading_initial_state = True

        enabled = self._player.get_equalizer_enabled()
        self._enable_switch.set_active(enabled)
        self._enable_switch.connect("state-set", self._on_enable_toggled)
        self._set_controls_sensitive(enabled)

        settings = load_settings()
        saved_preset = settings.get("equalizer_preset", "Personalizado")
        saved_hp_preset = settings.get("equalizer_headphone_preset", "Ninguno")

        if saved_preset in self._preset_items:
            self._preset_dropdown.set_selected(self._preset_items.index(saved_preset))
            self._update_quick_chip_active_state(saved_preset)
        else:
            self._preset_dropdown.set_selected(0)
            self._update_quick_chip_active_state("")

        hp_names = get_headphone_preset_names()
        if saved_hp_preset in hp_names:
            self._hp_dropdown.set_selected(hp_names.index(saved_hp_preset) + 1)
        else:
            self._hp_dropdown.set_selected(0)

        self._loading_initial_state = False

    def _set_controls_sensitive(self, sensitive: bool):
        for slider in self._sliders:
            slider.set_sensitive(sensitive)
        self._preamp_slider.set_sensitive(sensitive)
        self._preset_dropdown.set_sensitive(sensitive)
        self._hp_dropdown.set_sensitive(sensitive)
        self._mode_dropdown.set_sensitive(sensitive)
        for btn in self._chip_buttons.values():
            btn.set_sensitive(sensitive)

    def _on_enable_toggled(self, switch, state):
        if getattr(self, "_is_destroying", False) or getattr(self, "_loading_initial_state", False):
            return False
        self._player.set_equalizer_enabled(state)
        self._set_controls_sensitive(state)
        self._curve_area.queue_draw()
        return False

    def _on_destroy(self, widget):
        self._is_destroying = True
