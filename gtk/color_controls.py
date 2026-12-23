import re
import sys

try:
    import gi

    gi.require_version("Gdk", "3.0")
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gdk, Gtk
except (ImportError, ValueError) as error:
    print(
        "GTK frontend dependencies are missing. Install python3-gi and "
        "gir1.2-gtk-3.0 with your system package manager.",
        file=sys.stderr,
    )
    raise SystemExit(1) from error

from output_actions import is_video_output
from widget_helpers import show_conditional_widget

LABEL_WIDTH = 220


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


class ColorControls:
    """Manage visibility of color controls tied to output options."""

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
            show_conditional_widget(self.color_rows["marker_color"].box)
        else:
            self.color_rows["marker_color"].box.hide()
        if self.controls["show_time_axis"].get_active():
            show_conditional_widget(self.color_rows["axis_color"].box)
        else:
            self.color_rows["axis_color"].box.hide()

    def on_axis_toggled(self, _control, _property):
        """Refresh axis-color visibility when the time-axis option changes.

        Args:
            _control: Switch whose active state changed.
            _property: Name of the changed GObject property.

        Returns:
            None.
        """
        self.update_conditional_color_rows()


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
            self.picker.set_tooltip_text(
                "No picker preview for this FFmpeg color value"
            )

    def on_color_set(self, _picker):
        """Write the selected picker color to the text entry.

        Args:
            _picker: GTK color picker that emitted the color-set signal.

        Returns:
            None.
        """
        if not self.syncing:
            self.entry.set_text(color_to_hex(self.picker.get_rgba()))
