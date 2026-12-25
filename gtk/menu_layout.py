from gi.repository import Gdk, Gtk


class MenuLayout:
    """Build the application menu bar and register its menu actions."""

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
            file_menu,
            "open_configuration",
            "Open configuration",
            self.on_open_configuration,
            "<Control>o",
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
        self.show_log_switch.connect(
            "button-press-event", self.on_show_log_switch_press
        )
        self.show_log_switch.connect(
            "button-release-event", self.on_show_log_switch_release
        )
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
        self.add_menu_item(
            run_menu, "generate", "Generate", self.on_generate, "<Control>g"
        )
        self.add_menu_item(
            run_menu,
            "view_output",
            "View output",
            self.on_view_output,
            "<Control><Shift>o",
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

    def on_exit(self, _item):
        """Close the application window from the File menu.

        Args:
            _item: Activated File menu item.

        Returns:
            None.
        """
        self.close()
