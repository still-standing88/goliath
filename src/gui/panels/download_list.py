"""The main download list -- a virtual wx.ListCtrl driven entirely by
Download models (core/aria2/models.py), refreshed by MainWindow's poll
timer / notification bridge. See goliath-planning.txt section 2.D for the
column set this implements.
"""

from __future__ import annotations

import wx

from core.aria2.models import Download
from gui.widgets.accessibility import set_accessible_name

# Column label/width specs are built lazily inside _column_specs() (needs
# the real _() gettext catalog installed, which only happens after
# core.util.i18n.install_language() runs -- see app.py).


class DownloadListPanel(wx.ListCtrl):
    def __init__(self, parent, on_selection_changed=None, on_activate=None, on_context_menu=None):
        # Multi-select is required for Select All and the batch context-menu
        # actions (pause/remove several downloads); the old LC_SINGLE_SEL
        # style silently broke both.
        super().__init__(parent, style=wx.LC_REPORT | wx.LC_VIRTUAL | wx.BORDER_SUNKEN)
        set_accessible_name(self, _("Downloads"))
        self._downloads: list[Download] = []
        self._columns: list[str] = []
        self._on_selection_changed = on_selection_changed
        self._on_activate = on_activate
        self._on_context_menu = on_context_menu
        self._sort_key = "name"
        self._sort_ascending = True
        # Prebuilt row attributes: OnGetItemAttr runs per visible cell per
        # repaint, so allocating attr objects there used to churn.
        self._attr_error = self._make_attr((200, 40, 40))
        self._attr_complete = self._make_attr((40, 140, 40))
        self._attr_paused = self._make_attr((120, 120, 120))

        self.Bind(wx.EVT_LIST_ITEM_SELECTED, self._on_item_selected)
        self.Bind(wx.EVT_LIST_ITEM_DESELECTED, self._on_item_selected)
        self.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self._on_item_activated)
        self.Bind(wx.EVT_LIST_COL_CLICK, self._on_col_click)
        self.Bind(wx.EVT_CONTEXT_MENU, self._on_context)
        self.Bind(wx.EVT_LIST_ITEM_RIGHT_CLICK, self._on_context)

    @staticmethod
    def _make_attr(rgb):
        attr = wx.ItemAttr()
        attr.SetTextColour(wx.Colour(*rgb))
        return attr

    def _column_specs(self):
        return {
            "name": (_("Name"), 280),
            "size": (_("Size"), 90),
            "progress": (_("Progress"), 130),
            "status": (_("Status"), 90),
            "speed": (_("Speed"), 90),
            "eta": (_("ETA"), 80),
            "peers": (_("Peers/Seeds"), 100),
        }

    def set_columns(self, columns: list[str]):
        self._columns = columns
        self.ClearAll()
        specs = self._column_specs()
        for i, col in enumerate(columns):
            label, width = specs.get(col, (col.title(), 100))
            self.InsertColumn(i, label, width=width)

    def set_downloads(self, downloads: list[Download]):
        selected_gid = self.get_selected_gid()
        downloads = self._sorted(downloads)
        self._downloads = downloads
        self.SetItemCount(len(downloads))
        if selected_gid:
            for i, d in enumerate(downloads):
                if d.gid == selected_gid:
                    self.Select(i)
                    self.Focus(i)
                    break
        self.Refresh()

    def _sorted(self, downloads):
        key = self._sort_key

        def sort_value(d: Download):
            if key == "name":
                return d.name.lower()
            if key == "size":
                return d.total_length
            if key == "progress":
                return d.progress
            if key == "status":
                return d.status
            if key == "speed":
                return d.download_speed
            if key == "eta":
                return d.eta_seconds if d.eta_seconds is not None else float("inf")
            return d.name.lower()

        return sorted(downloads, key=sort_value, reverse=not self._sort_ascending)

    def get_selected_gid(self):
        idx = self.GetFirstSelected()
        if idx == -1 or idx >= len(self._downloads):
            return None
        return self._downloads[idx].gid

    def get_selected_gids(self):
        gids = []
        idx = self.GetFirstSelected()
        while idx != -1:
            if idx < len(self._downloads):
                gids.append(self._downloads[idx].gid)
            idx = self.GetNextSelected(idx)
        return gids

    def get_download(self, gid):
        for d in self._downloads:
            if d.gid == gid:
                return d
        return None

    # -- wx.LC_VIRTUAL callbacks --------------------------------------------

    def OnGetItemText(self, row, col):
        if row >= len(self._downloads):
            return ""
        d = self._downloads[row]
        col_name = self._columns[col] if col < len(self._columns) else ""
        if col_name == "name":
            return d.name
        if col_name == "size":
            return d.size_display
        if col_name == "progress":
            return f"{d.progress:.1f}%"
        if col_name == "status":
            return self._status_display(d)
        if col_name == "speed":
            return d.speed_display
        if col_name == "eta":
            return d.eta_display
        if col_name == "peers":
            return str(d.num_seeders) if d.is_torrent else str(d.connections)
        return ""

    def _status_display(self, d: Download):
        mapping = {
            "active": _("Active"), "waiting": _("Waiting"), "paused": _("Paused"),
            "error": _("Error"), "complete": _("Complete"), "removed": _("Removed"),
        }
        return mapping.get(d.status, d.status)

    def OnGetItemAttr(self, row):
        if row >= len(self._downloads):
            return None
        d = self._downloads[row]
        if d.is_error:
            return self._attr_error
        if d.is_complete:
            return self._attr_complete
        if d.is_paused:
            return self._attr_paused
        return None

    # -- events -----------------------------------------------------------

    def _on_item_selected(self, event):
        if self._on_selection_changed:
            self._on_selection_changed(self.get_selected_gid())
        event.Skip()

    def _on_item_activated(self, event):
        if self._on_activate:
            self._on_activate(self.get_selected_gid())
        event.Skip()

    def _on_col_click(self, event):
        col = event.GetColumn()
        if col < 0 or col >= len(self._columns):
            return
        key = self._columns[col]
        if self._sort_key == key:
            self._sort_ascending = not self._sort_ascending
        else:
            self._sort_key = key
            self._sort_ascending = True
        self.set_downloads(self._downloads)

    def _on_context(self, event):
        if self._on_context_menu:
            self._on_context_menu(self.get_selected_gids())
