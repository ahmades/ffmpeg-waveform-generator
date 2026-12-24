import json
import tempfile
import unittest
from pathlib import Path

from gtk.gui import COLOR_KEYS, DEFAULTS, WaveformWindow


class TextControl:
    def __init__(self, value=""):
        self.value = value

    def get_text(self):
        return self.value

    def set_text(self, value):
        self.value = value


class NumericControl:
    def __init__(self, value=0):
        self.value = value

    def get_value(self):
        return self.value

    def get_value_as_int(self):
        return int(self.value)

    def set_value(self, value):
        self.value = value


class ChoiceControl:
    def __init__(self, options, active=0):
        self.options = options
        self.active = active

    def get_active_text(self):
        return self.options[self.active]

    def set_active(self, active):
        self.active = active


class SwitchControl:
    def __init__(self, active=False):
        self.active = active

    def get_active(self):
        return self.active

    def set_active(self, active):
        self.active = active


class StatusControl:
    def __init__(self):
        self.text = ""

    def set_text(self, text):
        self.text = text


class ConfigStateHarness:
    collect_config = WaveformWindow.collect_config
    apply_config = WaveformWindow.apply_config

    def __init__(self):
        self.controls = {
            "input": TextControl(),
            "output": TextControl(),
            "width": NumericControl(600),
            "height": NumericControl(200),
            "amplitude_scale": ChoiceControl(("lin", "log", "sqrt", "cbrt")),
            "start_time": NumericControl(),
            "end_time": NumericControl(),
            "show_time_axis": SwitchControl(),
            "split_channel": SwitchControl(),
            "quiet": SwitchControl(True),
        }
        self.color_rows = {
            key: type("ColorRowStub", (), {"entry": TextControl(DEFAULTS[key])})()
            for _label, key in COLOR_KEYS
        }
        self.history_state = None
        self.undo_history = []
        self.redo_history = []
        self.applying_config = False
        self.flush_count = 0
        self.history_update_count = 0

    def flush_history_change(self):
        self.flush_count += 1

    def update_undo_redo_items(self):
        self.history_update_count += 1


class ConfigWorkflowHarness(ConfigStateHarness):
    on_open_configuration = WaveformWindow.on_open_configuration

    def __init__(self, config_path):
        super().__init__()
        self.config_path = str(config_path)
        self.saved_path = None
        self.status = StatusControl()
        self.errors = []

    def choose_config_path(self):
        return self.config_path

    def show_error(self, message):
        self.errors.append(message)


class ConfigurationStateTests(unittest.TestCase):
    def test_collect_config_normalizes_zero_end_time(self):
        window = ConfigStateHarness()
        window.controls["input"].set_text("source.wav")
        window.controls["output"].set_text("render.png")
        window.controls["start_time"].set_value(1.25)

        config = window.collect_config()

        self.assertEqual(config["input"], "source.wav")
        self.assertEqual(config["output"], "render.png")
        self.assertEqual(config["width"], 600)
        self.assertEqual(config["start_time"], 1.25)
        self.assertIsNone(config["end_time"])
        self.assertEqual(config["amplitude_scale"], "lin")
        for _label, key in COLOR_KEYS:
            self.assertEqual(config[key], DEFAULTS[key])

    def test_collect_config_maps_every_control_value(self):
        window = ConfigStateHarness()
        values = {
            "input": "source.wav",
            "output": "render.png",
            "width": 1280,
            "height": 720,
            "amplitude_scale": "sqrt",
            "start_time": 1.25,
            "end_time": 4.5,
            "show_time_axis": True,
            "split_channel": True,
            "quiet": False,
            "background_color": "#010203",
            "waveform_color": "#112233",
            "marker_color": "#445566",
            "axis_color": "#778899",
        }
        for key in ("input", "output"):
            window.controls[key].set_text(values[key])
        for key in ("width", "height", "start_time", "end_time"):
            window.controls[key].set_value(values[key])
        window.controls["amplitude_scale"].set_active(2)
        for key in ("show_time_axis", "split_channel", "quiet"):
            window.controls[key].set_active(values[key])
        for _label, key in COLOR_KEYS:
            window.color_rows[key].entry.set_text(values[key])

        self.assertEqual(window.collect_config(), values)

    def test_apply_config_uses_defaults_and_falls_back_for_unknown_scale(self):
        window = ConfigStateHarness()

        window.apply_config({"input": "source.wav", "amplitude_scale": "unknown"})

        self.assertEqual(window.controls["input"].get_text(), "source.wav")
        self.assertEqual(window.controls["width"].get_value(), DEFAULTS["width"])
        self.assertEqual(window.controls["height"].get_value(), DEFAULTS["height"])
        self.assertEqual(window.controls["amplitude_scale"].get_active_text(), "lin")
        self.assertTrue(window.controls["quiet"].get_active())
        self.assertEqual(window.controls["end_time"].get_value(), 0)
        self.assertFalse(window.applying_config)

    def test_apply_config_maps_every_value_to_controls(self):
        window = ConfigStateHarness()
        values = {
            "input": "source.wav",
            "output": "render.png",
            "width": 1280,
            "height": 720,
            "amplitude_scale": "cbrt",
            "background_color": "#010203",
            "waveform_color": "#112233",
            "marker_color": "#445566",
            "axis_color": "#778899",
            "start_time": 1.25,
            "end_time": 4.5,
            "show_time_axis": True,
            "split_channel": True,
            "quiet": False,
        }

        window.apply_config(values)

        self.assertEqual(window.collect_config(), values)

    def test_apply_config_records_one_undo_snapshot_and_clears_redo(self):
        window = ConfigStateHarness()
        previous = window.collect_config()
        window.history_state = previous
        window.redo_history.append({"input": "redo"})

        window.apply_config({"input": "changed.wav"})

        self.assertEqual(window.flush_count, 1)
        self.assertEqual(window.undo_history, [previous])
        self.assertEqual(window.redo_history, [])
        self.assertEqual(window.history_state, window.collect_config())
        self.assertEqual(window.controls["input"].get_text(), "changed.wav")
        self.assertEqual(window.history_update_count, 1)

    def test_apply_config_can_skip_history_recording(self):
        window = ConfigStateHarness()
        previous = window.collect_config()
        window.history_state = previous

        window.apply_config({"input": "undo.wav"}, record_history=False)

        self.assertEqual(window.flush_count, 0)
        self.assertEqual(window.undo_history, [])
        self.assertEqual(window.history_state, window.collect_config())
        self.assertEqual(window.history_update_count, 1)

    def test_open_configuration_updates_controls_and_undo_history(self):
        values = {"input": "loaded.wav", "width": 900, "end_time": 3.5}

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps(values), encoding="utf-8")
            window = ConfigWorkflowHarness(path)
            previous = window.collect_config()
            window.history_state = previous
            window.redo_history.append({"input": "redo.wav"})

            window.on_open_configuration(None)
            current = window.collect_config()

        self.assertEqual(current["input"], "loaded.wav")
        self.assertEqual(current["width"], 900)
        self.assertEqual(current["end_time"], 3.5)
        self.assertEqual(window.undo_history, [previous])
        self.assertEqual(window.redo_history, [])
        self.assertEqual(window.history_state, current)
        self.assertEqual(window.saved_path, str(path))
        self.assertEqual(window.status.text, f"Opened {path}")
        self.assertEqual(window.errors, [])


if __name__ == "__main__":
    unittest.main()
