import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from gtk.gui import WaveformWindow


class EntryStub:
    def __init__(self, value):
        self.value = value

    def get_text(self):
        return self.value

    def set_text(self, value):
        self.value = value


class PathActionTests(unittest.TestCase):
    def test_save_browse_prefills_existing_path_and_updates_selection(self):
        with tempfile.TemporaryDirectory() as directory:
            current_path = Path(directory) / "old.png"
            selected_path = Path(directory) / "new.png"
            entry = EntryStub(str(current_path))
            dialog = Mock()
            dialog.run.return_value = 1
            dialog.get_filename.return_value = str(selected_path)
            gtk_stub = SimpleNamespace(
                FileChooserAction=SimpleNamespace(SAVE="save", OPEN="open"),
                ResponseType=SimpleNamespace(CANCEL=0, ACCEPT=1),
                FileChooserDialog=Mock(return_value=dialog),
            )
            window = SimpleNamespace(controls={"output": entry})

            with patch("path_actions.Gtk", gtk_stub):
                WaveformWindow.on_browse(window, None, "output", "save")

        gtk_stub.FileChooserDialog.assert_called_once_with(
            title="Choose output file", parent=window, action="save"
        )
        dialog.set_current_name.assert_called_once_with("old.png")
        dialog.set_current_folder.assert_called_once_with(directory)
        self.assertEqual(entry.get_text(), str(selected_path))
        dialog.destroy.assert_called_once_with()

    def test_open_browse_cancellation_preserves_current_path(self):
        with tempfile.TemporaryDirectory() as directory:
            current_path = Path(directory) / "input.wav"
            current_path.touch()
            entry = EntryStub(str(current_path))
            dialog = Mock()
            dialog.run.return_value = 0
            gtk_stub = SimpleNamespace(
                FileChooserAction=SimpleNamespace(SAVE="save", OPEN="open"),
                ResponseType=SimpleNamespace(CANCEL=0, ACCEPT=1),
                FileChooserDialog=Mock(return_value=dialog),
            )
            window = SimpleNamespace(controls={"input": entry})

            with patch("path_actions.Gtk", gtk_stub):
                WaveformWindow.on_browse(window, None, "input", "open")

        gtk_stub.FileChooserDialog.assert_called_once_with(
            title="Choose input audio", parent=window, action="open"
        )
        dialog.set_filename.assert_called_once_with(str(current_path))
        dialog.get_filename.assert_not_called()
        self.assertEqual(entry.get_text(), str(current_path))
        dialog.destroy.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
