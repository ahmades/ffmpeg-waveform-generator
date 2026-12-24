import unittest
from contextlib import redirect_stderr
from io import StringIO
from types import SimpleNamespace
from unittest.mock import Mock, patch

from gtk.gui import Gtk, WaveformWindow, main

GTK_AVAILABLE, _GTK_ARGUMENTS = Gtk.init_check([])


@unittest.skipUnless(GTK_AVAILABLE, "GTK display is unavailable")
class WindowLayoutTests(unittest.TestCase):
    def setUp(self):
        self.window = WaveformWindow()
        self.addCleanup(self.window.destroy)

    def test_initial_form_exposes_all_configuration_controls(self):
        self.assertEqual(
            set(self.window.controls),
            {
                "input",
                "output",
                "start_time",
                "end_time",
                "width",
                "height",
                "amplitude_scale",
                "show_time_axis",
                "split_channel",
                "quiet",
            },
        )
        self.assertEqual(
            set(self.window.color_rows),
            {"background_color", "waveform_color", "marker_color", "axis_color"},
        )
        self.assertEqual(
            [
                self.window.controls["amplitude_scale"].get_model()[index][0]
                for index in range(4)
            ],
            ["lin", "log", "sqrt", "cbrt"],
        )

    def test_log_pane_shares_buffer_and_starts_hidden(self):
        self.assertIsInstance(self.window.log_buffer, Gtk.TextBuffer)
        self.assertIs(self.window.log_view.get_buffer(), self.window.log_buffer)
        self.assertTrue(self.window.log_scroll.get_no_show_all())
        self.assertIsInstance(self.window.log_paned, Gtk.Paned)

    def test_action_panel_has_expected_initial_state(self):
        self.assertEqual(
            [button.get_label() for button in self.window.buttons.get_children()],
            [
                "Open configuration",
                "Save",
                "Save As",
                "Generate",
                "View output",
                "Stop",
            ],
        )
        self.assertEqual(self.window.status.get_text(), "Ready")
        self.assertTrue(
            self.window.status.get_style_context().has_class("status-message")
        )
        self.assertFalse(self.window.view_output_button.get_sensitive())
        self.assertFalse(self.window.stop_button.get_sensitive())

    def test_form_widget_builders_register_and_pack_controls(self):
        grid = Gtk.Grid()
        self.window.add_path_row(
            grid, 0, "Test path", "test_path", Gtk.FileChooserAction.OPEN
        )
        self.assertIsInstance(self.window.controls["test_path"], Gtk.Entry)
        self.assertEqual(grid.get_child_at(2, 0).get_label(), "Browse...")

        self.window.add_grid_spin(
            grid, 1, "Test number", "test_number", 0, 10, 2.5, 0.5
        )
        self.assertIsInstance(self.window.controls["test_number"], Gtk.SpinButton)
        self.assertEqual(self.window.controls["test_number"].get_value(), 2.5)

        switch_box = Gtk.Box()
        self.window.add_switch(switch_box, "Test switch", "test_switch", True)
        self.assertIsInstance(self.window.controls["test_switch"], Gtk.Switch)
        self.assertTrue(self.window.controls["test_switch"].get_active())
        self.assertEqual(len(switch_box.get_children()), 1)

        button_box = Gtk.Box()
        button = self.window.add_button(button_box, "Test button", lambda *_args: None)
        self.assertIsInstance(button, Gtk.Button)
        self.assertEqual(button_box.get_children(), [button])

    def test_builds_registered_application_menus(self):
        self.assertEqual(
            set(self.window.menu_items),
            {
                "open_configuration",
                "save",
                "save_as",
                "exit",
                "undo",
                "redo",
                "show_log",
                "generate",
                "view_output",
                "stop",
            },
        )
        self.assertEqual(
            {
                key: item.get_label()
                for key, item in self.window.log_position_items.items()
            },
            {"right": "Right (Ctrl+L, R)", "bottom": "Bottom (Ctrl+L, B)"},
        )

    def test_bottom_layout_places_log_between_form_and_actions(self):
        self.window.set_log_position("bottom", log_visible=True)

        self.assertEqual(
            self.window.main_area.get_orientation(), Gtk.Orientation.VERTICAL
        )
        self.assertEqual(
            self.window.log_paned.get_orientation(), Gtk.Orientation.VERTICAL
        )
        self.assertIs(self.window.log_paned.get_child1(), self.window.form)
        self.assertIs(self.window.log_paned.get_child2(), self.window.log_scroll)
        self.assertEqual(
            self.window.main_area.get_children(),
            [self.window.log_paned, self.window.actions_panel],
        )

    def test_right_layout_places_controls_beside_log(self):
        self.window.set_log_position("right", log_visible=True)

        self.assertEqual(
            self.window.main_area.get_orientation(), Gtk.Orientation.HORIZONTAL
        )
        self.assertEqual(
            self.window.log_paned.get_orientation(), Gtk.Orientation.HORIZONTAL
        )
        self.assertIs(self.window.log_paned.get_child1(), self.window.controls_panel)
        self.assertIs(self.window.log_paned.get_child2(), self.window.log_scroll)
        self.assertEqual(
            self.window.controls_panel.get_children(),
            [self.window.form, self.window.controls_spacer, self.window.actions_panel],
        )

    def test_hidden_log_detaches_pane_and_keeps_actions_in_controls(self):
        self.window.set_log_position("right", log_visible=False)

        self.assertEqual(
            self.window.main_area.get_children(), [self.window.controls_panel]
        )
        self.assertIsNone(self.window.log_paned.get_child1())
        self.assertIsNone(self.window.log_paned.get_child2())
        self.assertEqual(
            self.window.controls_panel.get_children(),
            [self.window.form, self.window.controls_spacer, self.window.actions_panel],
        )


class MenuCallbackTests(unittest.TestCase):
    def test_exit_callback_closes_window(self):
        calls = []
        window = SimpleNamespace(close=lambda: calls.append("close"))

        WaveformWindow.on_exit(window, None)

        self.assertEqual(calls, ["close"])


class ApplicationLifecycleTests(unittest.TestCase):
    def test_main_reports_missing_generator_without_creating_window(self):
        generator = SimpleNamespace(is_file=lambda: False)
        stderr = StringIO()
        window_factory = Mock()

        with (
            patch("gtk.gui.GENERATOR", generator),
            patch("gtk.gui.WaveformWindow", window_factory),
            redirect_stderr(stderr),
        ):
            result = main()

        self.assertEqual(result, 1)
        self.assertIn("Generator not found:", stderr.getvalue())
        window_factory.assert_not_called()

    def test_main_shows_window_and_starts_gtk_loop(self):
        window = SimpleNamespace(
            log_position="right",
            show_all=Mock(),
            transition_log_layout=Mock(),
        )
        generator = SimpleNamespace(is_file=lambda: True)
        idle_add = Mock()

        with (
            patch("gtk.gui.GENERATOR", generator),
            patch("gtk.gui.WaveformWindow", return_value=window),
            patch("gtk.gui.GLib.idle_add", idle_add),
            patch("gtk.gui.Gtk.main") as main_loop,
        ):
            result = main()

        self.assertEqual(result, 0)
        window.show_all.assert_called_once_with()
        idle_add.assert_called_once_with(window.transition_log_layout, "right")
        main_loop.assert_called_once_with()

    def test_destroy_quits_running_gtk_loop(self):
        calls = []
        gtk_stub = SimpleNamespace(
            main_level=lambda: 1,
            main_quit=lambda: calls.append("quit"),
        )

        with patch("gtk.gui.Gtk", gtk_stub):
            WaveformWindow.on_destroy(None)

        self.assertEqual(calls, ["quit"])

    def test_destroy_does_not_quit_inactive_gtk_loop(self):
        calls = []
        gtk_stub = SimpleNamespace(
            main_level=lambda: 0,
            main_quit=lambda: calls.append("quit"),
        )

        with patch("gtk.gui.Gtk", gtk_stub):
            WaveformWindow.on_destroy(None)

        self.assertEqual(calls, [])


class LogToggleCallbackTests(unittest.TestCase):
    def make_window(self):
        calls = []
        log_scroll = object()
        window = SimpleNamespace(
            log_position="right",
            log_scroll=log_scroll,
            transition_log_layout=lambda position: calls.append(
                ("transition", position)
            ),
            schedule_log_scroll=lambda: calls.append(("scroll",)),
        )
        return window, log_scroll, calls

    def test_inactive_log_toggle_only_transitions_layout(self):
        window, _log_scroll, calls = self.make_window()
        control = SimpleNamespace(get_active=lambda: False)

        WaveformWindow.on_show_log_toggled(window, control, None)

        self.assertEqual(calls, [("transition", "right")])

    def test_active_log_toggle_reveals_and_scrolls_log(self):
        window, log_scroll, calls = self.make_window()
        control = SimpleNamespace(get_active=lambda: True)

        with patch(
            "log_layout.show_conditional_widget",
            lambda widget: calls.append(("show", widget)),
        ):
            WaveformWindow.on_show_log_toggled(window, control, None)

        self.assertEqual(
            calls,
            [("transition", "right"), ("show", log_scroll), ("scroll",)],
        )


class LogKeyboardTests(unittest.TestCase):
    def make_gtk_stubs(self):
        gdk_stub = SimpleNamespace(
            keyval_to_lower=lambda key: {76: 108, 66: 98, 82: 114}.get(key, key),
            ModifierType=SimpleNamespace(CONTROL_MASK=1, SHIFT_MASK=2),
            KEY_l=108,
            KEY_b=98,
            KEY_r=114,
        )
        gtk_stub = SimpleNamespace(accelerator_get_default_mod_mask=lambda: 255)
        return gdk_stub, gtk_stub

    def test_ctrl_l_starts_chord_timeout(self):
        gdk_stub, gtk_stub = self.make_gtk_stubs()
        window = SimpleNamespace(log_chord_source=0, finish_log_chord=lambda: None)
        event = SimpleNamespace(keyval=76, state=1)

        with (
            patch("log_layout.Gdk", gdk_stub),
            patch("log_layout.Gtk", gtk_stub),
            patch("log_layout.GLib.timeout_add", return_value=42) as timeout_add,
        ):
            handled = WaveformWindow.on_key_press(window, None, event)

        self.assertTrue(handled)
        self.assertEqual(window.log_chord_source, 42)
        timeout_add.assert_called_once_with(700, window.finish_log_chord)

    def test_chord_r_selects_right_and_cancels_timeout(self):
        gdk_stub, gtk_stub = self.make_gtk_stubs()
        right_item = SimpleNamespace(
            active=False, set_active=lambda value: setattr(right_item, "active", value)
        )
        bottom_item = SimpleNamespace(
            active=False, set_active=lambda value: setattr(bottom_item, "active", value)
        )
        window = SimpleNamespace(
            log_chord_source=17,
            log_position_items={"right": right_item, "bottom": bottom_item},
        )
        event = SimpleNamespace(keyval=82, state=0)

        with (
            patch("log_layout.Gdk", gdk_stub),
            patch("log_layout.Gtk", gtk_stub),
            patch("log_layout.GLib.source_remove") as source_remove,
        ):
            handled = WaveformWindow.on_key_press(window, None, event)

        self.assertTrue(handled)
        self.assertEqual(window.log_chord_source, 0)
        source_remove.assert_called_once_with(17)
        self.assertTrue(right_item.active)
        self.assertFalse(bottom_item.active)

    def test_unrecognized_chord_key_toggles_visibility(self):
        gdk_stub, gtk_stub = self.make_gtk_stubs()
        state = SimpleNamespace(active=False)
        switch = SimpleNamespace(
            get_active=lambda: state.active,
            set_active=lambda value: setattr(state, "active", value),
        )
        window = SimpleNamespace(log_chord_source=23, show_log_switch=switch)
        event = SimpleNamespace(keyval=120, state=0)

        with (
            patch("log_layout.Gdk", gdk_stub),
            patch("log_layout.Gtk", gtk_stub),
            patch("log_layout.GLib.source_remove") as source_remove,
        ):
            handled = WaveformWindow.on_key_press(window, None, event)

        self.assertFalse(handled)
        self.assertEqual(window.log_chord_source, 0)
        source_remove.assert_called_once_with(23)
        self.assertTrue(state.active)

    def test_switch_press_handles_only_primary_button(self):
        state = SimpleNamespace(active=False)
        switch = SimpleNamespace(
            get_active=lambda: state.active,
            set_active=lambda value: setattr(state, "active", value),
        )

        handled = WaveformWindow.on_show_log_switch_press(
            SimpleNamespace(show_log_switch=switch), switch, SimpleNamespace(button=1)
        )
        ignored = WaveformWindow.on_show_log_switch_press(
            SimpleNamespace(show_log_switch=switch), switch, SimpleNamespace(button=3)
        )

        self.assertTrue(handled)
        self.assertFalse(ignored)
        self.assertTrue(state.active)
        self.assertTrue(
            WaveformWindow.on_show_log_switch_release(switch, SimpleNamespace(button=1))
        )
        self.assertFalse(
            WaveformWindow.on_show_log_switch_release(switch, SimpleNamespace(button=3))
        )


class KeyWidgetStub:
    def __init__(self, children=()):
        self.children = list(children)
        self.connections = []

    def connect(self, signal, callback):
        self.connections.append((signal, callback))

    def get_children(self):
        return self.children


class KeyHandlerHarness:
    connect_key_handlers = WaveformWindow.connect_key_handlers

    def __init__(self, callback):
        self.on_key_press = callback


class KeyHandlerWiringTests(unittest.TestCase):
    def test_connects_key_handler_recursively(self):
        callback = object()
        child = KeyWidgetStub()
        root = KeyWidgetStub([child])
        window = KeyHandlerHarness(callback)

        with patch("log_layout.Gtk", SimpleNamespace(Container=KeyWidgetStub)):
            window.connect_key_handlers(root)

        self.assertEqual(root.connections, [("key-press-event", callback)])
        self.assertEqual(child.connections, [("key-press-event", callback)])


if __name__ == "__main__":
    unittest.main()
