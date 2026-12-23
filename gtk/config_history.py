from gi.repository import GLib, Gtk


class ConfigurationHistory:
    """Manage configuration snapshots and undo/redo actions."""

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
            int: GLib source result removing this timeout callback.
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
