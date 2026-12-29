import os
import subprocess
import sys
from pathlib import Path

import wx

from app_info import APP_NAME
from core.aria2 import options as aria2_options
from core.aria2 import Aria2API
from core.aria2.events import Aria2EventBridge
from core.aria2.exceptions import Aria2Error
from core.aria2.models import FILTER_ACTIVE, FILTER_ALL, FILTER_STOPPED, FILTER_WAITING
from core.config.key_config import KeyConfig
from core.config.settings import Settings
from core.util.functions import get_user_data_dir
from core.util.processes import background_process_kwargs
from core.util.tasks import run_async
from gui.dialogs.about_dialog import AboutDialog
from gui.dialogs.add_download_dialog import MODE_METALINK, MODE_TORRENT, MODE_URI, AddDownloadDialog
from gui.dialogs.key_config_dialog import KeyConfigDialog
from gui.dialogs.properties_dialog import PropertiesDialog
from gui.dialogs.settings_dialog import SettingsDialog
from gui.dialogs.speed_limit_dialog import SpeedLimitDialog
from gui.panels.details_pane import DetailsPane
from gui.panels.download_list import DownloadListPanel
from gui.panels.sidebar_tree import CATEGORY_BITTORRENT, CATEGORY_HTTP_FTP, CATEGORY_METALINK, SidebarTree
from gui.shell.menu_bar import (
    ID_ABOUT, ID_ADD_DOWNLOAD, ID_ADD_METALINK, ID_ADD_TORRENT, ID_CLEAR_PURGE, ID_COPY_NAME,
    ID_COPY_URL, ID_EXIT, ID_EXPORT_SESSION, ID_FILTER_ACTIVE, ID_FILTER_ALL, ID_FILTER_STOPPED,
    ID_FILTER_WAITING, ID_FORCE_PAUSE, ID_FORCE_REMOVE, ID_HIDE, ID_HOTKEY_CONFIG,
    ID_IMPORT_SESSION, ID_MANUAL, ID_NEXT_PANEL, ID_OPEN_FILE, ID_OPEN_FOLDER, ID_PAUSE,
    ID_PAUSE_ALL, ID_PREFERENCES, ID_PREV_PANEL, ID_PROPERTIES, ID_PURGE_COMPLETED,
    ID_QUEUE_BOTTOM, ID_QUEUE_DOWN, ID_QUEUE_TOP, ID_QUEUE_UP, ID_REFRESH, ID_REMOVE_WITH_FILES,
    ID_RESUME_ALL, ID_RETRY, ID_SELECT_ALL, ID_SETTINGS, ID_SPEED_LIMIT, ID_START_RESUME,
    ID_STOP_REMOVE, ID_TOGGLE_DETAILS, ID_TOGGLE_MINIMAL, ID_TOGGLE_SIDEBAR, ID_TOGGLE_STATUSBAR,
    ID_TOGGLE_TOOLBAR, ID_VERIFY_INTEGRITY, ID_CHECK_UPDATES, MenuBar,
)
from gui.shell.status_bar import StatusBar
from gui.shell.tool_bar import ToolBar
from gui.theme_switch import ThemeSwitch
from system_tray import SystemTrayIcon
from gui.shell.shortcuts import event_shortcut

CATEGORY_TO_PROTOCOL = {
    CATEGORY_HTTP_FTP: lambda d: not d.is_torrent and not d.is_metalink,
    CATEGORY_BITTORRENT: lambda d: d.is_torrent,
    CATEGORY_METALINK: lambda d: d.is_metalink,
}


class MainWindow(wx.Frame):
    """Main window.

    Threading contract (fixes the GUI freezes): *no* aria2 RPC or process
    management runs inside a wx event handler. Every blocking call goes
    through core.util.tasks.run_async, which executes it on a worker pool
    and marshals the result back via wx.CallAfter. The periodic list refresh
    additionally coalesces ticks -- if the previous poll is still in flight
    (slow daemon, dead connection) the next tick is skipped instead of
    piling up blocked work.
    """

    def __init__(self, smoke_test=False):
        settings = Settings.get_instance()
        w = settings.get("window", "width", 1200)
        h = settings.get("window", "height", 800)
        x = settings.get("window", "x", -1)
        y = settings.get("window", "y", -1)
        super().__init__(None, title=APP_NAME, size=(w, h), pos=(x, y))
        if settings.get("window", "maximized", False):
            self.Maximize()

        self._settings = settings
        self._key_config = KeyConfig.get_instance()
        self._status_bar = StatusBar.get_instance()
        self._theme = ThemeSwitch.get_instance()
        self._tray = None
        self._status_filter = FILTER_ALL
        self._category_filter = None
        self._panel_order = []
        self._panel_index = 0
        self._poll_in_flight = False
        self._was_connected = None
        self._force_exit = False
        self._updates = None

        self._api = self._create_api()
        self._bridge = Aria2EventBridge(
            self._api,
            on_download_event=self._on_download_event if not smoke_test else None,
            on_process_state=self._on_process_state,
            on_connection_state=self._on_connection_state,
        )

        self._create_ui()
        self._bind_events()
        if not smoke_test:
            self._start_aria2()
        self._apply_minimal_ui_state()
        self._update_view_menu_state()
        self.SetIcon(self._make_icon())
        if wx.adv.TaskBarIcon.IsAvailable():
            self._tray = SystemTrayIcon(self, self._api if not smoke_test else None)

    # -- aria2 lifecycle ----------------------------------------------------

    def _create_api(self):
        proc = self._settings.get_category("process")
        stored_options = self._settings.get_category("aria2_options")
        # Options the catalog marks cmdline-only can never be applied through
        # changeGlobalOption -- they must be on the launch command line. They
        # used to be silently dropped here (extra_launch_args=None), which is
        # why many stored settings never reached the daemon.
        cmdline_only = aria2_options.filter_scope(stored_options, {"cmdline_only"})
        return Aria2API(
            rpc_port=int(proc.get("rpc_port", 6800)),
            rpc_secret=proc.get("rpc_secret") or None,
            binary_path=proc.get("binary_path") or None,
            extra_launch_args=aria2_options.build_cli_args(cmdline_only),
        )

    def _start_aria2(self):
        """Launch/attach the daemon off the UI thread; startup must never block."""
        if not self._settings.get("process", "manage_daemon", True):
            self._status_bar.update_status(_("Connecting to external aria2 daemon..."))
            self._api.subscribe_if_needed()
            self._refresh_timer.Start(self._settings.get("ui", "refresh_interval_ms", 1000))
            return

        self._status_bar.update_status(_("Starting aria2..."))
        run_async(
            lambda: self._api.start(),
            on_success=lambda _: self._on_aria2_started(),
            on_error=self._on_aria2_start_failed,
        )

    def _on_aria2_started(self):
        self._api.subscribe_if_needed()
        self._refresh_timer.Start(self._settings.get("ui", "refresh_interval_ms", 1000))

    def _on_aria2_start_failed(self, exc):
        wx.MessageBox(
            _("Could not start the aria2 daemon:\n{error}\n\nYou can set the aria2c "
              "path manually in Settings -> Daemon -> Process.").format(error=exc),
            _("aria2 Startup Error"), wx.ICON_ERROR,
        )
        self._refresh_timer.Start(self._settings.get("ui", "refresh_interval_ms", 1000))

    def _on_download_event(self, event_name, gid):
        self._refresh_downloads()
        if event_name in ("complete", "error") and self._settings.get("general", "show_desktop_notifications", True):
            self._show_notification(event_name, gid)

    def _show_notification(self, event_name, gid):
        def work():
            return self._api.get_download(gid)

        def show(download):
            try:
                import wx.adv
                title = _("Download Complete") if event_name == "complete" else _("Download Error")
                notif = wx.adv.NotificationMessage(title, download.name, parent=self)
                notif.Show()
            except Exception:
                pass

        run_async(work, on_success=show)

    def _on_process_state(self, state, detail):
        messages = {
            "starting": _("Starting aria2..."),
            "running": _("aria2 is running."),
            "stopped": _("aria2 stopped."),
            "crashed": _("aria2 crashed: {detail}").format(detail=detail or ""),
            "restarting": _("Restarting aria2 ({detail})...").format(detail=detail or ""),
            "failed": _("aria2 failed: {detail}").format(detail=detail or ""),
        }
        self._status_bar.update_status(messages.get(state, state))
        if state == "crashed":
            self._refresh_downloads()

    def _on_connection_state(self, connected, error):
        self._status_bar.update_connection(connected)

    # -- UI construction -----------------------------------------------------

    def _create_ui(self):
        self._menu_bar = MenuBar(self)
        self.SetMenuBar(self._menu_bar)
        self._menu_bar.bind_events(self._on_menu)

        self._toolbar = ToolBar(self)
        self.SetToolBar(self._toolbar)
        self._toolbar.Bind(wx.EVT_TOOL, self._on_menu)

        status_ctrl = self._status_bar.create(self)
        self.SetStatusBar(status_ctrl)

        self._main_splitter = wx.SplitterWindow(self, style=wx.SP_LIVE_UPDATE)
        self._sidebar = SidebarTree(self._main_splitter, on_filter_changed=self._on_filter_changed)

        self._right_splitter = wx.SplitterWindow(self._main_splitter, style=wx.SP_LIVE_UPDATE)
        self._download_list = DownloadListPanel(
            self._right_splitter,
            on_selection_changed=self._on_selection_changed,
            on_activate=self._on_activate_download,
            on_context_menu=self._on_list_context_menu,
        )
        self._download_list.set_columns(self._settings.get("layout", "list_columns", ["name", "size", "progress", "status", "speed", "eta", "peers"]))
        self._details_pane = DetailsPane(self._right_splitter, self._api)

        self._right_splitter.SplitHorizontally(self._download_list, self._details_pane)
        self._right_splitter.SetMinimumPaneSize(80)
        ratio = self._settings.get("layout", "details_pane_ratio", 0.35)
        self._right_splitter.SetSashPosition(int(self.GetSize().GetHeight() * (1 - ratio)))

        self._main_splitter.SplitVertically(self._sidebar, self._right_splitter, self._settings.get("layout", "sidebar_width", 220))
        self._main_splitter.SetMinimumPaneSize(120)

        if not self._settings.get("layout", "sidebar_visible", True):
            self._main_splitter.Unsplit(self._sidebar)
        if not self._settings.get("layout", "details_pane_visible", True):
            self._right_splitter.Unsplit(self._details_pane)

        self._panel_order = [self._sidebar, self._download_list, self._details_pane]

        self._refresh_timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, lambda evt: self._refresh_downloads(), self._refresh_timer)

    def _make_icon(self):
        bmp = wx.Bitmap(32, 32)
        dc = wx.MemoryDC(bmp)
        dc.SetBackground(wx.Brush(wx.Colour(0, 120, 212)))
        dc.Clear()
        dc.SetTextForeground(wx.WHITE)
        dc.SetFont(wx.Font(18, wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_BOLD))
        dc.DrawText("G", 8, 3)
        dc.SelectObject(wx.NullBitmap)
        return wx.Icon(bmp)

    def _bind_events(self):
        self.Bind(wx.EVT_CLOSE, self._on_close)
        self.Bind(wx.EVT_CHAR_HOOK, self._on_shortcut)

    def _on_shortcut(self, event):
        focus = wx.Window.FindFocus()
        if not focus or wx.GetTopLevelParent(focus) != self:
            event.Skip()
            return
        shortcut = event_shortcut(event)
        command = self._menu_bar.bindings.get(shortcut)
        if isinstance(focus, (wx.TextCtrl, wx.ComboBox, wx.SearchCtrl, wx.SpinCtrl)):
            if not event.AltDown() and not event.MetaDown():
                if not event.ControlDown() or event.GetKeyCode() in (ord('A'), ord('C'), ord('V'), ord('X'), ord('Z'), ord('Y')):
                    event.Skip()
                    return
        if command is None:
            event.Skip()
        else:
            self._on_menu(wx.CommandEvent(wx.EVT_MENU.typeId, command))

    # -- data refresh (background) ---------------------------------------------

    def _refresh_downloads(self):
        """Poll aria2 off-thread. Skips ticks while a poll is still running so
        a slow/hung daemon can never stack up blocking work on workers."""
        if self._poll_in_flight:
            return
        self._poll_in_flight = True
        status_filter = self._status_filter

        def work():
            downloads = self._api.get_downloads(status_filter)
            stat = None
            try:
                stat = self._api.get_global_stat()
            except Aria2Error:
                pass
            return downloads, stat

        run_async(
            work,
            on_success=self._apply_refresh_result,
            on_error=self._on_poll_failed,
        )

    def _apply_refresh_result(self, result):
        self._poll_in_flight = False
        downloads, stat = result
        if self._was_connected is not True:
            self._status_bar.update_connection(True)
            self._was_connected = True
        if self._category_filter:
            predicate = CATEGORY_TO_PROTOCOL.get(self._category_filter)
            if predicate:
                downloads = [d for d in downloads if predicate(d)]
        self._download_list.set_downloads(downloads)
        if stat is not None:
            self._status_bar.update_global_stat(stat)
        gid = self._download_list.get_selected_gid()
        self._details_pane.show_download(gid)

    def _on_poll_failed(self, exc):
        self._poll_in_flight = False
        if self._was_connected is not False:
            self._status_bar.update_connection(False)
            self._was_connected = False

    def _on_filter_changed(self, status_filter=None, category_filter=None):
        if status_filter is not None:
            self._status_filter = status_filter
            self._category_filter = None
        elif category_filter is not None:
            self._category_filter = category_filter
            self._status_filter = FILTER_ALL
        self._refresh_downloads()

    def _on_selection_changed(self, gid):
        self._details_pane.show_download(gid)
        self._update_details_visibility()

    def _update_details_visibility(self):
        """Per goliath-planning.txt: the details pane "changes based on the
        file, and if there is nothing to show it stays empty and shrinks
        back". We keep the splitter itself around (so the user's manual
        show/hide toggle state is untouched) but collapse its sash down to a
        thin strip when nothing is selected, and restore the saved ratio
        once something is."""
        if not self._settings.get("layout", "details_pane_visible", True):
            return
        if not self._right_splitter.IsSplit():
            return
        has_selection = self._download_list.get_selected_gid() is not None
        total_h = self._right_splitter.GetSize().GetHeight()
        if has_selection:
            ratio = self._settings.get("layout", "details_pane_ratio", 0.35)
            self._right_splitter.SetSashPosition(int(total_h * (1 - ratio)))
        else:
            self._right_splitter.SetSashPosition(max(total_h - 32, 0))

    def _on_activate_download(self, gid):
        if not gid:
            return

        def work():
            d = self._api.get_download(gid)
            if d.status in ("waiting", "paused"):
                self._api.resume(gid)

        run_async(work, on_success=lambda _: self._refresh_downloads(),
                  on_error=self._show_api_error)

    # -- context menu ---------------------------------------------------

    def _on_list_context_menu(self, gids):
        menu = self._build_list_context_menu(gids)
        self.PopupMenu(menu)
        menu.Destroy()

    def _build_list_context_menu(self, gids):
        """Context menu for the download list, per goliath-planning.txt 2.E.

        Items that aria2 cannot act on for the current selection are disabled
        rather than hidden, so the menu keeps a stable shape and a stable set
        of screen-reader positions.
        """
        menu = wx.Menu()
        selected = [d for d in (self._download_list.get_download(g) for g in gids) if d]
        if not gids:
            menu.Append(ID_ADD_DOWNLOAD, _("Add New Download (URI/Magnet)..."))
            menu.Append(ID_ADD_TORRENT, _("Add Torrent File..."))
            menu.Append(ID_ADD_METALINK, _("Add Metalink File..."))
            menu.AppendSeparator()
            menu.Append(ID_PURGE_COMPLETED, _("Purge Completed / Errors"))
            menu.Append(ID_REFRESH, _("Refresh"))
            return menu

        single = len(gids) == 1
        resumable = any(d.is_paused or d.is_waiting for d in selected)
        pausable = any(d.is_active or d.is_waiting for d in selected)
        finished = all(d.is_complete or d.is_error or d.is_removed for d in selected)
        retryable = any(d.is_error for d in selected)
        on_disk = any(d.is_complete for d in selected)
        torrent = any(d.is_torrent for d in selected)

        def item(menu_id, label, enabled=True):
            entry = menu.Append(menu_id, label)
            entry.Enable(enabled)
            return entry

        item(ID_START_RESUME, _("Start / Resume"), resumable)
        item(ID_PAUSE, _("Pause"), pausable)
        item(ID_FORCE_PAUSE, _("Force Pause"), pausable)
        item(ID_RETRY, _("Retry"), retryable)
        menu.AppendSeparator()
        item(ID_STOP_REMOVE, _("Stop / Remove"), not finished)
        item(ID_FORCE_REMOVE, _("Force Remove"), not finished)
        item(ID_CLEAR_PURGE, _("Clear from List"), finished)
        item(ID_REMOVE_WITH_FILES, _("Remove and Delete Files"), on_disk or not finished)
        menu.AppendSeparator()
        item(ID_SPEED_LIMIT, _("Set Speed Limits..."), single and not finished)
        item(ID_VERIFY_INTEGRITY, _("Verify Integrity"), torrent or on_disk)
        menu.AppendSeparator()
        queue = wx.Menu()
        for menu_id, label in ((ID_QUEUE_TOP, _("Move to Top")), (ID_QUEUE_UP, _("Move Up")),
                               (ID_QUEUE_DOWN, _("Move Down")), (ID_QUEUE_BOTTOM, _("Move to Bottom"))):
            queue.Append(menu_id, label).Enable(not finished)
        menu.AppendSubMenu(queue, _("Queue"))
        menu.AppendSeparator()
        item(ID_COPY_URL, _("Copy URL"), single)
        item(ID_COPY_NAME, _("Copy Name"), single)
        item(ID_OPEN_FILE, _("Open File"), single and on_disk)
        item(ID_OPEN_FOLDER, _("Open Containing Folder"), single)
        menu.AppendSeparator()
        item(ID_PROPERTIES, _("Properties..."), single)
        return menu

    # -- background API helpers ------------------------------------------------

    def _show_api_error(self, exc):
        wx.MessageBox(str(exc), _("Error"), wx.ICON_ERROR)

    def _run_api(self, fn, *args, refresh=True):
        """Run any aria2 mutation off-thread; surface errors as dialogs."""

        def work():
            fn(*args)

        callbacks = {"on_error": self._show_api_error}
        if refresh:
            callbacks["on_success"] = lambda _: self._refresh_downloads()
        run_async(work, **callbacks)

    def _for_each_gid(self, gids, fn):
        if not gids:
            return

        def work():
            errors = []
            for gid in gids:
                try:
                    fn(gid)
                except Aria2Error as exc:
                    errors.append(str(exc))
            return errors

        def done(errors):
            if errors:
                wx.MessageBox("\n".join(errors), _("Error"), wx.ICON_ERROR)
            self._refresh_downloads()

        run_async(work, on_success=done, on_error=self._show_api_error)

    # -- menu / toolbar dispatch --------------------------------------------

    def _on_menu(self, event):
        eid = event.GetId()
        gids = self._download_list.get_selected_gids()
        gid = gids[0] if gids else None

        handlers = {
            ID_ADD_DOWNLOAD: lambda: self._show_add_dialog(MODE_URI),
            ID_ADD_TORRENT: lambda: self._show_add_dialog(MODE_TORRENT),
            ID_ADD_METALINK: lambda: self._show_add_dialog(MODE_METALINK),
            ID_IMPORT_SESSION: self._import_session,
            ID_EXPORT_SESSION: self._export_session,
            ID_HIDE: self._hide_to_tray,
            ID_EXIT: self._exit_app,
            ID_COPY_URL: lambda: self._copy_url(gid),
            ID_COPY_NAME: lambda: self._copy_name(gid),
            ID_SELECT_ALL: self._select_all,
            ID_PREFERENCES: self._show_settings,
            ID_SETTINGS: self._show_settings,
            ID_TOGGLE_SIDEBAR: self._toggle_sidebar,
            ID_TOGGLE_DETAILS: self._toggle_details,
            ID_TOGGLE_STATUSBAR: self._toggle_statusbar,
            ID_TOGGLE_TOOLBAR: self._toggle_toolbar,
            ID_TOGGLE_MINIMAL: self._toggle_minimal_ui,
            ID_FILTER_ALL: lambda: self._on_filter_changed(status_filter=FILTER_ALL),
            ID_FILTER_ACTIVE: lambda: self._on_filter_changed(status_filter=FILTER_ACTIVE),
            ID_FILTER_WAITING: lambda: self._on_filter_changed(status_filter=FILTER_WAITING),
            ID_FILTER_STOPPED: lambda: self._on_filter_changed(status_filter=FILTER_STOPPED),
            ID_REFRESH: self._refresh_downloads_forced,
            ID_NEXT_PANEL: lambda: self._navigate_panels(1),
            ID_PREV_PANEL: lambda: self._navigate_panels(-1),
            ID_START_RESUME: lambda: self._for_each_gid(gids, self._api.resume),
            ID_PAUSE: lambda: self._for_each_gid(gids, self._api.pause),
            ID_FORCE_PAUSE: lambda: self._for_each_gid(gids, lambda g: self._api.pause(g, force=True)),
            ID_RETRY: lambda: self._retry_downloads(gids),
            ID_STOP_REMOVE: lambda: self._remove_downloads(gids, force=False),
            ID_FORCE_REMOVE: lambda: self._remove_downloads(gids, force=True),
            ID_REMOVE_WITH_FILES: lambda: self._remove_with_files(gids),
            ID_CLEAR_PURGE: lambda: self._for_each_gid(gids, self._api.remove_result),
            ID_SPEED_LIMIT: lambda: self._show_speed_limit_dialog(gid),
            ID_VERIFY_INTEGRITY: lambda: self._verify_integrity(gids),
            ID_QUEUE_TOP: lambda: self._for_each_gid(gids, self._api.move_to_top),
            ID_QUEUE_UP: lambda: self._for_each_gid(gids, self._api.move_up),
            ID_QUEUE_DOWN: lambda: self._for_each_gid(gids, self._api.move_down),
            ID_QUEUE_BOTTOM: lambda: self._for_each_gid(gids, self._api.move_to_bottom),
            ID_PAUSE_ALL: lambda: self._run_api(self._api.pause_all),
            ID_RESUME_ALL: lambda: self._run_api(self._api.resume_all),
            ID_PURGE_COMPLETED: lambda: self._run_api(self._api.purge_results),
            ID_OPEN_FILE: lambda: self._open_file(gid),
            ID_OPEN_FOLDER: lambda: self._open_folder(gid),
            ID_PROPERTIES: lambda: self._show_properties(gid),
            ID_HOTKEY_CONFIG: self._show_key_config,
            ID_ABOUT: self._show_about,
            ID_MANUAL: self._open_manual,
            ID_CHECK_UPDATES: self.check_for_updates,
        }
        handler = handlers.get(eid)
        if handler:
            handler()

    def _refresh_downloads_forced(self):
        """User-invoked Refresh bypasses the in-flight skip."""
        self._poll_in_flight = False
        self._refresh_downloads()

    def _remove_downloads(self, gids, force):
        if not gids:
            return
        if self._settings.get("general", "confirm_remove_download", True):
            msg = _("Remove {n} selected download(s)?").format(n=len(gids))
            if wx.MessageBox(msg, _("Confirm Remove"), wx.YES_NO | wx.ICON_QUESTION) != wx.YES:
                return
        self._for_each_gid(gids, lambda g: self._api.remove(g, force=force))

    def _remove_with_files(self, gids):
        """Remove downloads and delete what they wrote to disk.

        aria2 has no RPC for this -- it only forgets the download -- so the
        files (and any .aria2 control file) are unlinked here after the daemon
        has released them.
        """
        if not gids:
            return
        if self._settings.get("general", "confirm_remove_with_data", True):
            msg = _("Remove {n} selected download(s) AND delete the downloaded files "
                    "from disk?\n\nThis cannot be undone.").format(n=len(gids))
            if wx.MessageBox(msg, _("Confirm Remove and Delete"),
                             wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING) != wx.YES:
                return

        def work():
            errors = []
            for gid in gids:
                paths = []
                try:
                    paths = [f.path for f in self._api.get_download(gid).files if f.path]
                except Aria2Error:
                    pass
                for stop in (lambda g: self._api.remove(g, force=True),
                             self._api.remove_result):
                    try:
                        stop(gid)
                    except Aria2Error:
                        pass
                for path in paths:
                    for target in (path, path + ".aria2"):
                        try:
                            if os.path.isfile(target):
                                os.remove(target)
                        except OSError as exc:
                            errors.append(f"{target}: {exc}")
            return errors

        def done(errors):
            if errors:
                wx.MessageBox("\n".join(errors), _("Some Files Could Not Be Deleted"),
                              wx.ICON_WARNING)
            self._refresh_downloads()

        run_async(work, on_success=done, on_error=self._show_api_error)

    def _retry_downloads(self, gids):
        """Re-add errored downloads with their original URIs and options.

        aria2 cannot restart a download that already failed, so each one is
        re-submitted as a new download and the old error result is cleared.
        """
        if not gids:
            return

        def work():
            errors = []
            retried = 0
            for gid in gids:
                try:
                    download = self._api.get_download(gid)
                    if not download.is_error:
                        continue
                    if self._readd(gid, download):
                        retried += 1
                    else:
                        errors.append(_("{name}: no URI to retry.").format(name=download.name))
                except Aria2Error as exc:
                    errors.append(str(exc))
            return retried, errors

        def done(result):
            retried, errors = result
            if errors:
                wx.MessageBox("\n".join(errors), _("Retry"), wx.ICON_WARNING)
            self._refresh_downloads()
            if retried:
                run_async(lambda: self._api.save_session(), on_error=lambda _exc: None)

        run_async(work, on_success=done, on_error=self._show_api_error)

    def _readd(self, gid, download, extra_options=None):
        """Re-submit a finished download as a new one, keeping its options.

        Worker-thread only. Returns False when there is no URI to re-add from
        (a torrent/metalink added as a local file keeps its sources in the
        metadata, not in the download's file list).
        """
        uris = [u["uri"] for f in download.raw.get("files", [])
                for u in f.get("uris", []) if u.get("uri")]
        if not uris:
            return False
        options = {k: v for k, v in self._api.get_option(gid).items()
                   if k not in ("gid", "pause", "dry-run")}
        options.update(extra_options or {})
        self._api.add_uris(uris, options=aria2_options.build_rpc_options(options))
        try:
            self._api.remove_result(gid)
        except Aria2Error:
            pass
        return True

    def _verify_integrity(self, gids):
        """Re-hash the selection.

        aria2 only accepts changeOption while a download is active or paused --
        on a finished one it answers "Cannot change option for GID#...". A
        completed/errored download therefore has to be re-submitted with
        check-integrity=true instead, which makes aria2 hash what is on disk
        and re-fetch only the pieces that fail.
        """
        if not gids:
            return
        if wx.MessageBox(
            _("Re-check the downloaded data for {n} download(s)? Large files may take "
              "a while, and completed downloads are re-queued so aria2 can hash them "
              "(only damaged parts are downloaded again).").format(n=len(gids)),
            _("Verify Integrity"), wx.YES_NO | wx.ICON_QUESTION,
        ) != wx.YES:
            return

        def work():
            errors = []
            for gid in gids:
                try:
                    download = self._api.get_download(gid)
                    options = self._api.get_option(gid)
                    # check-integrity needs piece hashes (torrent), a metalink
                    # checksum, or an explicit --checksum; otherwise aria2 has
                    # nothing to compare against and silently verifies nothing.
                    if not download.is_torrent and not options.get("checksum"):
                        errors.append(_("{name}: no checksum or piece hashes are available, "
                                        "so there is nothing to verify against.").format(
                                            name=download.name))
                        continue
                    if download.is_complete or download.is_error or download.is_removed:
                        if not self._readd(gid, download, {"check-integrity": "true",
                                                           "allow-overwrite": "true"}):
                            errors.append(_("{name}: cannot be re-checked (no URI to "
                                            "re-download from).").format(name=download.name))
                    else:
                        self._api.change_option(gid, {"check-integrity": "true"})
                        self._api.resume(gid)
                except Aria2Error as exc:
                    errors.append(str(exc))
            return errors

        def done(errors):
            if errors:
                wx.MessageBox("\n".join(errors), _("Verify Integrity"), wx.ICON_WARNING)
            self._refresh_downloads()

        run_async(work, on_success=done, on_error=self._show_api_error)

    def _show_speed_limit_dialog(self, gid):
        """Per-download max-download-limit / max-upload-limit, the two options
        aria2 applies without restarting the transfer."""
        if not gid:
            return

        def work():
            return self._api.get_option(gid)

        def ask(current):
            dlg = SpeedLimitDialog(self, current)
            if dlg.ShowModal() == wx.ID_OK:
                changes = dlg.get_changes()
                if changes:
                    self._run_api(lambda: self._api.change_option(gid, changes))
            dlg.Destroy()

        run_async(work, on_success=ask, on_error=self._show_api_error)

    # -- dialogs / actions ----------------------------------------------

    def _show_add_dialog(self, mode):
        default_dir = self._settings.get("general", "default_download_dir", "")
        dlg = AddDownloadDialog(self, self._api, mode=mode, default_dir=default_dir)
        added = dlg.ShowModal() == wx.ID_OK
        dlg.Destroy()
        self._refresh_downloads()
        if added:
            # Persist immediately: aria2 otherwise only writes its session file
            # on its own interval, so a crash right after adding loses it.
            run_async(lambda: self._api.save_session(), on_error=lambda _exc: None)

    def _import_session(self):
        dlg = wx.FileDialog(self, _("Import Session"), style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
        if dlg.ShowModal() == wx.ID_OK:
            src = dlg.GetPath()
            dest = get_user_data_dir() / "aria2.session"
            try:
                import shutil
                shutil.copyfile(src, dest)
                if wx.MessageBox(
                    _("Session imported. aria2 only reads its session file at startup -- "
                      "restart the daemon now to load it?"),
                    _("Import Session"), wx.YES_NO | wx.ICON_INFORMATION,
                ) == wx.YES:
                    self._status_bar.update_status(_("Restarting aria2..."))
                    run_async(lambda: self._api.restart(),
                              on_success=lambda _: self._refresh_downloads(),
                              on_error=self._show_api_error)
            except OSError as exc:
                wx.MessageBox(str(exc), _("Error"), wx.ICON_ERROR)
        dlg.Destroy()

    def _export_session(self):
        def save_and_tell(_result=None):
            dlg = wx.FileDialog(self, _("Export Session"), defaultFile="aria2.session",
                                style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT)
            if dlg.ShowModal() == wx.ID_OK:
                src = get_user_data_dir() / "aria2.session"
                try:
                    import shutil
                    shutil.copyfile(src, dlg.GetPath())
                except OSError as exc:
                    wx.MessageBox(str(exc), _("Error"), wx.ICON_ERROR)
            dlg.Destroy()

        run_async(lambda: self._api.save_session(),
                  on_success=save_and_tell, on_error=save_and_tell)

    def _copy_url(self, gid):
        if not gid:
            return

        def work():
            return self._api.get_uris(gid)

        def copy(uris):
            if not uris:
                return
            text = uris[0].get("uri", "")
            if text and wx.TheClipboard.Open():
                wx.TheClipboard.SetData(wx.TextDataObject(text))
                wx.TheClipboard.Close()

        run_async(work, on_success=copy, on_error=self._show_api_error)

    def _copy_name(self, gid):
        download = self._download_list.get_download(gid) if gid else None
        if download and wx.TheClipboard.Open():
            wx.TheClipboard.SetData(wx.TextDataObject(download.name))
            wx.TheClipboard.Close()

    def _select_all(self):
        for i in range(self._download_list.GetItemCount()):
            self._download_list.Select(i)

    def _open_file(self, gid):
        def work():
            return self._api.get_download(gid) if gid else None

        def open_it(d):
            if not d or not d.files:
                return
            path = d.files[0].path
            if path and os.path.exists(path):
                self._launch_path(path)

        run_async(work, on_success=open_it, on_error=self._show_api_error)

    def _open_folder(self, gid):
        def work():
            return self._api.get_download(gid) if gid else None

        def open_it(d):
            if not d:
                return
            folder = d.dir
            if folder and os.path.isdir(folder):
                self._launch_path(folder)

        run_async(work, on_success=open_it, on_error=self._show_api_error)

    def _launch_path(self, path):
        try:
            if sys.platform == "win32":
                os.startfile(path)  # noqa: S606
            elif sys.platform == "darwin":
                subprocess.Popen(["open", path], stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, **background_process_kwargs())
            else:
                subprocess.Popen(["xdg-open", path], stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, **background_process_kwargs())
        except OSError:
            pass

    def _show_properties(self, gid):
        if not gid:
            return
        dlg = PropertiesDialog(self, self._api, gid)
        dlg.ShowModal()
        dlg.Destroy()

    def _show_settings(self):
        dlg = SettingsDialog(self, api=self._api, on_change=self._refresh_after_settings_change)
        dlg.ShowModal()
        dlg.Destroy()

    def _refresh_after_settings_change(self):
        self._theme.apply_theme(self)
        self._refresh_timer.Start(self._settings.get("ui", "refresh_interval_ms", 1000))
        self._apply_minimal_ui_state()

    def _show_key_config(self):
        with KeyConfigDialog(self, self._menu_bar.shortcut_actions,
                             self._menu_bar.refresh_shortcuts) as dialog:
            dialog.ShowModal()

    def check_for_updates(self, automatic=False):
        if self._updates is None:
            from gui.dialogs.update_dialog import UpdateController
            self._updates = UpdateController(self)
        self._updates.check(automatic)

    def install_update(self, installer):
        if self._settings.get("general", "confirm_before_exit", False):
            if wx.MessageBox(_("Close Goliath to install the update?"), _("Goliath Updates"),
                             wx.YES_NO | wx.ICON_QUESTION, self) != wx.YES:
                return False
        self._save_window_state()
        msiexec = Path(os.environ["SystemRoot"]) / "System32" / "msiexec.exe"
        subprocess.Popen([str(msiexec), "/i", str(installer)], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, **background_process_kwargs())
        self._force_exit = True
        self.Close(True)
        return True

    def _show_about(self):
        def work():
            try:
                return self._api.get_version()
            except Aria2Error:
                return None

        run_async(work, on_success=lambda v: self._open_about(v),
                  on_error=lambda _e: self._open_about(None))

    def _open_about(self, version_info):
        dlg = AboutDialog(self, aria2_version=version_info)
        dlg.ShowModal()
        dlg.Destroy()

    def _open_manual(self):
        import webbrowser
        webbrowser.open("https://aria2.github.io/manual/en/html/aria2c.html")

    # -- view toggles ---------------------------------------------------

    def _toggle_sidebar(self):
        visible = not self._settings.get("layout", "sidebar_visible", True)
        self._settings.set("layout", "sidebar_visible", visible)
        self._settings.save()
        if visible:
            self._main_splitter.SplitVertically(self._sidebar, self._right_splitter, self._settings.get("layout", "sidebar_width", 220))
        else:
            self._main_splitter.Unsplit(self._sidebar)
        self._update_view_menu_state()

    def _toggle_details(self):
        visible = not self._settings.get("layout", "details_pane_visible", True)
        self._settings.set("layout", "details_pane_visible", visible)
        self._settings.save()
        if visible:
            self._right_splitter.SplitHorizontally(self._download_list, self._details_pane)
        else:
            self._right_splitter.Unsplit(self._details_pane)
        self._update_view_menu_state()

    def _toggle_statusbar(self):
        if self._status_bar.is_visible():
            self._status_bar.hide()
            self._settings.set("general", "show_statusbar", False)
        else:
            self._status_bar.show()
            self._settings.set("general", "show_statusbar", True)
        self._settings.save()
        self._update_view_menu_state()

    def _toggle_toolbar(self):
        visible = not self._settings.get("general", "show_toolbar", True)
        self._settings.set("general", "show_toolbar", visible)
        self._settings.save()
        self._toolbar.Show(visible)
        self.SendSizeEvent()
        self._update_view_menu_state()

    def _toggle_minimal_ui(self):
        minimal = not self._settings.get("general", "minimal_ui", False)
        self._settings.set("general", "minimal_ui", minimal)
        self._settings.save()
        self._apply_minimal_ui_state()

    def _apply_minimal_ui_state(self):
        minimal = self._settings.get("general", "minimal_ui", False)
        tb = self.GetToolBar()
        if minimal:
            if tb:
                tb.Hide()
            self._status_bar.hide()
        else:
            if tb and self._settings.get("general", "show_toolbar", True):
                tb.Show()
            if self._settings.get("general", "show_statusbar", True):
                self._status_bar.show()
        self._update_view_menu_state()
        self.Layout()
        self.SendSizeEvent()

    def _update_view_menu_state(self):
        menubar = self.GetMenuBar()
        if not menubar:
            return
        menubar.Check(ID_TOGGLE_SIDEBAR, self._settings.get("layout", "sidebar_visible", True))
        menubar.Check(ID_TOGGLE_DETAILS, self._settings.get("layout", "details_pane_visible", True))
        menubar.Check(ID_TOGGLE_STATUSBAR, self._settings.get("general", "show_statusbar", True))
        menubar.Check(ID_TOGGLE_TOOLBAR, self._settings.get("general", "show_toolbar", True))
        menubar.Check(ID_TOGGLE_MINIMAL, self._settings.get("general", "minimal_ui", False))

    def _navigate_panels(self, direction):
        visible_panels = [p for p in self._panel_order if p.IsShownOnScreen()]
        if not visible_panels:
            return
        try:
            current = visible_panels.index(wx.Window.FindFocus()) if wx.Window.FindFocus() in visible_panels else self._panel_index
        except ValueError:
            current = self._panel_index
        self._panel_index = (current + direction) % len(visible_panels)
        visible_panels[self._panel_index].SetFocus()

    # -- window lifecycle -------------------------------------------------

    def _hide_to_tray(self):
        if not self._tray:
            if not wx.adv.TaskBarIcon.IsAvailable():
                self.Iconize(True)
                return
            self._tray = SystemTrayIcon(self, self._api)
        self.Hide()

    def _exit_app(self):
        """File -> Exit / tray Exit: really quit, even when the
        hide-to-tray-on-close preference is on."""
        self._force_exit = True
        self.Close(True)

    def _on_close(self, event):
        hide = (self._settings.get("general", "hide_to_tray_on_close", True)
                and not self._force_exit)
        if hide and event.CanVeto():
            self._hide_to_tray()
            event.Veto()
            return

        if self._settings.get("general", "confirm_before_exit", False) and event.CanVeto():
            if wx.MessageBox(_("Exit Goliath?"), _("Confirm Exit"), wx.YES_NO | wx.ICON_QUESTION) != wx.YES:
                self._force_exit = False
                event.Veto()
                return

        self._save_window_state()
        self._refresh_timer.Stop()
        if self._updates:
            self._updates.cancel()
        if self._tray:
            self._tray.RemoveIcon()
            self._tray.Destroy()
        # Graceful aria2 shutdown (session flush + clean RPC close). Kept
        # synchronous but tightly bounded so quitting never hangs the app;
        # aria2 also saves its session every 60s on its own.
        wx.BeginBusyCursor()
        try:
            self._api.stop(timeout=4)
        finally:
            while wx.IsBusy():
                wx.EndBusyCursor()
        self.Destroy()

    def _save_window_state(self):
        self._settings.set("window", "width", self.GetSize().GetWidth())
        self._settings.set("window", "height", self.GetSize().GetHeight())
        self._settings.set("window", "x", self.GetPosition().x)
        self._settings.set("window", "y", self.GetPosition().y)
        self._settings.set("window", "maximized", self.IsMaximized())
        if self._main_splitter.IsSplit():
            self._settings.set("layout", "sidebar_width", self._main_splitter.GetSashPosition())
        self._settings.save()
