import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from gtk.gui import WaveformWindow


class DialogActionTests(unittest.TestCase):
    def make_gtk_stub(self, response):
        dialog = Mock()
        dialog.run.return_value = response
        gtk_stub = SimpleNamespace(
            MessageDialog=Mock(return_value=dialog),
            MessageType=SimpleNamespace(QUESTION="question", ERROR="error"),
            ButtonsType=SimpleNamespace(NONE="none", CLOSE="close"),
            ResponseType=SimpleNamespace(CANCEL="cancel", YES="yes"),
        )
        return dialog, gtk_stub

    def test_delete_without_process_allows_window_to_close(self):
        window = SimpleNamespace(process=None)

        self.assertFalse(WaveformWindow.on_delete(window, None, None))

    def test_delete_with_active_process_and_keep_open(self):
        dialog, gtk_stub = self.make_gtk_stub("cancel")
        stop = Mock()
        window = SimpleNamespace(
            process=object(), close_when_finished=False, on_stop=stop
        )

        with patch("dialog_actions.Gtk", gtk_stub):
            should_block = WaveformWindow.on_delete(window, None, None)

        self.assertTrue(should_block)
        self.assertFalse(window.close_when_finished)
        stop.assert_not_called()
        dialog.format_secondary_text.assert_called_once_with(
            "Stop generation and close the application?"
        )
        dialog.add_button.assert_any_call("Keep open", "cancel")
        dialog.add_button.assert_any_call("Stop and close", "yes")
        dialog.destroy.assert_called_once_with()

    def test_delete_with_active_process_can_stop_and_close(self):
        _dialog, gtk_stub = self.make_gtk_stub("yes")
        stop = Mock()
        window = SimpleNamespace(
            process=object(), close_when_finished=False, on_stop=stop
        )

        with patch("dialog_actions.Gtk", gtk_stub):
            should_block = WaveformWindow.on_delete(window, None, None)

        self.assertTrue(should_block)
        self.assertTrue(window.close_when_finished)
        stop.assert_called_once_with(None)

    def test_show_error_uses_modal_error_dialog(self):
        dialog, gtk_stub = self.make_gtk_stub(None)
        window = SimpleNamespace()

        with patch("dialog_actions.Gtk", gtk_stub):
            WaveformWindow.show_error(window, "Something failed")

        gtk_stub.MessageDialog.assert_called_once_with(
            transient_for=window,
            modal=True,
            message_type="error",
            buttons="close",
            text="Something failed",
        )
        dialog.run.assert_called_once_with()
        dialog.destroy.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
