from gi.repository import Gtk


class WindowShortcutsMixin:
    """Mixin para la configuración de atajos de teclado de SoundwaveWindow."""

    def _setup_shortcuts(self):
        ctrl = Gtk.ShortcutController()
        ctrl.set_scope(Gtk.ShortcutScope.MANAGED)
        self.add_controller(ctrl)

        def run_shortcut(callback):
            def wrapper(*args):
                callback()
                return True
            return wrapper

        shortcuts = [
            ("space", run_shortcut(self._player_bar._on_play_pause)),
            ("<Control>Right", run_shortcut(self.player.next)),
            ("<Control>Left", run_shortcut(self.player.previous)),
            ("<Control>f", run_shortcut(self._library_view.search_entry.grab_focus)),
            ("Escape", run_shortcut(self._on_escape_pressed)),
            ("<Control>m", run_shortcut(self._on_toggle_mini)),
            ("<Control>e", run_shortcut(self._on_show_equalizer)),
            ("<Control>comma", run_shortcut(self._on_show_settings)),
            ("F11", run_shortcut(self._toggle_fullscreen)),
            ("<Control>b", run_shortcut(self._toggle_sidebar)),
        ]
        for trigger_str, callback in shortcuts:
            trigger = Gtk.ShortcutTrigger.parse_string(trigger_str)
            action = Gtk.CallbackAction.new(callback)
            shortcut = Gtk.Shortcut()
            shortcut.set_trigger(trigger)
            shortcut.set_action(action)
            ctrl.add_shortcut(shortcut)
