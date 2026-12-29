import wx
from core.aria2.models import human_speed


class StatusBar:
    """Global state footer, per goliath-planning.txt section 2.F: overall
    DL/UL speed, active/waiting/stopped counts, and RPC connection state."""

    _instance = None

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self._bar = None
        self._fields = {}

    def create(self, parent):
        self._bar = wx.StatusBar(parent, style=wx.STB_SIZEGRIP)
        self._bar.SetFieldsCount(5)
        self._bar.SetStatusWidths([-2, 140, 140, 220, 140])
        self._fields = {
            "status": 0,
            "download_speed": 1,
            "upload_speed": 2,
            "counts": 3,
            "connection": 4,
        }
        return self._bar

    def get_bar(self):
        return self._bar

    def update_status(self, text):
        if self._bar:
            self._bar.SetStatusText(text, self._fields.get("status", 0))

    def update_global_stat(self, global_stat):
        if not self._bar:
            return
        self._bar.SetStatusText(_("DL: {speed}").format(speed=human_speed(global_stat.download_speed)), self._fields["download_speed"])
        self._bar.SetStatusText(_("UL: {speed}").format(speed=human_speed(global_stat.upload_speed)), self._fields["upload_speed"])
        self._bar.SetStatusText(
            _("Active: {a}  Waiting: {w}  Stopped: {s}").format(
                a=global_stat.num_active, w=global_stat.num_waiting, s=global_stat.num_stopped
            ),
            self._fields["counts"],
        )

    def update_connection(self, connected):
        if not self._bar:
            return
        text = _("\U0001F7E2 Connected") if connected else _("\U0001F534 Disconnected")
        self._bar.SetStatusText(text, self._fields["connection"])

    def show(self):
        if self._bar:
            self._bar.Show()

    def hide(self):
        if self._bar:
            self._bar.Hide()

    def is_visible(self):
        return bool(self._bar and self._bar.IsShown())
