"""Default app settings for Goliath.

The "aria2_options" category is intentionally left empty here: its defaults
come from core/aria2/option_catalog.py (option_catalog.default_values()),
which is the exhaustive, generated-from-the-manual source of truth for every
aria2 setting. Anything the user changes in the Settings dialog is written
into this category (flat: {option-name: value}), merged over the catalog
defaults at read time -- see gui/dialogs/settings_dialog.py.
"""

DEFAULT_SETTINGS = {
    "general": {
        "language": "system",
        "auto_check_for_updates": True,
        "theme": "system",
        "minimal_ui": False,
        "show_statusbar": True,
        "show_toolbar": True,
        "hide_to_tray_on_close": True,
        "start_minimized_to_tray": False,
        "confirm_before_exit": False,
        "confirm_remove_download": True,
        "confirm_remove_with_data": True,
        "show_desktop_notifications": True,
        "default_download_dir": "",
        "start_daemon_on_launch": True,
    },
    "process": {
        "rpc_host": "127.0.0.1",
        "rpc_port": 6800,
        "rpc_secret": "",
        "binary_path": "",
        "manage_daemon": True,
        "extra_daemon_args": [],
    },
    "window": {
        "width": 1200,
        "height": 800,
        "x": -1,
        "y": -1,
        "maximized": False,
    },
    "layout": {
        "sidebar_visible": True,
        "sidebar_width": 220,
        "details_pane_visible": True,
        "details_pane_ratio": 0.35,
        "list_columns": ["name", "size", "progress", "status", "speed", "eta", "peers"],
        "sort_column": "name",
        "sort_ascending": True,
    },
    "ui": {
        "refresh_interval_ms": 1000,
        "last_filter": "all",
        "last_category": "all",
    },
    "aria2_options": {},
}
