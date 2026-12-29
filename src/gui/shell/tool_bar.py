import wx

from gui.shell.menu_bar import (
    ID_ADD_DOWNLOAD, ID_START_RESUME, ID_PAUSE, ID_STOP_REMOVE, ID_CLEAR_PURGE,
    ID_QUEUE_UP, ID_QUEUE_DOWN, ID_SETTINGS,
)


class ToolBar(wx.ToolBar):
    """Large, accessible action buttons for the current selection, per
    goliath-planning.txt section 2.B."""

    def __init__(self, parent):
        super().__init__(parent, style=wx.TB_HORIZONTAL | wx.TB_FLAT | wx.TB_TEXT)
        self._parent = parent
        self._build()

    def _icon(self, art_id, fallback_art_id=None):
        bmp = wx.ArtProvider.GetBitmap(art_id, wx.ART_TOOLBAR, (24, 24))
        if not bmp.IsOk() and fallback_art_id:
            bmp = wx.ArtProvider.GetBitmap(fallback_art_id, wx.ART_TOOLBAR, (24, 24))
        return bmp

    def _build(self):
        self.SetToolBitmapSize((24, 24))
        self.AddTool(ID_ADD_DOWNLOAD, _("Add"), self._icon(wx.ART_PLUS, wx.ART_NEW), shortHelp=_("Add a new download (URI/Magnet)"))
        self.AddSeparator()
        self.AddTool(ID_START_RESUME, _("Start"), self._icon(wx.ART_GO_FORWARD, wx.ART_EXECUTABLE_FILE), shortHelp=_("Start / resume selected download"))
        self.AddTool(ID_PAUSE, _("Pause"), self._icon(wx.ART_CROSS_MARK, wx.ART_QUESTION), shortHelp=_("Pause selected download"))
        self.AddTool(ID_STOP_REMOVE, _("Remove"), self._icon(wx.ART_DELETE), shortHelp=_("Stop and remove selected download"))
        self.AddTool(ID_CLEAR_PURGE, _("Clear"), self._icon(wx.ART_CLOSE), shortHelp=_("Clear finished/errored download from the list"))
        self.AddSeparator()
        self.AddTool(ID_QUEUE_UP, _("Up"), self._icon(wx.ART_GO_UP), shortHelp=_("Move up in queue"))
        self.AddTool(ID_QUEUE_DOWN, _("Down"), self._icon(wx.ART_GO_DOWN), shortHelp=_("Move down in queue"))
        self.AddStretchableSpace()
        self.AddTool(ID_SETTINGS, _("Settings"), self._icon(wx.ART_TIP), shortHelp=_("Open settings"))
        self.Realize()
