import unittest
from types import SimpleNamespace
from unittest.mock import patch

from gtk.gui import GLib, WaveformWindow


class SensitivityStub:
    def __init__(self):
        self.sensitive = None

    def set_sensitive(self, sensitive):
        self.sensitive = sensitive


class SignalControlStub:
    def __init__(self):
        self.connections = []

    def connect(self, signal, callback):
        self.connections.append((signal, callback))


class EntryStub(SignalControlStub):
    pass


class SpinButtonStub(SignalControlStub):
    pass


class ComboBoxStub(SignalControlStub):
    pass


class SwitchStub(SignalControlStub):
    pass


class HistoryHarness:
    on_config_changed = WaveformWindow.on_config_changed
    commit_history_change = WaveformWindow.commit_history_change
    flush_history_change = WaveformWindow.flush_history_change
    update_undo_redo_items = WaveformWindow.update_undo_redo_items
    on_undo = WaveformWindow.on_undo
    on_redo = WaveformWindow.on_redo

    def __init__(self, current, history_state, undo_history=None, redo_history=None):
        self.current = dict(current)
        self.history_state = dict(history_state)
        self.undo_history = list(undo_history or [])
        self.redo_history = list(redo_history or [])
        self.history_timeout = 0
        self.applying_config = False
        self.process = None
        self.menu_items = {
            "undo": SensitivityStub(),
            "redo": SensitivityStub(),
        }
        self.applied_configs = []

    def collect_config(self):
        return dict(self.current)

    def apply_config(self, values, record_history=True):
        self.applied_configs.append((dict(values), record_history))
        self.current = dict(values)


class ConfigurationHistoryTests(unittest.TestCase):
    def test_connect_config_history_wires_control_signals(self):
        window = HistoryHarness({}, {})
        window.controls = {
            "entry": EntryStub(),
            "spin": SpinButtonStub(),
            "combo": ComboBoxStub(),
            "switch": SwitchStub(),
            "other": object(),
        }
        color_entry = EntryStub()
        window.color_rows = {"waveform": SimpleNamespace(entry=color_entry)}
        gtk_stub = SimpleNamespace(
            Entry=EntryStub,
            SpinButton=SpinButtonStub,
            ComboBox=ComboBoxStub,
            Switch=SwitchStub,
        )

        with patch("config_history.Gtk", gtk_stub):
            WaveformWindow.connect_config_history(window)

        for key, signal in (
            ("entry", "changed"),
            ("spin", "value-changed"),
            ("combo", "changed"),
            ("switch", "notify::active"),
        ):
            self.assertEqual(
                window.controls[key].connections,
                [(signal, window.on_config_changed)],
            )
        self.assertEqual(
            color_entry.connections, [("changed", window.on_config_changed)]
        )
        self.assertEqual(window.controls["other"].__class__, object)

    def test_commit_bounds_undo_history_and_clears_redo(self):
        old_state = {"width": 100}
        current = {"width": 200}
        undo_history = [{"width": value} for value in range(100)]
        window = HistoryHarness(
            current,
            old_state,
            undo_history=undo_history,
            redo_history=[{"width": 50}],
        )
        window.history_timeout = 17

        result = window.commit_history_change()

        self.assertEqual(result, GLib.SOURCE_REMOVE)
        self.assertEqual(window.history_timeout, 0)
        self.assertEqual(len(window.undo_history), 100)
        self.assertEqual(window.undo_history[0], {"width": 1})
        self.assertEqual(window.undo_history[-1], old_state)
        self.assertEqual(window.redo_history, [])
        self.assertEqual(window.history_state, current)
        self.assertTrue(window.menu_items["undo"].sensitive)
        self.assertFalse(window.menu_items["redo"].sensitive)

    def test_undo_and_redo_restore_configuration_snapshots(self):
        initial = {"width": 600}
        previous = {"width": 300}
        window = HistoryHarness(initial, initial, undo_history=[previous])

        window.on_undo(None)

        self.assertEqual(window.current, previous)
        self.assertEqual(window.history_state, previous)
        self.assertEqual(window.undo_history, [])
        self.assertEqual(window.redo_history, [initial])
        self.assertEqual(window.applied_configs, [(previous, False)])

        window.on_redo(None)

        self.assertEqual(window.current, initial)
        self.assertEqual(window.history_state, initial)
        self.assertEqual(window.undo_history, [previous])
        self.assertEqual(window.redo_history, [])
        self.assertEqual(window.applied_configs[-1], (initial, False))

    def test_config_change_reschedules_history_commit(self):
        window = HistoryHarness({"width": 200}, {"width": 100})
        window.history_timeout = 12

        with (
            patch("gtk.gui.GLib.source_remove") as source_remove,
            patch("gtk.gui.GLib.timeout_add", return_value=34) as timeout_add,
        ):
            window.on_config_changed()

        source_remove.assert_called_once_with(12)
        timeout_add.assert_called_once_with(450, window.commit_history_change)
        self.assertEqual(window.history_timeout, 34)
        self.assertTrue(window.menu_items["undo"].sensitive)
        self.assertFalse(window.menu_items["redo"].sensitive)


if __name__ == "__main__":
    unittest.main()
