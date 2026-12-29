import wx

DARK_BG = "#1E1E1E"
DARK_FG = "#D4D4D4"
LIGHT_BG = "#FFFFFF"
LIGHT_FG = "#000000"
DARK_PANEL_BG = "#2D2D2D"
DARK_INPUT_BG = "#3C3C3C"
DARK_BORDER = "#555555"
LIGHT_BORDER = "#CCCCCC"
ACCENT = "#0078D4"
ACCENT_HOVER = "#1A8FE8"

TORRENT_FILE_FILTER = "Torrent files (*.torrent)|*.torrent|All files (*.*)|*.*"
METALINK_FILE_FILTER = "Metalink files (*.metalink;*.meta4)|*.metalink;*.meta4|All files (*.*)|*.*"
ALL_FILE_FILTER = "All files (*.*)|*.*"


def apply_dark_theme(window):
    try:
        window.SetBackgroundColour(DARK_BG)
        window.SetForegroundColour(DARK_FG)
    except Exception:
        pass


def apply_light_theme(window):
    try:
        window.SetBackgroundColour(LIGHT_BG)
        window.SetForegroundColour(LIGHT_FG)
    except Exception:
        pass
