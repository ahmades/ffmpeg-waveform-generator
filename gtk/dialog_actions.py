from gi.repository import Gtk


class DialogActions:
    """Handle application confirmation and error dialogs."""

    def on_delete(self, _window, _event):
        """Confirm stopping active generation before allowing the window to close.

        Args:
            _window: Window receiving the delete event.
            _event: GTK delete event.

        Returns:
            bool: Whether to prevent the window from closing immediately.
        """
        if self.process is None:
            return False
        dialog = Gtk.MessageDialog(
            transient_for=self,
            modal=True,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.NONE,
            text="Generation is still running.",
        )
        dialog.format_secondary_text("Stop generation and close the application?")
        dialog.add_button("Keep open", Gtk.ResponseType.CANCEL)
        dialog.add_button("Stop and close", Gtk.ResponseType.YES)
        response = dialog.run()
        dialog.destroy()
        if response == Gtk.ResponseType.YES:
            self.close_when_finished = True
            self.on_stop(None)
        return True

    def show_error(self, message):
        """Display an error message in a modal dialog.

        Args:
            message: Error text to display.

        Returns:
            None.
        """
        dialog = Gtk.MessageDialog(
            transient_for=self,
            modal=True,
            message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.CLOSE,
            text=message,
        )
        dialog.run()
        dialog.destroy()
