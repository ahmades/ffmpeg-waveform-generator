import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from gtk.gui import WaveformWindow


class StatusStub:
    def __init__(self):
        self.text = ""

    def set_text(self, text):
        self.text = text


class ConfigurationIOTests(unittest.TestCase):
    def test_save_uses_existing_path_without_opening_a_dialog(self):
        saved = []
        window = SimpleNamespace(
            saved_path="existing.json",
            choose_config_path=lambda **_kwargs: self.fail("unexpected dialog"),
            save_to_path=saved.append,
        )

        WaveformWindow.on_save(window, None)

        self.assertEqual(saved, ["existing.json"])

    def test_save_prompts_when_no_path_is_set(self):
        saved = []
        prompts = []

        def choose_config_path(**kwargs):
            prompts.append(kwargs)
            return "selected.json"

        window = SimpleNamespace(
            saved_path=None,
            choose_config_path=choose_config_path,
            save_to_path=saved.append,
        )

        WaveformWindow.on_save(window, None)

        self.assertEqual(prompts, [{"save": True}])
        self.assertEqual(saved, ["selected.json"])

    def test_save_as_always_prompts_for_a_path(self):
        saved = []
        prompts = []

        def choose_config_path(**kwargs):
            prompts.append(kwargs)
            return "new-config.json"

        window = SimpleNamespace(
            choose_config_path=choose_config_path,
            save_to_path=saved.append,
        )

        WaveformWindow.on_save_as(window, None)

        self.assertEqual(prompts, [{"save": True}])
        self.assertEqual(saved, ["new-config.json"])

    def test_save_path_chooser_configures_dialog_and_json_filters(self):
        dialog = Mock()
        dialog.run.return_value = 1
        dialog.get_filename.return_value = "selected.json"
        json_filter = Mock()
        all_filter = Mock()
        gtk_stub = SimpleNamespace(
            FileChooserAction=SimpleNamespace(SAVE="save", OPEN="open"),
            ResponseType=SimpleNamespace(CANCEL=0, ACCEPT=1),
            FileChooserDialog=Mock(return_value=dialog),
            FileFilter=Mock(side_effect=[json_filter, all_filter]),
        )
        window = SimpleNamespace(saved_path="existing.json")

        with patch("config_actions.Gtk", gtk_stub):
            selected = WaveformWindow.choose_config_path(window, save=True)

        self.assertEqual(selected, "selected.json")
        gtk_stub.FileChooserDialog.assert_called_once_with(
            title="Save configuration", parent=window, action="save"
        )
        dialog.set_do_overwrite_confirmation.assert_called_once_with(True)
        dialog.set_current_name.assert_called_once_with("waveform-config.json")
        dialog.set_filename.assert_called_once_with("existing.json")
        self.assertEqual(json_filter.set_name.call_args.args, ("JSON files",))
        self.assertEqual(json_filter.add_pattern.call_args.args, ("*.json",))
        self.assertEqual(all_filter.set_name.call_args.args, ("All files",))
        self.assertEqual(all_filter.add_pattern.call_args.args, ("*",))
        dialog.destroy.assert_called_once_with()

    def test_cancelled_open_does_not_apply_configuration(self):
        applied = []
        window = SimpleNamespace(
            choose_config_path=lambda: None,
            apply_config=applied.append,
        )

        WaveformWindow.on_open_configuration(window, None)

        self.assertEqual(applied, [])

    def test_save_to_path_writes_json_and_updates_status(self):
        values = {"input": "source.wav", "width": 600}
        status = StatusStub()
        errors = []
        window = SimpleNamespace(
            collect_config=lambda: values,
            saved_path=None,
            status=status,
            show_error=errors.append,
        )

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            WaveformWindow.save_to_path(window, str(path))

            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.endswith("\n"))
            self.assertEqual(json.loads(text), values)
            self.assertEqual(window.saved_path, str(path))
            self.assertEqual(status.text, f"Saved {path}")
            self.assertEqual(errors, [])

    def test_open_configuration_applies_json_object_and_updates_status(self):
        values = {"input": "source.wav", "width": 800}
        status = StatusStub()
        applied = []
        errors = []

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps(values), encoding="utf-8")
            window = SimpleNamespace(
                choose_config_path=lambda: str(path),
                apply_config=applied.append,
                saved_path=None,
                status=status,
                show_error=errors.append,
            )

            WaveformWindow.on_open_configuration(window, None)

        self.assertEqual(applied, [values])
        self.assertEqual(window.saved_path, str(path))
        self.assertEqual(status.text, f"Opened {path}")
        self.assertEqual(errors, [])

    def test_open_configuration_rejects_non_object_json(self):
        status = StatusStub()
        applied = []
        errors = []

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text("[]", encoding="utf-8")
            window = SimpleNamespace(
                choose_config_path=lambda: str(path),
                apply_config=applied.append,
                saved_path=None,
                status=status,
                show_error=errors.append,
            )

            WaveformWindow.on_open_configuration(window, None)

        self.assertEqual(applied, [])
        self.assertIsNone(window.saved_path)
        self.assertEqual(status.text, "")
        self.assertEqual(len(errors), 1)
        self.assertIn("Configuration must be a JSON object", errors[0])


if __name__ == "__main__":
    unittest.main()
