"""Pruebas de arquitectura modular y helpers puros del paquete equalizer."""

from __future__ import annotations

from pathlib import Path
import unittest

from soundwave.ui.player.equalizer import EqualizerDialog, ParamNumberControl
from soundwave.ui.player.equalizer.dialog import (
    FILTER_KINDS,
    _ParamNumberControl,
    _clamp_param_gain,
)
from soundwave.ui.player.equalizer.widgets import (
    clamp_param_gain,
    format_balance,
    format_db,
    format_param_number,
    parse_numeric_input,
)


class TestEqualizerModularArchitecture(unittest.TestCase):
    def test_public_facade_and_mixin_composition(self):
        self.assertIs(ParamNumberControl, _ParamNumberControl)
        self.assertEqual([code for code, _ in FILTER_KINDS], ["LSC", "PK", "HSC"])

        required_methods = (
            "_build_ui",
            "_build_header_bar",
            "_build_top_enable_row",
            "_build_curve_section",
            "_build_bands_section",
            "_build_parametric_page",
            "_build_tone_section",
            "_build_dynamics_section",
            "_build_bottom_action_bar",
            "_rebuild_sliders",
            "_rebuild_parametric_rows",
            "_on_paste_autoeq_clicked",
            "_on_save_configuration_clicked",
            "_on_save_preset_clicked",
            "_on_import_autoeq_clicked",
            "_on_reset",
        )
        for method_name in required_methods:
            self.assertTrue(
                hasattr(EqualizerDialog, method_name),
                f"Falta el método esperado {method_name} en EqualizerDialog",
            )

    def test_pure_numeric_parsers_and_formatters(self):
        self.assertAlmostEqual(parse_numeric_input("-5.2"), -5.2)
        self.assertAlmostEqual(parse_numeric_input("-0,42"), -0.42)
        self.assertAlmostEqual(parse_numeric_input("105 Hz"), 105.0)
        self.assertAlmostEqual(parse_numeric_input("+4,9 dB"), 4.9)
        for partial in ("", "-", "+", ".", "-.", "+."):
            self.assertIsNone(parse_numeric_input(partial))

        self.assertEqual(format_param_number(105.0, 0), "105")
        self.assertEqual(format_param_number(105.5, 0), "105.5")
        self.assertEqual(format_param_number(0.42, 2), "0.42")
        self.assertEqual(format_param_number(-5.2, 1), "-5.2")

        self.assertEqual(clamp_param_gain(-40.0), -24.0)
        self.assertEqual(_clamp_param_gain(35.0), 24.0)
        self.assertEqual(format_db(0.01), "0.0 dB")
        self.assertEqual(format_db(-2.8), "-2.8 dB")
        self.assertEqual(format_db(4.5), "+4.5 dB")
        self.assertEqual(format_balance(0.0), "Center")
        self.assertEqual(format_balance(-0.35), "L 35%")
        self.assertEqual(format_balance(0.5), "R 50%")

    def test_equalizer_modules_stay_within_line_budget(self):
        eq_dir = (
            Path(__file__).resolve().parents[1]
            / "src"
            / "soundwave"
            / "ui"
            / "player"
            / "equalizer"
        )
        py_files = list(eq_dir.glob("*.py"))
        self.assertGreaterEqual(len(py_files), 8)
        for py_file in py_files:
            line_count = len(py_file.read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(
                line_count,
                320,
                f"{py_file.name} supera el presupuesto modular ({line_count} > 320 líneas)",
            )


if __name__ == "__main__":
    unittest.main()
