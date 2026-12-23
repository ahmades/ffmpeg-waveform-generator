import json
import os
import signal
import subprocess
import tempfile
import threading
from pathlib import Path

from gi.repository import GLib, Gtk


PROJECT_DIR = Path(__file__).resolve().parent.parent
GENERATOR = PROJECT_DIR / "src" / "generate_waveform.sh"


class ProcessActions:
    """Manage generator processes, output streaming, and termination."""

    def iter_buttons(self, widget):
        """Yield buttons recursively from a GTK widget subtree.

        Args:
            widget: Root widget to search.

        Yields:
            Gtk.Button: Each button found in the widget subtree.
        """
        if isinstance(widget, Gtk.Button):
            yield widget
        if isinstance(widget, Gtk.Container):
            for child in widget.get_children():
                yield from self.iter_buttons(child)

    def set_generation_buttons(self, running):
        """Disable editing during generation and restore prior button states.

        Args:
            running: Whether the generator process is currently active.

        Returns:
            None.
        """
        if running:
            self.generation_button_states = {
                button: button.get_sensitive() for button in self.iter_buttons(self)
            }
            for button in self.generation_button_states:
                button.set_sensitive(button is self.stop_button)
        elif self.generation_button_states is not None:
            for button, was_sensitive in self.generation_button_states.items():
                button.set_sensitive(was_sensitive)
            self.generation_button_states = None

        for key in ("open_configuration", "save", "save_as", "generate"):
            self.menu_items[key].set_sensitive(not running)
        self.menu_items["stop"].set_sensitive(running)
        self.menu_items["view_output"].set_sensitive(False if running else True)
        self.update_view_output_button()
        self.update_undo_redo_items()

    def on_generate(self, _button):
        """Start waveform generation with a temporary settings snapshot.

        Args:
            _button: Generate button that requested the operation.

        Returns:
            None.
        """
        if self.process is not None:
            return
        if not GENERATOR.is_file():
            self.show_error(f"Generator not found: {GENERATOR}")
            return
        try:
            descriptor, config_path = tempfile.mkstemp(
                prefix="ffmpeg-waveform-", suffix=".json"
            )
            with os.fdopen(descriptor, "w", encoding="utf-8") as config_file:
                json.dump(self.collect_config(), config_file, indent=2)
                config_file.write("\n")
            self.process_config = config_path
            self.process = subprocess.Popen(
                [str(GENERATOR), "--config", config_path],
                cwd=PROJECT_DIR,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                errors="replace",
                bufsize=1,
                start_new_session=True,
            )
        except (OSError, ValueError) as error:
            self.remove_process_config()
            self.process = None
            self.update_view_output_button()
            self.show_error(f"Could not start generator: {error}")
            return

        self.log_buffer.set_text("")
        self.status.set_text("Generating...")
        self.set_generation_buttons(True)
        threading.Thread(
            target=self.read_process_output, args=(self.process,), daemon=True
        ).start()
        GLib.timeout_add(200, self.poll_process)

    def read_process_output(self, process):
        """Forward subprocess output to the GTK main loop for display.

        Args:
            process: Running generator process whose output is read.

        Returns:
            None.
        """
        if process.stdout is not None:
            for line in process.stdout:
                GLib.idle_add(self.append_log, line)
            process.stdout.close()

    def append_log(self, line):
        """Append one process-output line and schedule scrolling to the end.

        Args:
            line: Text received from the generator process.

        Returns:
            bool: False, so this idle callback is not repeated.
        """
        end = self.log_buffer.get_end_iter()
        self.log_buffer.insert(end, line)
        self.log_buffer.move_mark(self.log_end_mark, self.log_buffer.get_end_iter())
        self.schedule_log_scroll()
        return False

    def schedule_log_scroll(self):
        """Queue one idle callback to scroll to the newest log output.

        Args:
            None.

        Returns:
            None.
        """
        if not self.log_scroll_pending:
            self.log_scroll_pending = True
            GLib.idle_add(self.scroll_log_to_end)

    def scroll_log_to_end(self):
        """Move the log view and scrollbar to the end of the buffer.

        Args:
            None.

        Returns:
            bool: False, so this idle callback is not repeated.
        """
        self.log_scroll_pending = False
        self.log_view.scroll_to_mark(self.log_end_mark, 0.0, True, 0.0, 1.0)
        adjustment = self.log_scroll.get_vadjustment()
        adjustment.set_value(adjustment.get_upper() - adjustment.get_page_size())
        return False

    def poll_process(self):
        """Check generation status and update the UI when the process exits.

        Args:
            None.

        Returns:
            int: GLib source result indicating whether polling should continue.
        """
        if self.process is None:
            return GLib.SOURCE_REMOVE
        result = self.process.poll()
        if result is None:
            return GLib.SOURCE_CONTINUE
        self.process = None
        self.set_generation_buttons(False)
        self.update_view_output_button()
        self.remove_process_config()
        if result == 0:
            self.status.set_text("Generation completed successfully.")
        else:
            self.status.set_text(f"Generation failed with exit status {result}.")
        if self.close_when_finished:
            self.destroy()
        return GLib.SOURCE_REMOVE

    def remove_process_config(self):
        """Delete the temporary configuration file used by the process.

        Args:
            None.

        Returns:
            None.
        """
        if self.process_config:
            try:
                os.unlink(self.process_config)
            except FileNotFoundError:
                pass
            self.process_config = None

    def on_stop(self, _button):
        """Request graceful termination of the running generation process.

        Args:
            _button: Stop button that requested termination.

        Returns:
            None.
        """
        if self.process is None:
            return
        try:
            os.killpg(self.process.pid, signal.SIGTERM)
            self.status.set_text("Stopping generation...")
            GLib.timeout_add_seconds(4, self.force_stop, self.process)
        except ProcessLookupError:
            pass

    @staticmethod
    def force_stop(process):
        """Kill the process group if it remains active after the grace period.

        Args:
            process: Process whose process group may need to be killed.

        Returns:
            int: GLib source result removing the timeout callback.
        """
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        return GLib.SOURCE_REMOVE
