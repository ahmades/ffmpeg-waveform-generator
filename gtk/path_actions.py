import os

from gi.repository import Gtk


class PathActions:
    """Handle input and output path selection dialogs."""

    def on_browse(self, _button, key, action):
        """Choose a file and update the selected input or output path.

        Args:
            _button: Browse button that opened the dialog.
            key: Configuration key for the path entry.
            action: GTK file chooser action to perform.

        Returns:
            None.
        """
        title = "Choose input audio" if key == "input" else "Choose output file"
        dialog = Gtk.FileChooserDialog(
            title=title,
            parent=self,
            action=action,
        )
        dialog.add_buttons(
            "Cancel",
            Gtk.ResponseType.CANCEL,
            "Select",
            Gtk.ResponseType.ACCEPT,
        )
        current = self.controls[key].get_text()
        if current:
            if action == Gtk.FileChooserAction.SAVE:
                dialog.set_current_name(os.path.basename(current))
                parent = os.path.dirname(current)
                if parent and os.path.isdir(parent):
                    dialog.set_current_folder(parent)
            elif os.path.exists(current):
                dialog.set_filename(current)
        if dialog.run() == Gtk.ResponseType.ACCEPT:
            selected = dialog.get_filename()
            if selected:
                self.controls[key].set_text(selected)
        dialog.destroy()
