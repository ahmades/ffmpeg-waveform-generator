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
