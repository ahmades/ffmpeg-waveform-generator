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


class ConfigurationState:
    """Map configuration values to and from the window's GTK controls."""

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
