"""Per-download speed limits.

``max-download-limit`` and ``max-upload-limit`` are the only throughput
options aria2.changeOption applies without restarting the transfer (see
aria2-manual.txt, "changeOption"), which is why they get a small dedicated
dialog instead of sending the user into the 100-field Properties editor.

Values use aria2's own suffix syntax (K/M); empty means unlimited.
"""

from __future__ import annotations

import re

import wx

from gui.widgets.accessibility import labeled_row, set_accessible_name

# aria2 accepts a bare byte count or a K/M suffix.
_LIMIT_RE = re.compile(r"^\d+[KMkm]?$")


class SpeedLimitDialog(wx.Dialog):
    def __init__(self, parent, current: dict | None = None):
        super().__init__(parent, title=_("Set Speed Limits"),
                         style=wx.DEFAULT_DIALOG_STYLE)
        current = current or {}
        self._original = {
            "max-download-limit": self._display(current.get("max-download-limit")),
            "max-upload-limit": self._display(current.get("max-upload-limit")),
        }

        sizer = wx.BoxSizer(wx.VERTICAL)
        hint = wx.StaticText(self, label=_(
            "Leave a field empty for unlimited. Suffixes K and M are accepted, "
            "for example 500K or 2M."))
        hint.Wrap(360)
        sizer.Add(hint, 0, wx.ALL, 10)

        grid = wx.FlexGridSizer(2, 2, 8, 8)
        grid.AddGrowableCol(1, 1)
        self._down = labeled_row(
            self, grid, _("Maximum download speed"),
            lambda parent: wx.TextCtrl(parent, value=self._original["max-download-limit"]),
            help_text=_("Per-download download speed cap. Empty means unlimited."),
        )
        self._up = labeled_row(
            self, grid, _("Maximum upload speed"),
            lambda parent: wx.TextCtrl(parent, value=self._original["max-upload-limit"]),
            help_text=_("Per-download upload speed cap. Empty means unlimited."),
        )
        sizer.Add(grid, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        btn_sizer = wx.StdDialogButtonSizer()
        ok_btn = wx.Button(self, wx.ID_OK)
        ok_btn.SetDefault()
        btn_sizer.AddButton(ok_btn)
        btn_sizer.AddButton(wx.Button(self, wx.ID_CANCEL))
        btn_sizer.Realize()
        sizer.Add(btn_sizer, 0, wx.ALIGN_RIGHT | wx.ALL, 10)

        self.SetSizerAndFit(sizer)
        self.Bind(wx.EVT_BUTTON, self._on_ok, ok_btn)
        set_accessible_name(ok_btn, _("Apply speed limits"))

    @staticmethod
    def _display(value):
        # aria2 reports "no limit" as 0; show that as an empty field.
        text = str(value or "").strip()
        return "" if text in ("", "0") else text

    def _on_ok(self, event):
        for ctrl, label in ((self._down, _("Maximum download speed")),
                            (self._up, _("Maximum upload speed"))):
            value = ctrl.GetValue().strip()
            if value and not _LIMIT_RE.match(value):
                wx.MessageBox(
                    _("{field} must be a number, optionally followed by K or M.").format(field=label),
                    _("Invalid Speed Limit"), wx.ICON_ERROR)
                ctrl.SetFocus()
                return
        event.Skip()

    def get_changes(self) -> dict:
        """Only the limits the user actually altered, ready for changeOption."""
        values = {
            "max-download-limit": self._down.GetValue().strip(),
            "max-upload-limit": self._up.GetValue().strip(),
        }
        return {name: (value or "0") for name, value in values.items()
                if value != self._original[name]}
