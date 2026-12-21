#!/usr/bin/env python3

import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

try:
    import gi

    gi.require_version("Gdk", "3.0")
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gdk, Gio, GLib, Gtk
except (ImportError, ValueError) as error:
    print(
        "GTK frontend dependencies are missing. Install python3-gi and "
        "gir1.2-gtk-3.0 with your system package manager.",
        file=sys.stderr,
    )
    raise SystemExit(1) from error


PROJECT_DIR = Path(__file__).resolve().parent.parent
GENERATOR = PROJECT_DIR / "src" / "generate_waveform.sh"
TITLE = "FFmpeg waveform generator"
LABEL_WIDTH = 220
DEFAULTS = {
    "input": "",
    "output": "",
    "width": 600,
    "height": 200,
    "amplitude_scale": "lin",
    "background_color": "rgba(0,0,0,0)",
    "waveform_color": "white",
    "marker_color": "yellow",
    "axis_color": "white",
    "start_time": 0,
    "end_time": None,
    "show_time_axis": False,
    "split_channel": False,
    "quiet": True,
}
COLOR_KEYS = (
    ("Background color", "background_color"),
    ("Waveform color", "waveform_color"),
    ("Marker color", "marker_color"),
    ("Axis color", "axis_color"),
)


def parse_color(value):
    """Return a GTK color when the FFmpeg value has an unambiguous preview."""
    value = value.strip()
    match = re.fullmatch(r"#?([0-9a-fA-F]{6})([0-9a-fA-F]{2})?", value)
    if match:
        channels = match.group(1)
        alpha = match.group(2)
        color = Gdk.RGBA()
        color.red = int(channels[0:2], 16) / 255
        color.green = int(channels[2:4], 16) / 255
        color.blue = int(channels[4:6], 16) / 255
        color.alpha = int(alpha, 16) / 255 if alpha else 1
        return color

    match = re.fullmatch(
        r"rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})"
        r"\s*(?:,\s*(0(?:\.\d+)?|1(?:\.0+)?))?\s*\)",
        value,
        re.IGNORECASE,
    )
    if match:
        red, green, blue = (int(match.group(index)) for index in (1, 2, 3))
        alpha = float(match.group(4)) if match.group(4) else 1
        if max(red, green, blue) <= 255:
            color = Gdk.RGBA()
            color.red = red / 255
            color.green = green / 255
            color.blue = blue / 255
            color.alpha = alpha
            return color
        return None

    color = Gdk.RGBA()
    if color.parse(value):
        return color
    return None


def color_to_hex(color):
    red, green, blue, alpha = (
        round(max(0, min(1, channel)) * 255)
        for channel in (color.red, color.green, color.blue, color.alpha)
    )
    if alpha == 255:
        return f"#{red:02x}{green:02x}{blue:02x}"
    return f"#{red:02x}{green:02x}{blue:02x}{alpha:02x}"


def is_video_output(path):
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


class ColorRow:
    def __init__(self, label, value):
        self.box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.label = Gtk.Label(label=label, xalign=0)
        self.label.set_size_request(LABEL_WIDTH, -1)
        self.picker = Gtk.ColorButton()
        Gtk.ColorChooser.set_use_alpha(self.picker, True)
        self.picker.set_title(f"Choose {label.lower()}")
        self.entry = Gtk.Entry()
        self.entry.set_hexpand(True)
        self.entry.set_text(str(value))
        self.syncing = False
        self.box.pack_start(self.label, False, False, 0)
        self.box.pack_start(self.picker, False, False, 0)
        self.box.pack_start(self.entry, True, True, 0)
        self.entry.connect("changed", self.on_entry_changed)
        self.picker.connect("color-set", self.on_color_set)
        self.sync_picker()

    def on_entry_changed(self, _entry):
        self.sync_picker()

    def sync_picker(self):
        color = parse_color(self.entry.get_text())
        self.picker.set_sensitive(color is not None)
        if color is not None:
            self.picker.set_tooltip_text(None)
            self.syncing = True
            self.picker.set_rgba(color)
            self.syncing = False
        else:
            placeholder = Gdk.RGBA()
            placeholder.alpha = 0
            self.picker.set_rgba(placeholder)
            self.picker.set_tooltip_text("No picker preview for this FFmpeg color value")

    def on_color_set(self, _picker):
        if not self.syncing:
            self.entry.set_text(color_to_hex(self.picker.get_rgba()))


class WaveformWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title=TITLE)
        self.set_default_size(760, 760)
        self.set_border_width(12)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.process = None
        self.process_config = None
        self.generation_button_states = None
        self.saved_path = None
        self.close_when_finished = False
        self.log_buffer = Gtk.TextBuffer()
        self.log_end_mark = self.log_buffer.create_mark(
            "log-end", self.log_buffer.get_end_iter(), True
        )
        self.log_scroll_pending = False
        self.controls = {}
        self.color_rows = {}

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.add(outer)
        form = Gtk.Grid(column_spacing=10, row_spacing=8)
        outer.pack_start(form, False, False, 0)

        self.add_path_row(form, 0, "Input", "input", Gtk.FileChooserAction.OPEN)
        self.add_path_row(form, 1, "Output", "output", Gtk.FileChooserAction.SAVE)

        self.add_grid_spin(form, 2, "Start time (s)", "start_time", 0, 999999999, 0, 0.1)
        self.add_grid_spin(form, 3, "End time (0 = input end)", "end_time", 0, 999999999, 0, 0.1)
        self.add_grid_spin(form, 4, "Width", "width", 1, 16384, 600, 1)
        self.add_grid_spin(form, 5, "Height", "height", 1, 16384, 200, 1)

        scale_label = Gtk.Label(label="Amplitude scale", xalign=0)
        scale_label.set_size_request(LABEL_WIDTH, -1)
        self.controls["amplitude_scale"] = Gtk.ComboBoxText()
        for scale in ("lin", "log", "sqrt", "cbrt"):
            self.controls["amplitude_scale"].append_text(scale)
        self.controls["amplitude_scale"].set_active(0)
        form.attach(scale_label, 0, 6, 1, 1)
        form.attach(self.controls["amplitude_scale"], 1, 6, 2, 1)

        color_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for label, key in COLOR_KEYS:
            row = ColorRow(label, DEFAULTS[key])
            if key in ("marker_color", "axis_color"):
                row.box.set_no_show_all(True)
            self.color_rows[key] = row
            color_box.pack_start(row.box, False, False, 0)
        form.attach(color_box, 0, 7, 3, 1)

        switches = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.add_switch(switches, "Show time axis", "show_time_axis", False)
        self.add_switch(switches, "Split channel", "split_channel", False)
        self.add_switch(switches, "Quiet", "quiet", True)
        self.add_switch(switches, "Show log", "show_log", True)
        form.attach(switches, 0, 8, 3, 1)
        self.controls["output"].connect("changed", self.on_output_changed)
        self.controls["show_time_axis"].connect("notify::active", self.on_axis_toggled)
        self.controls["show_log"].connect("notify::active", self.on_show_log_toggled)
        self.update_conditional_color_rows()

        buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        outer.pack_start(buttons, False, False, 0)
        self.add_button(buttons, "Load", self.on_load)
        self.add_button(buttons, "Save", self.on_save)
        self.add_button(buttons, "Save as", self.on_save_as)
        self.generate_button = self.add_button(buttons, "Generate", self.on_generate)
        self.view_output_button = self.add_button(buttons, "View output", self.on_view_output)
        self.view_output_button.set_sensitive(False)
        self.stop_button = self.add_button(buttons, "Stop", self.on_stop)
        self.stop_button.set_sensitive(False)

        self.status = Gtk.Label(label="Ready", xalign=0)
        outer.pack_start(self.status, False, False, 0)
        log_scroll = Gtk.ScrolledWindow()
        log_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        log_scroll.set_vexpand(True)
        log_scroll.set_no_show_all(True)
        log_view = Gtk.TextView(buffer=self.log_buffer)
        log_view.set_editable(False)
        log_view.set_cursor_visible(False)
        log_view.set_monospace(True)
        log_view.set_wrap_mode(Gtk.WrapMode.NONE)
        log_scroll.add(log_view)
        self.log_view = log_view
        self.log_scroll = log_scroll
        outer.pack_start(log_scroll, True, True, 0)
        if self.controls["show_log"].get_active():
            self.show_conditional_widget(self.log_scroll)
        else:
            self.log_scroll.hide()

        self.connect("delete-event", self.on_delete)
        self.connect("destroy", self.on_destroy)

    @staticmethod
    def on_destroy(_window):
        if Gtk.main_level() > 0:
            Gtk.main_quit()

    def add_path_row(self, grid, row, label, key, action):
        label_widget = Gtk.Label(label=label, xalign=0)
        label_widget.set_size_request(LABEL_WIDTH, -1)
        grid.attach(label_widget, 0, row, 1, 1)
        entry = Gtk.Entry()
        entry.set_hexpand(True)
        self.controls[key] = entry
        grid.attach(entry, 1, row, 1, 1)
        browse = Gtk.Button(label="Browse...")
        browse.connect("clicked", self.on_browse, key, action)
        grid.attach(browse, 2, row, 1, 1)

    def add_labeled_spin(self, box, label, key, lower, upper, initial, step):
        control = Gtk.SpinButton.new_with_range(lower, upper, step)
        control.set_digits(3 if step < 1 else 0)
        control.set_value(initial)
        box.pack_start(Gtk.Label(label=label, xalign=0), False, False, 0)
        box.pack_start(control, True, True, 0)
        self.controls[key] = control

    def add_grid_spin(self, grid, row, label, key, lower, upper, initial, step):
        control = Gtk.SpinButton.new_with_range(lower, upper, step)
        control.set_digits(3 if step < 1 else 0)
        control.set_value(initial)
        control.set_hexpand(True)
        label_widget = Gtk.Label(label=label, xalign=0)
        label_widget.set_size_request(LABEL_WIDTH, -1)
        grid.attach(label_widget, 0, row, 1, 1)
        grid.attach(control, 1, row, 2, 1)
        self.controls[key] = control

    def add_switch(self, box, label, key, initial):
        control = Gtk.Switch()
        control.set_active(initial)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        label_widget = Gtk.Label(label=label, xalign=0)
        label_widget.set_size_request(LABEL_WIDTH, -1)
        row.pack_start(label_widget, False, False, 0)
        row.pack_start(control, False, False, 0)
        box.pack_start(row, False, False, 0)
        self.controls[key] = control

    def update_conditional_color_rows(self):
        if not self.color_rows:
            return
        if is_video_output(self.controls["output"].get_text()):
            self.show_conditional_widget(self.color_rows["marker_color"].box)
        else:
            self.color_rows["marker_color"].box.hide()
        if self.controls["show_time_axis"].get_active():
            self.show_conditional_widget(self.color_rows["axis_color"].box)
        else:
            self.color_rows["axis_color"].box.hide()

    @staticmethod
    def show_conditional_widget(widget):
        widget.set_no_show_all(False)
        widget.show_all()
        widget.set_no_show_all(True)

    def on_output_changed(self, _entry):
        self.update_conditional_color_rows()
        self.update_view_output_button()

    def on_axis_toggled(self, _control, _property):
        self.update_conditional_color_rows()

    def on_show_log_toggled(self, control, _property):
        if control.get_active():
            self.show_conditional_widget(self.log_scroll)
            self.schedule_log_scroll()
        else:
            self.log_scroll.hide()

    def output_file_path(self):
        output = self.controls["output"].get_text()
        if not output:
            return None
        path = Path(output)
        if not path.is_absolute():
            path = PROJECT_DIR / path
        return path.resolve()

    def update_view_output_button(self):
        if not hasattr(self, "view_output_button"):
            return
        path = self.output_file_path()
        available = self.process is None and path is not None and path.is_file()
        self.view_output_button.set_sensitive(available)

    def on_view_output(self, _button):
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

    @staticmethod
    def iter_buttons(widget):
        if isinstance(widget, Gtk.Button):
            yield widget
        if isinstance(widget, Gtk.Container):
            for child in widget.get_children():
                yield from WaveformWindow.iter_buttons(child)

    def set_generation_buttons(self, running):
        if running:
            self.generation_button_states = {
                button: button.get_sensitive() for button in self.iter_buttons(self)
            }
            for button in self.generation_button_states:
                button.set_sensitive(button is self.stop_button)
            return

        if self.generation_button_states is None:
            return
        for button, was_sensitive in self.generation_button_states.items():
            button.set_sensitive(was_sensitive)
        self.generation_button_states = None

    @staticmethod
    def add_button(box, label, callback):
        button = Gtk.Button(label=label)
        button.connect("clicked", callback)
        box.pack_start(button, False, False, 0)
        return button

    def on_browse(self, _button, key, action):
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

    def collect_config(self):
        config = {
            "input": self.controls["input"].get_text(),
            "output": self.controls["output"].get_text(),
            "width": self.controls["width"].get_value_as_int(),
            "height": self.controls["height"].get_value_as_int(),
            "amplitude_scale": self.controls["amplitude_scale"].get_active_text(),
            "start_time": self.controls["start_time"].get_value(),
            "show_time_axis": self.controls["show_time_axis"].get_active(),
            "split_channel": self.controls["split_channel"].get_active(),
            "quiet": self.controls["quiet"].get_active(),
        }
        end_time = self.controls["end_time"].get_value()
        config["end_time"] = end_time if end_time > 0 else None
        for _label, key in COLOR_KEYS:
            config[key] = self.color_rows[key].entry.get_text()
        return config

    def apply_config(self, values):
        config = DEFAULTS.copy()
        config.update(values)
        self.controls["input"].set_text(str(config["input"] or ""))
        self.controls["output"].set_text(str(config["output"] or ""))
        self.controls["width"].set_value(float(config["width"] or 600))
        self.controls["height"].set_value(float(config["height"] or 200))
        scales = ("lin", "log", "sqrt", "cbrt")
        scale = config["amplitude_scale"]
        self.controls["amplitude_scale"].set_active(scales.index(scale) if scale in scales else 0)
        for _label, key in COLOR_KEYS:
            self.color_rows[key].entry.set_text(str(config[key]))
        self.controls["start_time"].set_value(float(config["start_time"] or 0))
        self.controls["end_time"].set_value(float(config["end_time"] or 0))
        for key in ("show_time_axis", "split_channel", "quiet"):
            self.controls[key].set_active(bool(config[key]))

    def choose_config_path(self, save=False):
        title = "Save configuration" if save else "Load configuration"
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

    def on_load(self, _button):
        selected = self.choose_config_path()
        if not selected:
            return
        try:
            with open(selected, encoding="utf-8") as config_file:
                values = json.load(config_file)
            if not isinstance(values, dict):
                raise ValueError("Configuration must be a JSON object.")
            self.apply_config(values)
            self.saved_path = selected
            self.status.set_text(f"Loaded {selected}")
        except (OSError, json.JSONDecodeError, ValueError, TypeError) as error:
            self.show_error(f"Could not load configuration: {error}")

    def save_to_path(self, path):
        try:
            with open(path, "w", encoding="utf-8") as config_file:
                json.dump(self.collect_config(), config_file, indent=2)
                config_file.write("\n")
            self.saved_path = path
            self.status.set_text(f"Saved {path}")
        except OSError as error:
            self.show_error(f"Could not save configuration: {error}")

    def on_save(self, _button):
        path = self.saved_path or self.choose_config_path(save=True)
        if path:
            self.save_to_path(path)

    def on_save_as(self, _button):
        path = self.choose_config_path(save=True)
        if path:
            self.save_to_path(path)

    def on_generate(self, _button):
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
        threading.Thread(target=self.read_process_output, args=(self.process,), daemon=True).start()
        GLib.timeout_add(200, self.poll_process)

    def read_process_output(self, process):
        if process.stdout is not None:
            for line in process.stdout:
                GLib.idle_add(self.append_log, line)
            process.stdout.close()

    def append_log(self, line):
        end = self.log_buffer.get_end_iter()
        self.log_buffer.insert(end, line)
        self.log_buffer.move_mark(self.log_end_mark, self.log_buffer.get_end_iter())
        self.schedule_log_scroll()
        return False

    def schedule_log_scroll(self):
        if not self.log_scroll_pending:
            self.log_scroll_pending = True
            GLib.idle_add(self.scroll_log_to_end)

    def scroll_log_to_end(self):
        self.log_scroll_pending = False
        self.log_view.scroll_to_mark(self.log_end_mark, 0.0, True, 0.0, 1.0)
        adjustment = self.log_scroll.get_vadjustment()
        adjustment.set_value(adjustment.get_upper() - adjustment.get_page_size())
        return False

    def poll_process(self):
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
        if self.process_config:
            try:
                os.unlink(self.process_config)
            except FileNotFoundError:
                pass
            self.process_config = None

    def on_stop(self, _button):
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
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        return GLib.SOURCE_REMOVE

    def on_delete(self, _window, _event):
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
        dialog = Gtk.MessageDialog(
            transient_for=self,
            modal=True,
            message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.CLOSE,
            text=message,
        )
        dialog.run()
        dialog.destroy()


def main():
    if not GENERATOR.is_file():
        print(f"Generator not found: {GENERATOR}", file=sys.stderr)
        return 1
    window = WaveformWindow()
    window.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
