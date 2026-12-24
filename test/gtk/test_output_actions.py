import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from gtk.gui import PROJECT_DIR, WaveformWindow


class SensitivityStub:
    def __init__(self):
        self.sensitive = None

    def set_sensitive(self, sensitive):
        self.sensitive = sensitive


class OutputActionTests(unittest.TestCase):
    def test_output_change_refreshes_colors_and_view_action(self):
        calls = []
        window = SimpleNamespace(
            update_conditional_color_rows=lambda: calls.append("colors"),
            update_view_output_button=lambda: calls.append("output"),
        )

        WaveformWindow.on_output_changed(window, None)

        self.assertEqual(calls, ["colors", "output"])

    def test_output_file_path_resolves_relative_to_project(self):
        output = "renders/waveform.png"
        entry = SimpleNamespace(get_text=lambda: output)
        window = SimpleNamespace(controls={"output": entry})

        path = WaveformWindow.output_file_path(window)

        self.assertEqual(path, (PROJECT_DIR / output).resolve())

    def test_output_file_path_returns_none_when_empty(self):
        entry = SimpleNamespace(get_text=lambda: "")
        window = SimpleNamespace(controls={"output": entry})

        self.assertIsNone(WaveformWindow.output_file_path(window))

    def test_view_output_controls_follow_file_and_process_state(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "waveform.png"
            path.touch()
            button = SensitivityStub()
            menu_item = SensitivityStub()
            window = SimpleNamespace(
                process=None,
                output_file_path=lambda: path,
                view_output_button=button,
                menu_items={"view_output": menu_item},
            )

            WaveformWindow.update_view_output_button(window)
            self.assertTrue(button.sensitive)
            self.assertTrue(menu_item.sensitive)

            window.process = object()
            WaveformWindow.update_view_output_button(window)
            self.assertFalse(button.sensitive)
            self.assertFalse(menu_item.sensitive)

    def test_on_view_output_with_no_path_only_refreshes_controls(self):
        updates = []
        window = SimpleNamespace(
            output_file_path=lambda: None,
            update_view_output_button=lambda: updates.append(True),
        )

        WaveformWindow.on_view_output(window, None)

        self.assertEqual(updates, [True])

    def test_on_view_output_launches_existing_file_uri(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "waveform.png"
            path.touch()
            output_file = SimpleNamespace(get_uri=Mock(return_value="file:///output"))
            gio_stub = SimpleNamespace(
                File=SimpleNamespace(new_for_path=Mock(return_value=output_file)),
                AppInfo=SimpleNamespace(launch_default_for_uri=Mock(return_value=True)),
            )
            window = SimpleNamespace(
                output_file_path=lambda: path,
                show_error=Mock(),
                update_view_output_button=Mock(),
            )

            with patch("output_actions.Gio", gio_stub):
                WaveformWindow.on_view_output(window, None)

        gio_stub.File.new_for_path.assert_called_once_with(str(path))
        gio_stub.AppInfo.launch_default_for_uri.assert_called_once_with(
            "file:///output", None
        )
        window.show_error.assert_not_called()

    def test_on_view_output_reports_missing_default_application(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "waveform.png"
            path.touch()
            output_file = SimpleNamespace(get_uri=lambda: "file:///output")
            gio_stub = SimpleNamespace(
                File=SimpleNamespace(new_for_path=lambda _path: output_file),
                AppInfo=SimpleNamespace(
                    launch_default_for_uri=Mock(return_value=False)
                ),
            )
            window = SimpleNamespace(
                output_file_path=lambda: path,
                show_error=Mock(),
                update_view_output_button=Mock(),
            )

            with patch("output_actions.Gio", gio_stub):
                WaveformWindow.on_view_output(window, None)

        window.show_error.assert_called_once_with(
            f"No default application is available for {path}."
        )


if __name__ == "__main__":
    unittest.main()
