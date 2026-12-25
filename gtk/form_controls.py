from gi.repository import Gtk

import color_controls
import config_state
from color_controls import LABEL_WIDTH


class FormControls:
    """Create and register the waveform form's GTK controls."""

    def build_form(self):
        """Create the configuration grid, register its controls, and wire signals.

        Args:
            None.

        Returns:
            Gtk.Grid: The completed form grid.
        """
        form = Gtk.Grid(column_spacing=10, row_spacing=8)
        self.form = form

        self.add_path_row(form, 0, "Input", "input", Gtk.FileChooserAction.OPEN)
        self.add_path_row(form, 1, "Output", "output", Gtk.FileChooserAction.SAVE)

        self.add_grid_spin(
            form, 2, "Start time (s)", "start_time", 0, 999999999, 0, 0.1
        )
        self.add_grid_spin(
            form, 3, "End time (0 = input end)", "end_time", 0, 999999999, 0, 0.1
        )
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
        for label, key in config_state.COLOR_KEYS:
            row = color_controls.ColorRow(label, config_state.DEFAULTS[key])
            if key in ("marker_color", "axis_color"):
                row.box.set_no_show_all(True)
            self.color_rows[key] = row
            color_box.pack_start(row.box, False, False, 0)
        form.attach(color_box, 0, 7, 3, 1)

        switches = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.add_switch(switches, "Show time axis", "show_time_axis", False)
        self.add_switch(switches, "Split channel", "split_channel", False)
        self.add_switch(switches, "Quiet", "quiet", True)
        form.attach(switches, 0, 8, 3, 1)
        self.controls["output"].connect("changed", self.on_output_changed)
        self.controls["show_time_axis"].connect("notify::active", self.on_axis_toggled)
        self.update_conditional_color_rows()
        return form

    def add_path_row(self, grid, row, label, key, action):
        """Add a labeled path entry and file chooser to the form grid.

        Args:
            grid: Grid receiving the row widgets.
            row: Grid row index.
            label: User-visible field label.
            key: Configuration key associated with the entry.
            action: GTK file chooser action for the Browse button.

        Returns:
            None.
        """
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

    def add_grid_spin(self, grid, row, label, key, lower, upper, initial, step):
        """Add a labeled numeric spinner spanning the remaining grid columns.

        Args:
            grid: Grid receiving the widgets.
            row: Grid row index.
            label: User-visible field label.
            key: Configuration key associated with the spinner.
            lower: Minimum permitted value.
            upper: Maximum permitted value.
            initial: Initial spinner value.
            step: Increment used by the spinner.

        Returns:
            None.
        """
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
        """Add a labeled switch and store it by configuration key.

        Args:
            box: Container receiving the switch row.
            label: User-visible switch label.
            key: Configuration key associated with the switch.
            initial: Initial active state.

        Returns:
            None.
        """
        control = Gtk.Switch()
        control.set_active(initial)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        label_widget = Gtk.Label(label=label, xalign=0)
        label_widget.set_size_request(LABEL_WIDTH, -1)
        row.pack_start(label_widget, False, False, 0)
        row.pack_start(control, False, False, 0)
        box.pack_start(row, False, False, 0)
        self.controls[key] = control
