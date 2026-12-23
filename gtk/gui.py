#!/usr/bin/env python3

import sys

try:
    import gi

    gi.require_version("Gdk", "3.0")
    gi.require_version("Gtk", "3.0")
    from gi.repository import GLib, Gtk
except (ImportError, ValueError) as error:
    print(
        "GTK frontend dependencies are missing. Install python3-gi and "
        "gir1.2-gtk-3.0 with your system package manager.",
        file=sys.stderr,
    )
    raise SystemExit(1) from error

import color_controls
import config_state
import dialog_actions
import output_actions
import path_actions
import process_actions
from action_layout import ActionLayout
from config_actions import ConfigurationActions
from config_history import ConfigurationHistory
from form_controls import FormControls
from log_layout import LogLayout
from menu_layout import MenuLayout
from output_actions import OutputActions
from process_actions import ProcessActions

TITLE = "FFmpeg waveform generator"
PROJECT_DIR = output_actions.PROJECT_DIR
GENERATOR = process_actions.GENERATOR
LABEL_WIDTH = color_controls.LABEL_WIDTH
DEFAULTS = config_state.DEFAULTS
COLOR_KEYS = config_state.COLOR_KEYS


class WaveformWindow(Gtk.Window, config_state.ConfigurationState):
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
        self.build_form()

        self.build_action_panel()
        self.build_log_pane()
        self.show_log_switch.set_active(True)
        self.connect_config_history()
        self.history_state = self.collect_config()
        self.update_undo_redo_items()

        self.connect("delete-event", self.on_delete)
        self.connect("destroy", self.on_destroy)
        self.connect_key_handlers(self)
        self.menu_items["stop"].set_sensitive(False)
        self.update_view_output_button()

    build_menus = MenuLayout.build_menus
    add_menu_item = MenuLayout.add_menu_item
    on_exit = MenuLayout.on_exit
    build_form = FormControls.build_form
    build_action_panel = ActionLayout.build_action_panel
    add_button = staticmethod(ActionLayout.add_button)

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

    add_path_row = FormControls.add_path_row
    add_grid_spin = FormControls.add_grid_spin
    add_switch = FormControls.add_switch

    on_delete = dialog_actions.DialogActions.on_delete
    show_error = dialog_actions.DialogActions.show_error

    on_config_changed = ConfigurationHistory.on_config_changed
    connect_config_history = ConfigurationHistory.connect_config_history
    commit_history_change = ConfigurationHistory.commit_history_change
    flush_history_change = ConfigurationHistory.flush_history_change
    update_undo_redo_items = ConfigurationHistory.update_undo_redo_items
    on_undo = ConfigurationHistory.on_undo
    on_redo = ConfigurationHistory.on_redo

    choose_config_path = ConfigurationActions.choose_config_path
    on_open_configuration = ConfigurationActions.on_open_configuration
    save_to_path = ConfigurationActions.save_to_path
    on_save = ConfigurationActions.on_save
    on_save_as = ConfigurationActions.on_save_as
    on_browse = path_actions.PathActions.on_browse

    set_log_position = LogLayout.set_log_position
    build_log_pane = LogLayout.build_log_pane
    connect_key_handlers = LogLayout.connect_key_handlers
    on_key_press = LogLayout.on_key_press
    finish_log_chord = LogLayout.finish_log_chord
    on_show_log_item_activate = LogLayout.on_show_log_item_activate
    on_show_log_switch_press = LogLayout.on_show_log_switch_press
    on_show_log_switch_release = staticmethod(LogLayout.on_show_log_switch_release)
    on_show_log_toggled = LogLayout.on_show_log_toggled
    on_log_pane_position_changed = LogLayout.on_log_pane_position_changed
    on_log_position_toggled = LogLayout.on_log_position_toggled
    transition_log_layout = LogLayout.transition_log_layout
    finish_log_layout_transition = LogLayout.finish_log_layout_transition
    resize_compact = LogLayout.resize_compact
    resize_for_log_position = LogLayout.resize_for_log_position

    output_file_path = OutputActions.output_file_path
    on_output_changed = OutputActions.on_output_changed
    update_view_output_button = OutputActions.update_view_output_button
    on_view_output = OutputActions.on_view_output

    on_generate = ProcessActions.on_generate
    iter_buttons = ProcessActions.iter_buttons
    set_generation_buttons = ProcessActions.set_generation_buttons
    read_process_output = ProcessActions.read_process_output
    append_log = ProcessActions.append_log
    schedule_log_scroll = ProcessActions.schedule_log_scroll
    scroll_log_to_end = ProcessActions.scroll_log_to_end
    poll_process = ProcessActions.poll_process
    remove_process_config = ProcessActions.remove_process_config
    on_stop = ProcessActions.on_stop
    force_stop = staticmethod(ProcessActions.force_stop)

    update_conditional_color_rows = (
        color_controls.ColorControls.update_conditional_color_rows
    )
    on_axis_toggled = color_controls.ColorControls.on_axis_toggled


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


parse_color = color_controls.parse_color
color_to_hex = color_controls.color_to_hex
is_video_output = output_actions.is_video_output
ColorRow = color_controls.ColorRow


if __name__ == "__main__":
    raise SystemExit(main())
