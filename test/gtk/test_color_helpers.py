import unittest
from types import SimpleNamespace
from unittest.mock import patch

from gtk.gui import WaveformWindow, color_to_hex, is_video_output, parse_color

from widget_helpers import show_conditional_widget


class ColorHelperTests(unittest.TestCase):
    def test_parse_hex_color_with_alpha(self):
        color = parse_color("#11223380")

        self.assertIsNotNone(color)
        self.assertAlmostEqual(color.red, 17 / 255)
        self.assertAlmostEqual(color.green, 34 / 255)
        self.assertAlmostEqual(color.blue, 51 / 255)
        self.assertAlmostEqual(color.alpha, 128 / 255)

    def test_parse_rgba_color(self):
        color = parse_color("rgba(17, 34, 51, 0.5)")

        self.assertIsNotNone(color)
        self.assertAlmostEqual(color.red, 17 / 255)
        self.assertAlmostEqual(color.green, 34 / 255)
        self.assertAlmostEqual(color.blue, 51 / 255)
        self.assertAlmostEqual(color.alpha, 0.5)

    def test_parse_rejects_invalid_and_out_of_range_colors(self):
        self.assertIsNone(parse_color("not-a-color"))
        self.assertIsNone(parse_color("rgb(256, 0, 0)"))

    def test_color_to_hex_preserves_alpha(self):
        color = parse_color("#11223380")

        self.assertEqual(color_to_hex(color), "#11223380")

    @patch("output_actions.subprocess.run")
    def test_is_video_output_checks_mime_type(self, run):
        run.return_value = SimpleNamespace(returncode=0, stdout="video/mp4\n")

        self.assertTrue(is_video_output("output.mp4"))
        run.assert_called_once_with(
            ["mimetype", "--brief", "--", "output.mp4"],
            capture_output=True,
            check=False,
            text=True,
        )

    @patch("output_actions.subprocess.run")
    def test_is_video_output_rejects_non_video_and_command_errors(self, run):
        run.return_value = SimpleNamespace(returncode=0, stdout="image/png\n")
        self.assertFalse(is_video_output("output.png"))

        run.side_effect = OSError("mimetype command unavailable")
        self.assertFalse(is_video_output("output.mp4"))

    @patch("output_actions.subprocess.run")
    def test_is_video_output_skips_empty_path(self, run):
        self.assertFalse(is_video_output(""))
        run.assert_not_called()


class VisibilityWidgetStub:
    def __init__(self):
        self.visible = False
        self.no_show_all = True
        self.calls = []

    def set_no_show_all(self, value):
        self.calls.append(("no-show-all", value))
        self.no_show_all = value

    def show_all(self):
        self.calls.append(("show-all",))
        self.visible = True

    def hide(self):
        self.visible = False


class ColorVisibilityHarness:
    update_conditional_color_rows = WaveformWindow.update_conditional_color_rows

    def __init__(self, output, show_time_axis):
        self.controls = {
            "output": SimpleNamespace(get_text=lambda: output),
            "show_time_axis": SimpleNamespace(get_active=lambda: show_time_axis),
        }
        self.marker_box = VisibilityWidgetStub()
        self.axis_box = VisibilityWidgetStub()
        self.color_rows = {
            "marker_color": SimpleNamespace(box=self.marker_box),
            "axis_color": SimpleNamespace(box=self.axis_box),
        }


class ColorVisibilityTests(unittest.TestCase):
    def test_show_conditional_widget_restores_no_show_all(self):
        widget = VisibilityWidgetStub()

        show_conditional_widget(widget)

        self.assertEqual(
            widget.calls,
            [("no-show-all", False), ("show-all",), ("no-show-all", True)],
        )

    @patch("color_controls.is_video_output", return_value=True)
    def test_video_and_axis_option_show_conditional_color_rows(self, _is_video):
        window = ColorVisibilityHarness("render.mp4", True)

        window.update_conditional_color_rows()

        self.assertTrue(window.marker_box.visible)
        self.assertTrue(window.axis_box.visible)
        self.assertTrue(window.marker_box.no_show_all)
        self.assertTrue(window.axis_box.no_show_all)

    @patch("color_controls.is_video_output", return_value=False)
    def test_audio_and_disabled_axis_hide_conditional_color_rows(self, _is_video):
        window = ColorVisibilityHarness("render.wav", False)

        window.update_conditional_color_rows()

        self.assertFalse(window.marker_box.visible)
        self.assertFalse(window.axis_box.visible)


if __name__ == "__main__":
    unittest.main()
