import os
import subprocess
from pathlib import Path

from gi.repository import Gio, GLib


PROJECT_DIR = Path(__file__).resolve().parent.parent


def is_video_output(path):
    """Return whether the output path's MIME type is a video.

    Args:
        path: Output filename to inspect.

    Returns:
        bool: Whether the filename resolves to a video MIME type.
    """
    if not path.strip():
        return False
    try:
        result = subprocess.run(
            ["mimetype", "--brief", "--", os.path.basename(path)],
            capture_output=True,
            check=False,
            text=True,
        )
    except OSError:
        return False
    return result.returncode == 0 and result.stdout.strip().startswith("video/")


class OutputActions:
    """Resolve output paths and coordinate opening generated output files."""

    def on_output_changed(self, _entry):
        """Refresh conditional colors and output availability after edits.

        Args:
            _entry: Output entry that emitted the changed signal.

        Returns:
            None.
        """
        self.update_conditional_color_rows()
        self.update_view_output_button()

    def output_file_path(self):
        """Resolve the configured output path relative to the project directory.

        Args:
            None.

        Returns:
            Path | None: Resolved output path, or None when no path is set.
        """
        output = self.controls["output"].get_text()
        if not output:
            return None
        path = Path(output)
        if not path.is_absolute():
            path = PROJECT_DIR / path
        return path.resolve()

    def update_view_output_button(self):
        """Synchronize output-opening controls with file and process state.

        Args:
            None.

        Returns:
            None.
        """
        if not hasattr(self, "view_output_button"):
            return
        path = self.output_file_path()
        available = self.process is None and path is not None and path.is_file()
        self.view_output_button.set_sensitive(available)
        if hasattr(self, "menu_items"):
            self.menu_items["view_output"].set_sensitive(available)

    def on_view_output(self, _button):
        """Open the generated output with the system's default application.

        Args:
            _button: Button that requested opening the output.

        Returns:
            None.
        """
        path = self.output_file_path()
        if path is None or not path.is_file():
            self.update_view_output_button()
            return
        uri = Gio.File.new_for_path(str(path)).get_uri()
        try:
            if not Gio.AppInfo.launch_default_for_uri(uri, None):
                self.show_error(f"No default application is available for {path}.")
        except GLib.Error as error:
            self.show_error(f"Could not open output: {error.message}")
