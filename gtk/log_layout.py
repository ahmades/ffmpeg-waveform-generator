from gi.repository import Gdk, GLib, Gtk

from widget_helpers import show_conditional_widget


class LogLayout:
    """Manage log-pane placement, splitter state, and window sizing."""

    def build_log_pane(self):
        """Create the shared log buffer, view, scroller, and split pane.

        Args:
            None.

        Returns:
            None.
        """
        self.log_buffer = Gtk.TextBuffer()
        self.log_end_mark = self.log_buffer.create_mark(
            "log-end", self.log_buffer.get_end_iter(), True
        )
        self.log_scroll_pending = False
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

    def on_key_press(self, _window, event):
        """Handle log-layout shortcuts and the window's keyboard commands.

        Args:
            _window: Window receiving the key event.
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
            int: GLib source result removing this timeout callback.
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

    def on_show_log_toggled(self, control, _property):
        """Refresh log-pane visibility when the Show log switch changes.

        Args:
            control: Show log switch whose state changed.
            _property: Name of the changed GObject property.

        Returns:
            None.
        """
        self.transition_log_layout(self.log_position)
        if control.get_active():
            show_conditional_widget(self.log_scroll)
            self.schedule_log_scroll()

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
            show_conditional_widget(self.log_scroll)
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
