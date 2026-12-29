import wx
from core.config.key_config import KeyConfig
from gui.shell.shortcuts import parse_shortcut

# File
ID_ADD_DOWNLOAD = wx.NewIdRef()
ID_ADD_TORRENT = wx.NewIdRef()
ID_ADD_METALINK = wx.NewIdRef()
ID_IMPORT_SESSION = wx.NewIdRef()
ID_EXPORT_SESSION = wx.NewIdRef()
ID_HIDE = wx.NewIdRef()
ID_EXIT = wx.NewIdRef()

# Edit
ID_COPY_URL = wx.NewIdRef()
ID_COPY_NAME = wx.NewIdRef()
ID_SELECT_ALL = wx.NewIdRef()
ID_PREFERENCES = wx.NewIdRef()

# View
ID_TOGGLE_SIDEBAR = wx.NewIdRef()
ID_TOGGLE_DETAILS = wx.NewIdRef()
ID_TOGGLE_STATUSBAR = wx.NewIdRef()
ID_TOGGLE_TOOLBAR = wx.NewIdRef()
ID_TOGGLE_MINIMAL = wx.NewIdRef()
ID_FILTER_ALL = wx.NewIdRef()
ID_FILTER_ACTIVE = wx.NewIdRef()
ID_FILTER_WAITING = wx.NewIdRef()
ID_FILTER_STOPPED = wx.NewIdRef()
ID_REFRESH = wx.NewIdRef()
ID_NEXT_PANEL = wx.NewIdRef()
ID_PREV_PANEL = wx.NewIdRef()

# Downloads
ID_START_RESUME = wx.NewIdRef()
ID_PAUSE = wx.NewIdRef()
ID_FORCE_PAUSE = wx.NewIdRef()
ID_STOP_REMOVE = wx.NewIdRef()
ID_FORCE_REMOVE = wx.NewIdRef()
ID_REMOVE_WITH_FILES = wx.NewIdRef()
ID_CLEAR_PURGE = wx.NewIdRef()
ID_RETRY = wx.NewIdRef()
ID_VERIFY_INTEGRITY = wx.NewIdRef()
ID_SPEED_LIMIT = wx.NewIdRef()
ID_QUEUE_UP = wx.NewIdRef()
ID_QUEUE_DOWN = wx.NewIdRef()
ID_QUEUE_TOP = wx.NewIdRef()
ID_QUEUE_BOTTOM = wx.NewIdRef()
ID_PAUSE_ALL = wx.NewIdRef()
ID_RESUME_ALL = wx.NewIdRef()
ID_PURGE_COMPLETED = wx.NewIdRef()
ID_OPEN_FILE = wx.NewIdRef()
ID_OPEN_FOLDER = wx.NewIdRef()
ID_PROPERTIES = wx.NewIdRef()

# Options
ID_SETTINGS = wx.NewIdRef()
ID_HOTKEY_CONFIG = wx.NewIdRef()

# Help
ID_ABOUT = wx.NewIdRef()
ID_MANUAL = wx.NewIdRef()
ID_CHECK_UPDATES = wx.NewIdRef()

ALL_MENU_IDS = [
    ID_ADD_DOWNLOAD, ID_ADD_TORRENT, ID_ADD_METALINK, ID_IMPORT_SESSION, ID_EXPORT_SESSION,
    ID_HIDE, ID_EXIT, ID_COPY_URL, ID_COPY_NAME, ID_SELECT_ALL, ID_PREFERENCES,
    ID_TOGGLE_SIDEBAR, ID_TOGGLE_DETAILS, ID_TOGGLE_STATUSBAR, ID_TOGGLE_TOOLBAR, ID_TOGGLE_MINIMAL,
    ID_FILTER_ALL, ID_FILTER_ACTIVE, ID_FILTER_WAITING, ID_FILTER_STOPPED, ID_REFRESH,
    ID_NEXT_PANEL, ID_PREV_PANEL,
    ID_START_RESUME, ID_PAUSE, ID_FORCE_PAUSE, ID_STOP_REMOVE, ID_FORCE_REMOVE,
    ID_REMOVE_WITH_FILES, ID_CLEAR_PURGE, ID_RETRY, ID_VERIFY_INTEGRITY, ID_SPEED_LIMIT,
    ID_QUEUE_UP, ID_QUEUE_DOWN, ID_QUEUE_TOP, ID_QUEUE_BOTTOM,
    ID_PAUSE_ALL, ID_RESUME_ALL, ID_PURGE_COMPLETED, ID_OPEN_FILE, ID_OPEN_FOLDER, ID_PROPERTIES,
    ID_SETTINGS, ID_HOTKEY_CONFIG, ID_ABOUT, ID_MANUAL, ID_CHECK_UPDATES,
]


class MenuBar(wx.MenuBar):
    def __init__(self, parent):
        super().__init__()
        self._parent = parent
        self._key_config = KeyConfig.get_instance()
        self.shortcut_actions = {}
        self._shortcut_items = {}
        self._build_file_menu()
        self._build_edit_menu()
        self._build_view_menu()
        self._build_downloads_menu()
        self._build_options_menu()
        self._build_help_menu()
        self.refresh_shortcuts()

    def _add(self, menu, item_id, label, category, action, check=False):
        item = menu.AppendCheckItem(item_id, label) if check else menu.Append(item_id, label)
        self.shortcut_actions[category, action] = wx.MenuItem.GetLabelText(label)
        self._shortcut_items[category, action] = (item, label)

    def refresh_shortcuts(self):
        self.bindings = {}
        self.action_shortcuts = {}
        for (category, action), (item, label) in self._shortcut_items.items():
            try:
                shortcut = parse_shortcut(self._key_config.get(category, action))
            except ValueError:
                shortcut = None
            if shortcut and shortcut not in self.bindings:
                self.bindings[shortcut] = item.GetId()
                self.action_shortcuts[category, action] = shortcut
                # An inline hint leaves registration to the frame's keyboard hook.
                item.SetItemLabel(f"{label}    ({shortcut})")
            else:
                item.SetItemLabel(label)

    def _build_file_menu(self):
        menu = wx.Menu()
        self._add(menu, ID_ADD_DOWNLOAD, _("&Add New Download (URI/Magnet)..."), "file", "add_download")
        self._add(menu, ID_ADD_TORRENT, _("Add &Torrent File..."), "file", "add_torrent")
        self._add(menu, ID_ADD_METALINK, _("Add &Metalink File..."), "file", "add_metalink")
        menu.AppendSeparator()
        self._add(menu, ID_IMPORT_SESSION, _("&Import Session..."), "file", "import_session")
        self._add(menu, ID_EXPORT_SESSION, _("&Export Session..."), "file", "export_session")
        menu.AppendSeparator()
        self._add(menu, ID_HIDE, _("&Hide to Tray"), "file", "hide")
        self._add(menu, ID_EXIT, _("E&xit"), "file", "exit")
        self.Append(menu, _("&File"))

    def _build_edit_menu(self):
        menu = wx.Menu()
        self._add(menu, ID_COPY_URL, _("&Copy URL"), "edit", "copy_url")
        self._add(menu, ID_COPY_NAME, _("Copy &Name"), "edit", "copy_name")
        self._add(menu, ID_SELECT_ALL, _("Select &All"), "edit", "select_all")
        menu.AppendSeparator()
        self._add(menu, ID_PREFERENCES, _("&Preferences..."), "edit", "preferences")
        self.Append(menu, _("&Edit"))

    def _build_view_menu(self):
        menu = wx.Menu()
        self._add(menu, ID_TOGGLE_SIDEBAR, _("&Sidebar"), "view", "toggle_sidebar", check=True)
        self._add(menu, ID_TOGGLE_DETAILS, _("&Details Pane"), "view", "toggle_details", check=True)
        self._add(menu, ID_TOGGLE_TOOLBAR, _("T&oolbar"), "view", "toggle_toolbar", check=True)
        self._add(menu, ID_TOGGLE_STATUSBAR, _("Status &Bar"), "view", "toggle_statusbar", check=True)
        self._add(menu, ID_TOGGLE_MINIMAL, _("&Minimal UI"), "view", "toggle_minimal_ui", check=True)
        menu.AppendSeparator()
        filter_menu = wx.Menu()
        self._add(filter_menu, ID_FILTER_ALL, _("&All Downloads"), "view", "filter_all")
        self._add(filter_menu, ID_FILTER_ACTIVE, _("&Active"), "view", "filter_active")
        self._add(filter_menu, ID_FILTER_WAITING, _("&Waiting / Paused"), "view", "filter_waiting")
        self._add(filter_menu, ID_FILTER_STOPPED, _("&Stopped / Completed / Errored"), "view", "filter_stopped")
        menu.AppendSubMenu(filter_menu, _("Filter &by"))
        menu.AppendSeparator()
        self._add(menu, ID_REFRESH, _("&Refresh"), "view", "refresh")
        menu.AppendSeparator()
        self._add(menu, ID_NEXT_PANEL, _("&Next Panel"), "view", "next_panel")
        self._add(menu, ID_PREV_PANEL, _("&Previous Panel"), "view", "previous_panel")
        self.Append(menu, _("&View"))

    def _build_downloads_menu(self):
        menu = wx.Menu()
        self._add(menu, ID_START_RESUME, _("&Start / Resume"), "downloads", "start_resume")
        self._add(menu, ID_PAUSE, _("&Pause"), "downloads", "pause")
        self._add(menu, ID_FORCE_PAUSE, _("Force Pa&use"), "downloads", "force_pause")
        self._add(menu, ID_RETRY, _("Retr&y"), "downloads", "retry")
        menu.AppendSeparator()
        self._add(menu, ID_STOP_REMOVE, _("S&top / Remove"), "downloads", "stop_remove")
        self._add(menu, ID_FORCE_REMOVE, _("&Force Remove"), "downloads", "force_remove")
        self._add(menu, ID_REMOVE_WITH_FILES, _("Remove and &Delete Files"), "downloads", "remove_with_files")
        self._add(menu, ID_CLEAR_PURGE, _("&Clear / Purge"), "downloads", "clear_purge")
        menu.AppendSeparator()
        self._add(menu, ID_SPEED_LIMIT, _("Set Speed &Limits..."), "downloads", "speed_limit")
        self._add(menu, ID_VERIFY_INTEGRITY, _("&Verify Integrity"), "downloads", "verify_integrity")
        menu.AppendSeparator()
        self._add(menu, ID_QUEUE_TOP, _("Move to &Top"), "downloads", "queue_top")
        self._add(menu, ID_QUEUE_UP, _("Move &Up"), "downloads", "queue_up")
        self._add(menu, ID_QUEUE_DOWN, _("Move &Down"), "downloads", "queue_down")
        self._add(menu, ID_QUEUE_BOTTOM, _("Move to &Bottom"), "downloads", "queue_bottom")
        menu.AppendSeparator()
        self._add(menu, ID_PAUSE_ALL, _("Pause &All"), "downloads", "pause_all")
        self._add(menu, ID_RESUME_ALL, _("&Resume All"), "downloads", "resume_all")
        self._add(menu, ID_PURGE_COMPLETED, _("Purge Completed / &Errors"), "downloads", "purge_completed")
        menu.AppendSeparator()
        self._add(menu, ID_OPEN_FILE, _("&Open File"), "downloads", "open_file")
        self._add(menu, ID_OPEN_FOLDER, _("Open &Folder"), "downloads", "open_folder")
        menu.AppendSeparator()
        self._add(menu, ID_PROPERTIES, _("P&roperties"), "downloads", "properties")
        self.Append(menu, _("&Downloads"))

    def _build_options_menu(self):
        menu = wx.Menu()
        self._add(menu, ID_SETTINGS, _("&Settings..."), "options", "settings")
        self._add(menu, ID_HOTKEY_CONFIG, _("&Manage Hotkeys..."), "options", "hotkey_config")
        self.Append(menu, _("&Options"))

    def _build_help_menu(self):
        menu = wx.Menu()
        self._add(menu, ID_MANUAL, _("aria2 &Manual"), "help", "manual")
        self._add(menu, ID_ABOUT, _("&About"), "help", "about")
        self._add(menu, ID_CHECK_UPDATES, _("Check for &Updates..."), "help", "check_updates")
        self.Append(menu, _("&Help"))

    def bind_events(self, handler):
        for id_ref in ALL_MENU_IDS:
            self._parent.Bind(wx.EVT_MENU, handler, id_ref)
