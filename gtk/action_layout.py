from gi.repository import Gtk


class ActionLayout:
    """Build the application action buttons and status area."""

    def build_action_panel(self):
        """Create the action buttons, panels, and initial status message.

        Args:
            None.

        Returns:
            None.
        """
        self.buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.controls_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.controls_spacer = Gtk.Box()
        self.actions_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.add_button(self.buttons, "Open configuration", self.on_open_configuration)
        self.add_button(self.buttons, "Save", self.on_save)
        self.add_button(self.buttons, "Save As", self.on_save_as)
        self.generate_button = self.add_button(
            self.buttons, "Generate", self.on_generate
        )
        self.view_output_button = self.add_button(
            self.buttons, "View output", self.on_view_output
        )
        self.view_output_button.set_sensitive(False)
        self.stop_button = self.add_button(self.buttons, "Stop", self.on_stop)
        self.stop_button.set_sensitive(False)

        self.status = Gtk.Label(label="Ready", xalign=0)
        self.status.get_style_context().add_class("status-message")
        self.status_css_provider = Gtk.CssProvider()
        self.status_css_provider.load_from_data(b".status-message { font: 9pt Sans; }")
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
