import wx
import wx.adv

from app_info import APP_NAME
from core.aria2.models import human_speed
from core.util.tasks import run_async


class SystemTrayIcon(wx.adv.TaskBarIcon):
    """Taskbar icon (task requirement #5): live speed tooltip + quick
    actions, shown when the main window is hidden/minimized to tray."""

    def __init__(self, frame, api=None):
        super().__init__()
        self._frame = frame
        self._api = api
        self._create_icon()
        self.Bind(wx.adv.EVT_TASKBAR_LEFT_DCLICK, self._on_show)
        self.Bind(wx.adv.EVT_TASKBAR_RIGHT_UP, self._on_right_click)
        self._tooltip_timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self._on_tick, self._tooltip_timer)
        self._stat_in_flight = False
        self._tooltip_timer.Start(2000)

    def _create_icon(self):
        bmp = wx.Bitmap(16, 16)
        dc = wx.MemoryDC(bmp)
        dc.SetBackground(wx.Brush(wx.Colour(0, 120, 212)))
        dc.Clear()
        dc.SetTextForeground(wx.WHITE)
        font = wx.Font(9, wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_BOLD)
        dc.SetFont(font)
        dc.DrawText("G", 4, 0)
        dc.SelectObject(wx.NullBitmap)
        # wx.adv.TaskBarIcon has no GetIcon() to read back later (only
        # SetIcon), so keep our own reference instead of trying to fetch it.
        self._icon = wx.Icon(bmp)
        self.SetIcon(self._icon, APP_NAME)

    def _on_tick(self, event):
        # The getGlobalStat RPC runs on a worker thread (it used to run on
        # the UI thread every 2s and froze the tray/app whenever the daemon
        # was slow); ticks are skipped while one is still in flight.
        if not self._api or self._stat_in_flight:
            return
        self._stat_in_flight = True

        def apply(stat):
            self._stat_in_flight = False
            if not self._frame:
                return
            tooltip = (f"{APP_NAME}\n{_('DL')}: {human_speed(stat.download_speed)}  "
                       f"{_('UL')}: {human_speed(stat.upload_speed)}")
            self.SetIcon(self._icon, tooltip)

        def fail(_exc):
            self._stat_in_flight = False
            if not self._frame:
                return
            self.SetIcon(self._icon, f"{APP_NAME}\n{_('Disconnected from aria2')}")

        run_async(lambda: self._api.get_global_stat(), on_success=apply, on_error=fail)

    def _create_menu(self):
        menu = wx.Menu()
        show_item = menu.Append(wx.ID_ANY, _("Hide Goliath") if self._frame.IsShown() else _("Show Goliath"))
        self.Bind(wx.EVT_MENU, self._on_toggle, show_item)
        if self._api:
            menu.AppendSeparator()
            pause_item = menu.Append(wx.ID_ANY, _("Pause All"))
            resume_item = menu.Append(wx.ID_ANY, _("Resume All"))
            self.Bind(wx.EVT_MENU,
                      lambda e: run_async(lambda: self._api.pause_all()), pause_item)
            self.Bind(wx.EVT_MENU,
                      lambda e: run_async(lambda: self._api.resume_all()), resume_item)
        menu.AppendSeparator()
        exit_item = menu.Append(wx.ID_EXIT, _("Exit"))
        self.Bind(wx.EVT_MENU, self._on_exit, exit_item)
        return menu

    def _on_right_click(self, event):
        menu = self._create_menu()
        self.PopupMenu(menu)
        menu.Destroy()

    def _on_toggle(self, event):
        if self._frame.IsShown():
            self._frame._hide_to_tray()
        else:
            self._on_show(event)

    def _on_show(self, event):
        if self._frame:
            self._frame.Iconize(False)
            self._frame.Show(True)
            self._frame.Raise()

    def _on_exit(self, event):
        if self._frame:
            # Not Close(): the frame's close handler hides to tray when that
            # preference is on, which would make tray Exit a no-op.
            self._frame._exit_app()

    def RemoveIcon(self):
        self._tooltip_timer.Stop()
        self._frame = None
        super().RemoveIcon()
