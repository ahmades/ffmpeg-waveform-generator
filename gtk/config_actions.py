import json
import os

from gi.repository import Gtk

from config_io import load_config, save_config


class ConfigurationActions:
    """Handle configuration file selection, loading, saving, and UI feedback."""

    def choose_config_path(self, save=False):
        """Prompt for a JSON configuration path and return the selected filename.

        Args:
            save: Whether the dialog should select a destination for saving.

        Returns:
            str | None: Selected filename, or None if the dialog was cancelled.
        """
        title = "Save configuration" if save else "Open configuration"
        action = Gtk.FileChooserAction.SAVE if save else Gtk.FileChooserAction.OPEN
        dialog = Gtk.FileChooserDialog(title=title, parent=self, action=action)
        dialog.add_buttons(
            "Cancel",
            Gtk.ResponseType.CANCEL,
            "Save" if save else "Open",
            Gtk.ResponseType.ACCEPT,
        )
        filter_json = Gtk.FileFilter()
        filter_json.set_name("JSON files")
        filter_json.add_pattern("*.json")
        dialog.add_filter(filter_json)
        filter_all = Gtk.FileFilter()
        filter_all.set_name("All files")
        filter_all.add_pattern("*")
        dialog.add_filter(filter_all)
        if save:
            dialog.set_do_overwrite_confirmation(True)
            dialog.set_current_name("waveform-config.json")
            if self.saved_path:
                dialog.set_filename(self.saved_path)
        elif self.saved_path and os.path.exists(self.saved_path):
            dialog.set_filename(self.saved_path)
        result = dialog.run()
        selected = dialog.get_filename() if result == Gtk.ResponseType.ACCEPT else None
        dialog.destroy()
        return selected

    def on_open_configuration(self, _button):
        """Load a selected JSON configuration and report success or failure.

        Args:
            _button: Button that requested opening a configuration.

        Returns:
            None.
        """
        selected = self.choose_config_path()
        if not selected:
            return
        try:
            values = load_config(selected)
            self.apply_config(values)
            self.saved_path = selected
            self.status.set_text(f"Opened {selected}")
        except (OSError, json.JSONDecodeError, ValueError, TypeError) as error:
            self.show_error(f"Could not open configuration: {error}")

    def save_to_path(self, path):
        """Write current settings to JSON and update the saved path.

        Args:
            path: Destination filename for the configuration.

        Returns:
            None.
        """
        try:
            save_config(path, self.collect_config())
            self.saved_path = path
            self.status.set_text(f"Saved {path}")
        except OSError as error:
            self.show_error(f"Could not save configuration: {error}")

    def on_save(self, _button):
        """Save to the current path or prompt for a configuration path.

        Args:
            _button: Save button that requested the operation.

        Returns:
            None.
        """
        path = self.saved_path or self.choose_config_path(save=True)
        if path:
            self.save_to_path(path)

    def on_save_as(self, _button):
        """Prompt for a configuration path and save the current settings there.

        Args:
            _button: Save As button that requested the operation.

        Returns:
            None.
        """
        path = self.choose_config_path(save=True)
        if path:
            self.save_to_path(path)
