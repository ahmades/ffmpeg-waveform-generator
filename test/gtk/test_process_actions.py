import json
import signal
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from gtk.gui import GLib, WaveformWindow

from process_actions import ProcessActions


class StatusStub:
    def __init__(self):
        self.text = ""

    def set_text(self, text):
        self.text = text


class ButtonStub:
    def __init__(self, sensitive):
        self.sensitive = sensitive

    def get_sensitive(self):
        return self.sensitive

    def set_sensitive(self, sensitive):
        self.sensitive = sensitive


class WidgetContainerStub:
    def __init__(self, children):
        self.children = children

    def get_children(self):
        return self.children


class TraversalButtonStub:
    pass


class ProcessHarness:
    on_generate = WaveformWindow.on_generate
    read_process_output = WaveformWindow.read_process_output
    poll_process = WaveformWindow.poll_process
    remove_process_config = WaveformWindow.remove_process_config
    on_stop = WaveformWindow.on_stop
    force_stop = staticmethod(WaveformWindow.force_stop)

    def __init__(self, process=None, process_config=None):
        self.process = process
        self.process_config = process_config
        self.close_when_finished = False
        self.status = StatusStub()
        self.log_buffer = SimpleNamespace(set_text=lambda _text: None)
        self.buttons_states = []
        self.output_updates = 0
        self.destroyed = False
        self.errors = []

    def collect_config(self):
        return {"input": "source.wav", "output": "waveform.png"}

    def set_generation_buttons(self, running):
        self.buttons_states.append(running)

    def update_view_output_button(self):
        self.output_updates += 1

    def show_error(self, message):
        self.errors.append(message)

    def destroy(self):
        self.destroyed = True


class ButtonStateHarness:
    set_generation_buttons = WaveformWindow.set_generation_buttons

    def __init__(self):
        self.regular_button = ButtonStub(True)
        self.stop_button = ButtonStub(False)
        self.buttons = [self.regular_button, self.stop_button]
        self.generation_button_states = None
        self.menu_items = {
            key: ButtonStub(True)
            for key in (
                "open_configuration",
                "save",
                "save_as",
                "generate",
                "stop",
                "view_output",
            )
        }
        self.output_updates = 0
        self.history_updates = 0

    def iter_buttons(self, _widget):
        return iter(self.buttons)

    def update_view_output_button(self):
        self.output_updates += 1

    def update_undo_redo_items(self):
        self.history_updates += 1


class ButtonTraversalHarness:
    iter_buttons = WaveformWindow.iter_buttons


class ProcessActionTests(unittest.TestCase):
    def test_iter_buttons_recurses_through_nested_containers(self):
        first = TraversalButtonStub()
        second = TraversalButtonStub()
        root = WidgetContainerStub([first, WidgetContainerStub([second])])
        gtk_stub = SimpleNamespace(
            Button=TraversalButtonStub, Container=WidgetContainerStub
        )

        with patch("process_actions.Gtk", gtk_stub):
            buttons = list(ButtonTraversalHarness().iter_buttons(root))

        self.assertEqual(buttons, [first, second])

    def test_generation_disables_controls_and_restores_prior_sensitivity(self):
        window = ButtonStateHarness()

        window.set_generation_buttons(True)

        self.assertFalse(window.regular_button.sensitive)
        self.assertTrue(window.stop_button.sensitive)
        for key in ("open_configuration", "save", "save_as", "generate"):
            self.assertFalse(window.menu_items[key].sensitive)
        self.assertTrue(window.menu_items["stop"].sensitive)
        self.assertFalse(window.menu_items["view_output"].sensitive)
        self.assertEqual(window.output_updates, 1)
        self.assertEqual(window.history_updates, 1)

        window.set_generation_buttons(False)

        self.assertTrue(window.regular_button.sensitive)
        self.assertFalse(window.stop_button.sensitive)
        for key in ("open_configuration", "save", "save_as", "generate", "view_output"):
            self.assertTrue(window.menu_items[key].sensitive)
        self.assertFalse(window.menu_items["stop"].sensitive)
        self.assertIsNone(window.generation_button_states)
        self.assertEqual(window.output_updates, 2)
        self.assertEqual(window.history_updates, 2)

    def test_generate_snapshots_config_and_starts_process_and_reader(self):
        process = object()
        window = ProcessHarness()

        try:
            with (
                patch(
                    "process_actions.subprocess.Popen", return_value=process
                ) as popen,
                patch("process_actions.threading.Thread") as thread,
                patch(
                    "process_actions.GLib.timeout_add", return_value=31
                ) as timeout_add,
            ):
                window.on_generate(None)
        except Exception:
            window.remove_process_config()
            raise

        self.addCleanup(window.remove_process_config)
        self.assertIs(window.process, process)
        self.assertTrue(Path(window.process_config).is_file())
        with open(window.process_config, encoding="utf-8") as config_file:
            self.assertEqual(json.load(config_file), window.collect_config())
        self.assertEqual(popen.call_args.args[0][1], "--config")
        self.assertEqual(popen.call_args.args[0][2], window.process_config)
        self.assertEqual(window.status.text, "Generating...")
        self.assertEqual(window.buttons_states, [True])
        thread.assert_called_once()
        thread.return_value.start.assert_called_once_with()
        timeout_add.assert_called_once_with(200, window.poll_process)

    def test_poll_process_cleans_up_after_success_and_closes_when_requested(self):
        with tempfile.TemporaryDirectory() as directory:
            config_path = Path(directory) / "config.json"
            config_path.write_text("{}", encoding="utf-8")
            process = SimpleNamespace(poll=lambda: 0)
            window = ProcessHarness(process, str(config_path))
            window.close_when_finished = True

            result = window.poll_process()

        self.assertEqual(result, GLib.SOURCE_REMOVE)
        self.assertIsNone(window.process)
        self.assertIsNone(window.process_config)
        self.assertFalse(config_path.exists())
        self.assertEqual(window.buttons_states, [False])
        self.assertEqual(window.output_updates, 1)
        self.assertEqual(window.status.text, "Generation completed successfully.")
        self.assertTrue(window.destroyed)

    def test_poll_process_continues_while_generator_is_running(self):
        window = ProcessHarness(SimpleNamespace(poll=lambda: None))

        result = window.poll_process()

        self.assertEqual(result, GLib.SOURCE_CONTINUE)
        self.assertEqual(window.buttons_states, [])
        self.assertEqual(window.output_updates, 0)

    def test_stop_requests_sigterm_and_schedules_force_stop(self):
        process = SimpleNamespace(pid=4321)
        window = ProcessHarness(process)

        with (
            patch("process_actions.os.killpg") as killpg,
            patch(
                "process_actions.GLib.timeout_add_seconds", return_value=22
            ) as timeout_add,
        ):
            window.on_stop(None)

        killpg.assert_called_once_with(4321, signal.SIGTERM)
        timeout_add.assert_called_once_with(4, ProcessActions.force_stop, process)
        self.assertEqual(window.status.text, "Stopping generation...")

    def test_force_stop_sends_sigkill_only_if_process_is_still_running(self):
        process = SimpleNamespace(pid=4321, poll=lambda: None)

        with patch("process_actions.os.killpg") as killpg:
            result = ProcessActions.force_stop(process)

        self.assertEqual(result, GLib.SOURCE_REMOVE)
        killpg.assert_called_once_with(4321, signal.SIGKILL)


if __name__ == "__main__":
    unittest.main()
