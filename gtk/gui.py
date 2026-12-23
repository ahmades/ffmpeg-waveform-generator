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
    """Return a GTK color when the FFmpeg value has an unambiguous preview.

    Args:
        value: FFmpeg color text to parse.

    Returns:
        Gdk.RGBA | None: Parsed color, or None when it cannot be previewed.
    """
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
    """Convert a GTK RGBA color to a hexadecimal string.

    Args:
        color: GTK color to encode.

    Returns:
        str: Hexadecimal RGB or RGBA color text.
    """
    red, green, blue, alpha = (
        round(max(0, min(1, channel)) * 255)
        for channel in (color.red, color.green, color.blue, color.alpha)
    )
    if alpha == 255:
        return f"#{red:02x}{green:02x}{blue:02x}"
    return f"#{red:02x}{green:02x}{blue:02x}{alpha:02x}"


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


class ColorRow:
    """Pair a color text entry with a synchronized GTK color picker."""

    def __init__(self, label, value):
        """Create the labeled entry and alpha-aware color picker.

        Args:
            label: Text shown beside the color controls.
            value: Initial FFmpeg color value.

        Returns:
            None.
        """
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
        """Refresh the picker preview after the text value changes.

        Args:
            _entry: GTK entry that emitted the changed signal.

        Returns:
            None.
        """
        self.sync_picker()

    def sync_picker(self):
        """Update picker state and preview from the current color text.

        Args:
            None.

        Returns:
            None.
        """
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
        """Write the selected picker color to the text entry.

        Args:
            _picker: GTK color picker that emitted the color-set signal.

        Returns:
            None.
        """
        if not self.syncing:
            self.entry.set_text(color_to_hex(self.picker.get_rgba()))


class WaveformWindow(Gtk.Window):
    """Configure waveform generation and manage its GTK controls and log."""

    def __init__(self):
        """Build the application window, controls, menus, and log pane.

        Args:
            None.

        Returns:
            None.
        """
        super().__init__(title=TITLE)
        self.set_border_width(0)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.process = None
        self.process_config = None
        self.generation_button_states = None
        self.saved_path = None
        self.close_when_finished = False
        self.undo_history = []
        self.redo_history = []
        self.history_state = None
        self.history_timeout = 0
        self.applying_config = False
        self.log_position = "bottom"
        self.log_chord_source = 0
        self.log_resize_source = 0
        self.compact_size = None
        self.log_buffer = Gtk.TextBuffer()
        self.log_end_mark = self.log_buffer.create_mark(
            "log-end", self.log_buffer.get_end_iter(), True
        )
        self.log_scroll_pending = False
        self.controls = {}
        self.color_rows = {}

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        outer.set_margin_top(12)
        outer.set_margin_start(12)
        outer.set_margin_end(12)
        self.add(outer)
        self.accel_group = Gtk.AccelGroup()
        self.add_accel_group(self.accel_group)
        self.build_menus(outer)
        self.main_area = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.main_area.set_vexpand(True)
        outer.pack_start(self.main_area, True, True, 0)
        form = Gtk.Grid(column_spacing=10, row_spacing=8)
        self.form = form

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
        form.attach(switches, 0, 8, 3, 1)
        self.controls["output"].connect("changed", self.on_output_changed)
        self.controls["show_time_axis"].connect("notify::active", self.on_axis_toggled)
        self.update_conditional_color_rows()

        buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.buttons = buttons
        self.controls_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.controls_spacer = Gtk.Box()
        self.actions_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.add_button(buttons, "Open configuration", self.on_open_configuration)
        self.add_button(buttons, "Save", self.on_save)
        self.add_button(buttons, "Save As", self.on_save_as)
        self.generate_button = self.add_button(buttons, "Generate", self.on_generate)
        self.view_output_button = self.add_button(buttons, "View output", self.on_view_output)
        self.view_output_button.set_sensitive(False)
        self.stop_button = self.add_button(buttons, "Stop", self.on_stop)
        self.stop_button.set_sensitive(False)

        self.status = Gtk.Label(label="Ready", xalign=0)
        self.status.get_style_context().add_class("status-message")
        self.status_css_provider = Gtk.CssProvider()
        self.status_css_provider.load_from_data(
            b".status-message { font: 9pt Sans; }"
        )
        Gtk.StyleContext.add_provider(
            self.status.get_style_context(),
            self.status_css_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )
        self.status.set_margin_bottom(12)
        self.buttons.set_halign(Gtk.Align.START)
        self.buttons.set_hexpand(False)
        self.actions_panel.pack_start(self.buttons, False, False, 0)
        self.actions_panel.pack_start(self.status, False, False, 0)
        log_scroll = Gtk.ScrolledWindow()
        log_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        log_scroll.set_shadow_type(Gtk.ShadowType.IN)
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
        self.log_scroll.set_hexpand(True)
        self.log_paned = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL)
        self.log_paned.set_wide_handle(True)
        self.log_paned.set_hexpand(True)
        self.log_paned.set_vexpand(True)
        self.log_paned.connect("notify::position", self.on_log_pane_position_changed)
        self.log_pane_positions = {"bottom": 450, "right": 620}
        self.show_log_switch.set_active(True)
        self.connect_config_history()
        self.history_state = self.collect_config()
        self.update_undo_redo_items()

        self.connect("delete-event", self.on_delete)
        self.connect("destroy", self.on_destroy)
        self.connect_key_handlers(self)
        self.menu_items["stop"].set_sensitive(False)
        self.update_view_output_button()

    def connect_key_handlers(self, widget):
        """Attach the window's keyboard handler throughout a widget subtree.

        Args:
            widget: Root widget whose descendants receive the handler.

        Returns:
            None.
        """
        widget.connect("key-press-event", self.on_key_press)
        if isinstance(widget, Gtk.Container):
            for child in widget.get_children():
                self.connect_key_handlers(child)

    def build_menus(self, outer):
        """Create the application menus and register their actions.

        Args:
            outer: Container that receives the menu bar.

        Returns:
            None.
        """
        menu_bar = Gtk.MenuBar()
        outer.pack_start(menu_bar, False, False, 0)
        self.menu_items = {}

        file_menu = Gtk.Menu()
        file_root = Gtk.MenuItem.new_with_label("File")
        file_root.set_submenu(file_menu)
        menu_bar.append(file_root)
        self.add_menu_item(
            file_menu, "open_configuration", "Open configuration",
            self.on_open_configuration, "<Control>o"
        )
        self.add_menu_item(file_menu, "save", "Save", self.on_save, "<Control>s")
        self.add_menu_item(
            file_menu, "save_as", "Save As", self.on_save_as, "<Control><Shift>s"
        )
        file_menu.append(Gtk.SeparatorMenuItem())
        self.add_menu_item(file_menu, "exit", "Exit", self.on_exit, "<Control>q")

        edit_menu = Gtk.Menu()
        edit_root = Gtk.MenuItem.new_with_label("Edit")
        edit_root.set_submenu(edit_menu)
        menu_bar.append(edit_root)
        self.add_menu_item(edit_menu, "undo", "Undo", self.on_undo, "<Control>z")
        self.add_menu_item(edit_menu, "redo", "Redo", self.on_redo, "<Control>y")

        view_menu = Gtk.Menu()
        view_root = Gtk.MenuItem.new_with_label("View")
        view_root.set_submenu(view_menu)
        menu_bar.append(view_root)
        self.show_log_item = Gtk.MenuItem()
        show_log_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
        log_accel_label = Gtk.AccelLabel(label="Show log")
        log_accel_label.set_accel(Gdk.KEY_l, Gdk.ModifierType.CONTROL_MASK)
        log_accel_label.set_accel_widget(self.show_log_item)
        log_accel_label.set_xalign(0)
        log_accel_label.set_hexpand(True)
        show_log_box.pack_start(log_accel_label, True, True, 0)
        self.show_log_switch = Gtk.Switch()
        self.show_log_switch.set_valign(Gtk.Align.CENTER)
        self.show_log_switch.set_can_focus(False)
        show_log_box.pack_end(self.show_log_switch, False, False, 0)
        self.show_log_item.add(show_log_box)
        self.show_log_item.connect("activate", self.on_show_log_item_activate)
        self.show_log_switch.connect("notify::active", self.on_show_log_toggled)
        self.show_log_switch.connect("button-press-event", self.on_show_log_switch_press)
        self.show_log_switch.connect("button-release-event", self.on_show_log_switch_release)
        view_menu.append(self.show_log_item)
        self.menu_items["show_log"] = self.show_log_item

        location_root = Gtk.MenuItem.new_with_label("Log window location")
        location_menu = Gtk.Menu()
        location_root.set_submenu(location_menu)
        view_menu.append(location_root)
        right_item = Gtk.RadioMenuItem.new_with_label(None, "Right (Ctrl+L, R)")
        bottom_item = Gtk.RadioMenuItem.new_with_label(
            right_item.get_group(), "Bottom (Ctrl+L, B)"
        )
        self.log_position_items = {"right": right_item, "bottom": bottom_item}
        bottom_item.set_active(True)
        right_item.connect("toggled", self.on_log_position_toggled, "right")
        bottom_item.connect("toggled", self.on_log_position_toggled, "bottom")
        location_menu.append(right_item)
        location_menu.append(bottom_item)

        run_menu = Gtk.Menu()
        run_root = Gtk.MenuItem.new_with_label("Run")
        run_root.set_submenu(run_menu)
        menu_bar.append(run_root)
        self.add_menu_item(run_menu, "generate", "Generate", self.on_generate, "<Control>g")
        self.add_menu_item(
            run_menu, "view_output", "View output", self.on_view_output,
            "<Control><Shift>o"
        )
        run_menu.append(Gtk.SeparatorMenuItem())
        self.add_menu_item(run_menu, "stop", "Stop", self.on_stop, "<Control>period")

    def add_menu_item(self, menu, key, label, callback, accelerator=None):
        """Create, connect, and register a menu item with an optional shortcut.

        Args:
            menu: Menu that receives the item.
            key: Internal name used to retrieve the item.
            label: User-visible item label.
            callback: Handler invoked when the item is activated.
            accelerator: Optional GTK accelerator string.

        Returns:
            Gtk.MenuItem: The created menu item.
        """
        item = Gtk.MenuItem.new_with_label(label)
        item.connect("activate", callback)
        if accelerator:
            keyval, modifiers = Gtk.accelerator_parse(accelerator)
            item.add_accelerator(
                "activate", self.accel_group, keyval, modifiers, Gtk.AccelFlags.VISIBLE
            )
        menu.append(item)
        self.menu_items[key] = item
        return item

    def set_log_position(self, position, log_visible=None):
        """Rebuild the main area for the selected log location and visibility.

        Args:
            position: Log placement, either "bottom" or "right".
            log_visible: Whether to attach the log pane; defaults to the switch.

        Returns:
            None.
        """
        if hasattr(self, "log_paned") and self.log_paned.get_child1() is not None:
            old_position = self.log_paned.get_position()
            if old_position > 0:
                self.log_pane_positions[self.log_position] = old_position
        self.log_position = position
        for child in self.main_area.get_children():
            self.main_area.remove(child)
        for child in self.controls_panel.get_children():
            self.controls_panel.remove(child)
        for child in (self.log_paned.get_child1(), self.log_paned.get_child2()):
            if child is not None:
                self.log_paned.remove(child)

        if log_visible is None:
            log_visible = self.show_log_switch.get_active()
        self.log_scroll.set_margin_bottom(6)
        if position == "right":
            self.log_scroll.set_size_request(320, -1)
            self.controls_panel.pack_start(self.form, False, False, 0)
            self.controls_panel.pack_start(self.controls_spacer, True, True, 0)
            self.controls_panel.pack_start(self.actions_panel, False, False, 0)
            self.main_area.set_orientation(Gtk.Orientation.HORIZONTAL)
            if log_visible:
                self.log_paned.set_orientation(Gtk.Orientation.HORIZONTAL)
                self.log_paned.pack1(self.controls_panel, resize=False, shrink=False)
                self.log_paned.pack2(self.log_scroll, resize=True, shrink=True)
                self.main_area.pack_start(self.log_paned, True, True, 0)
            else:
                self.main_area.pack_start(self.controls_panel, False, False, 0)
        else:
            self.log_scroll.set_size_request(-1, 180)
            self.main_area.set_orientation(Gtk.Orientation.VERTICAL)
            if log_visible:
                self.log_paned.set_orientation(Gtk.Orientation.VERTICAL)
                self.log_paned.pack1(self.form, resize=False, shrink=False)
                self.log_paned.pack2(self.log_scroll, resize=True, shrink=True)
                self.main_area.pack_start(self.log_paned, True, True, 0)
                self.main_area.pack_start(self.actions_panel, False, False, 0)
            else:
                self.controls_panel.pack_start(self.form, False, False, 0)
                self.controls_panel.pack_start(self.actions_panel, False, False, 0)
                self.main_area.pack_start(self.controls_panel, False, False, 0)
        if log_visible:
            self.log_paned.set_position(self.log_pane_positions[position])
        self.main_area.show_all()
        if log_visible:
            self.show_conditional_widget(self.log_scroll)
        else:
            self.log_scroll.hide()

    def on_log_pane_position_changed(self, paned, _property):
        """Remember the current splitter position for the active layout.

        Args:
            paned: GTK pane whose divider moved.
            _property: Name of the changed GObject property.

        Returns:
            None.
        """
        position = paned.get_position()
        if position > 0:
            self.log_pane_positions[self.log_position] = position

    def on_log_position_toggled(self, item, position):
        """Apply a newly selected log location.

        Args:
            item: Radio menu item that changed state.
            position: Selected placement, either "bottom" or "right".

        Returns:
            None.
        """
        if item.get_active():
            self.transition_log_layout(position)

    def transition_log_layout(self, position):
        """Resize through compact controls before applying the selected layout.

        Args:
            position: Log placement, either "bottom" or "right".

        Returns:
            int: GLib source result removing this idle callback.
        """
        if self.log_resize_source:
            GLib.source_remove(self.log_resize_source)
            self.log_resize_source = 0

        log_visible = self.show_log_switch.get_active()
        self.set_log_position(position, log_visible=False)
        self.resize_compact()
        if log_visible and self.get_realized():
            self.log_resize_source = GLib.timeout_add(
                75, self.finish_log_layout_transition, position
            )
        return GLib.SOURCE_REMOVE

    def finish_log_layout_transition(self, position):
        """Attach the log pane and resize for the selected layout.

        Args:
            position: Log placement requested by the pending transition.

        Returns:
            int: GLib source result returned by the resize callback.
        """
        self.log_resize_source = 0
        if not self.show_log_switch.get_active() or position != self.log_position:
            return GLib.SOURCE_REMOVE
        self.set_log_position(position, log_visible=True)
        return self.resize_for_log_position()

    def resize_compact(self):
        """Resize the window to the natural size of its content.

        Args:
            None.

        Returns:
            int: GLib source result removing this idle callback.
        """
        if not self.get_realized():
            return GLib.SOURCE_REMOVE
        _minimum, natural = self.get_child().get_preferred_size()
        self.compact_size = (natural.width, natural.height)
        self.resize(natural.width, natural.height)
        return GLib.SOURCE_REMOVE

    def resize_for_log_position(self):
        """Expand the compact window along the selected log pane's axis.

        Args:
            None.

        Returns:
            int: GLib source result removing this idle callback.
        """
        if not self.get_realized():
            return GLib.SOURCE_REMOVE
        if self.compact_size is None:
            self.resize_compact()
        compact_width, compact_height = self.compact_size
        if self.log_position == "right":
            self.resize(compact_width + 320, compact_height)
        else:
            self.resize(compact_width, compact_height + 180)
        return GLib.SOURCE_REMOVE

    def on_key_press(self, _window, event):
        """Handle log-layout shortcuts and the window's keyboard commands.

        Args:
            _window: GTK window that received the key event.
            event: Keyboard event to interpret.

        Returns:
            bool: Whether the event was consumed.
        """
        keyval = Gdk.keyval_to_lower(event.keyval)
        modifiers = event.state & Gtk.accelerator_get_default_mod_mask()
        if self.log_chord_source:
            if modifiers in (0, Gdk.ModifierType.SHIFT_MASK) and keyval in (
                Gdk.KEY_b,
                Gdk.KEY_r,
            ):
                GLib.source_remove(self.log_chord_source)
                self.log_chord_source = 0
                position = "bottom" if keyval == Gdk.KEY_b else "right"
                self.log_position_items[position].set_active(True)
                return True
            GLib.source_remove(self.log_chord_source)
            self.log_chord_source = 0
            self.show_log_switch.set_active(not self.show_log_switch.get_active())

        if modifiers == Gdk.ModifierType.CONTROL_MASK and keyval == Gdk.KEY_l:
            self.log_chord_source = GLib.timeout_add(700, self.finish_log_chord)
            return True
        return False

    def finish_log_chord(self):
        """Toggle log visibility when a log shortcut chord expires.

        Args:
            None.

        Returns:
            int: GLib source result removing the timeout callback.
        """
        self.log_chord_source = 0
        self.show_log_switch.set_active(not self.show_log_switch.get_active())
        return GLib.SOURCE_REMOVE

    def on_show_log_item_activate(self, _item):
        """Toggle log visibility from the View menu.

        Args:
            _item: Activated menu item.

        Returns:
            None.
        """
        self.show_log_switch.set_active(not self.show_log_switch.get_active())

    def on_show_log_switch_press(self, _switch, event):
        """Handle a primary-button press on the Show log switch.

        Args:
            _switch: GTK switch that received the event.
            event: Mouse button event.

        Returns:
            bool: Whether the press was handled.
        """
        if event.button == 1:
            self.show_log_switch.set_active(not self.show_log_switch.get_active())
            return True
        return False

    @staticmethod
    def on_show_log_switch_release(_switch, event):
        """Consume the primary-button release handled by the switch callback.

        Args:
            _switch: GTK switch that received the event.
            event: Mouse button event.

        Returns:
            bool: Whether the primary-button release should be consumed.
        """
        return event.button == 1

    def on_exit(self, _item):
        """Close the application window from the File menu.

        Args:
            _item: Activated File menu item.

        Returns:
            None.
        """
        self.close()

    @staticmethod
    def on_destroy(_window):
        """Quit the GTK main loop after the window is destroyed.

        Args:
            _window: GTK window being destroyed.

        Returns:
            None.
        """
        if Gtk.main_level() > 0:
            Gtk.main_quit()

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

    def add_labeled_spin(self, box, label, key, lower, upper, initial, step):
        """Add a labeled numeric spinner to a horizontal box.

        Args:
            box: Container receiving the label and spinner.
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
        box.pack_start(Gtk.Label(label=label, xalign=0), False, False, 0)
        box.pack_start(control, True, True, 0)
        self.controls[key] = control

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

    def update_conditional_color_rows(self):
        """Show marker and axis color fields only when their options apply.

        Args:
            None.

        Returns:
            None.
        """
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
        """Reveal a conditional widget while preserving its no-show-all setting.

        Args:
            widget: Conditional GTK widget to reveal.

        Returns:
            None.
        """
        widget.set_no_show_all(False)
        widget.show_all()
        widget.set_no_show_all(True)

    def on_output_changed(self, _entry):
        """Refresh conditional colors and output availability after edits.

        Args:
            _entry: Output entry that emitted the changed signal.

        Returns:
            None.
        """
        self.update_conditional_color_rows()
        self.update_view_output_button()

    def on_axis_toggled(self, _control, _property):
        """Refresh axis-color visibility when the time-axis option changes.

        Args:
            _control: Switch whose active state changed.
            _property: Name of the changed GObject property.

        Returns:
            None.
        """
        self.update_conditional_color_rows()

    def connect_config_history(self):
        """Connect editable controls to the configuration history tracker.

        Args:
            None.

        Returns:
            None.
        """
        for control in self.controls.values():
            if isinstance(control, Gtk.Entry):
                control.connect("changed", self.on_config_changed)
            elif isinstance(control, Gtk.SpinButton):
                control.connect("value-changed", self.on_config_changed)
            elif isinstance(control, Gtk.ComboBox):
                control.connect("changed", self.on_config_changed)
            elif isinstance(control, Gtk.Switch):
                control.connect("notify::active", self.on_config_changed)
        for row in self.color_rows.values():
            row.entry.connect("changed", self.on_config_changed)

    def on_config_changed(self, *_args):
        """Schedule a history commit after a configuration control changes.

        Args:
            *_args: GTK signal arguments, which are not used.

        Returns:
            None.
        """
        if self.applying_config or self.history_state is None:
            return
        self.menu_items["undo"].set_sensitive(self.process is None)
        self.menu_items["redo"].set_sensitive(False)
        if self.history_timeout:
            GLib.source_remove(self.history_timeout)
        self.history_timeout = GLib.timeout_add(450, self.commit_history_change)

    def commit_history_change(self):
        """Store the current configuration as one undoable history entry.

        Args:
            None.

        Returns:
            int: GLib source result removing the timeout callback.
        """
        self.history_timeout = 0
        if self.applying_config or self.history_state is None:
            return GLib.SOURCE_REMOVE
        current = self.collect_config()
        if current != self.history_state:
            self.undo_history.append(self.history_state)
            if len(self.undo_history) > 100:
                del self.undo_history[0]
            self.redo_history.clear()
            self.history_state = current
        self.update_undo_redo_items()
        return GLib.SOURCE_REMOVE

    def flush_history_change(self):
        """Commit a pending configuration edit immediately.

        Args:
            None.

        Returns:
            None.
        """
        if self.history_timeout:
            GLib.source_remove(self.history_timeout)
            self.history_timeout = 0
        self.commit_history_change()

    def update_undo_redo_items(self):
        """Enable or disable undo and redo menu items for the current state.

        Args:
            None.

        Returns:
            None.
        """
        if not hasattr(self, "menu_items"):
            return
        editable = self.process is None
        self.menu_items["undo"].set_sensitive(editable and bool(self.undo_history))
        self.menu_items["redo"].set_sensitive(editable and bool(self.redo_history))

    def on_undo(self, _item):
        """Restore the previous configuration and update redo history.

        Args:
            _item: Activated Undo menu item.

        Returns:
            None.
        """
        self.flush_history_change()
        if not self.undo_history:
            return
        self.redo_history.append(self.collect_config())
        previous = self.undo_history.pop()
        self.apply_config(previous, record_history=False)
        self.history_state = self.collect_config()
        self.update_undo_redo_items()

    def on_redo(self, _item):
        """Restore the next configuration and update undo history.

        Args:
            _item: Activated Redo menu item.

        Returns:
            None.
        """
        self.flush_history_change()
        if not self.redo_history:
            return
        self.undo_history.append(self.collect_config())
        following = self.redo_history.pop()
        self.apply_config(following, record_history=False)
        self.history_state = self.collect_config()
        self.update_undo_redo_items()

    def on_show_log_toggled(self, control, _property):
        """Rebuild and resize the selected layout after log visibility changes.

        Args:
            control: Show log switch whose state changed.
            _property: Name of the changed GObject property.

        Returns:
            None.
        """
        self.transition_log_layout(self.log_position)
        if control.get_active():
            self.show_conditional_widget(self.log_scroll)
            self.schedule_log_scroll()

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

    @staticmethod
    def iter_buttons(widget):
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
                yield from WaveformWindow.iter_buttons(child)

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

    @staticmethod
    def add_button(box, label, callback):
        """Create a connected button and append it to a horizontal box.

        Args:
            box: Container receiving the button.
            label: User-visible button text.
            callback: Handler invoked when the button is clicked.

        Returns:
            Gtk.Button: The created button.
        """
        button = Gtk.Button(label=label)
        button.connect("clicked", callback)
        box.pack_start(button, False, False, 0)
        return button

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

    def collect_config(self):
        """Return the current controls as a generator configuration dictionary.

        Args:
            None.

        Returns:
            dict: Current generator settings keyed by configuration name.
        """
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

    def apply_config(self, values, record_history=True):
        """Apply configuration values and optionally record them in history.

        Args:
            values: Configuration values to apply over the defaults.
            record_history: Whether to add the change to undo history.

        Returns:
            None.
        """
        if record_history and self.history_state is not None:
            self.flush_history_change()
        previous = self.history_state
        config = DEFAULTS.copy()
        config.update(values)
        self.applying_config = True
        try:
            self.controls["input"].set_text(str(config["input"] or ""))
            self.controls["output"].set_text(str(config["output"] or ""))
            self.controls["width"].set_value(float(config["width"] or 600))
            self.controls["height"].set_value(float(config["height"] or 200))
            scales = ("lin", "log", "sqrt", "cbrt")
            scale = config["amplitude_scale"]
            self.controls["amplitude_scale"].set_active(
                scales.index(scale) if scale in scales else 0
            )
            for _label, key in COLOR_KEYS:
                self.color_rows[key].entry.set_text(str(config[key]))
            self.controls["start_time"].set_value(float(config["start_time"] or 0))
            self.controls["end_time"].set_value(float(config["end_time"] or 0))
            for key in ("show_time_axis", "split_channel", "quiet"):
                self.controls[key].set_active(bool(config[key]))
        finally:
            self.applying_config = False
        current = self.collect_config()
        if self.history_state is not None:
            if record_history and current != previous:
                self.undo_history.append(previous)
                if len(self.undo_history) > 100:
                    del self.undo_history[0]
                self.redo_history.clear()
            self.history_state = current
            self.update_undo_redo_items()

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
            with open(selected, encoding="utf-8") as config_file:
                values = json.load(config_file)
            if not isinstance(values, dict):
                raise ValueError("Configuration must be a JSON object.")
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
            with open(path, "w", encoding="utf-8") as config_file:
                json.dump(self.collect_config(), config_file, indent=2)
                config_file.write("\n")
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
        threading.Thread(target=self.read_process_output, args=(self.process,), daemon=True).start()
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


def main():
    """Validate the generator, launch the GTK window, and run the event loop.

    Args:
        None.

    Returns:
        int: Zero on normal exit, or one when the generator is missing.
    """
    if not GENERATOR.is_file():
        print(f"Generator not found: {GENERATOR}", file=sys.stderr)
        return 1
    window = WaveformWindow()
    window.show_all()
    GLib.idle_add(window.transition_log_layout, window.log_position)
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
