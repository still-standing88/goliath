"""Download Properties: the details tabs plus the per-download Options editor.

This is the only place a download's options can be edited after it exists
(aria2.getOption/changeOption). The Settings dialog edits aria2's *global*
defaults, which aria2 uses only as a template for new downloads, and the Add
Download dialog's overrides are fixed at creation time -- so neither can
retarget a queued or running transfer.

The pane is reused as-is; only ``show_options=True`` distinguishes it from
the inline monitoring pane in the main window.
"""

from __future__ import annotations

import wx

from gui.panels.details_pane import DetailsPane


class PropertiesDialog(wx.Dialog):
    def __init__(self, parent, api, gid):
        super().__init__(parent, title=_("Download Properties"), size=(820, 620),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        sizer = wx.BoxSizer(wx.VERTICAL)
        self._pane = DetailsPane(self, api, show_options=True)
        self._pane.show_download(gid)
        sizer.Add(self._pane, 1, wx.EXPAND | wx.ALL, 4)

        close_btn = wx.Button(self, wx.ID_CLOSE)
        close_btn.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_OK))
        close_btn.SetDefault()
        sizer.Add(close_btn, 0, wx.ALIGN_RIGHT | wx.ALL, 6)
        self.SetSizer(sizer)
