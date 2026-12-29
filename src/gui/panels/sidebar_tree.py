"""Left-hand treeview: status filters (All/Active/Waiting/Stopped) and
protocol/category filters (HTTP-FTP/BitTorrent/Metalink), per
goliath-planning.txt section 2.C. Selecting a node calls back with
(status_filter, category_filter).
"""

from __future__ import annotations

import wx

from core.aria2.models import FILTER_ACTIVE, FILTER_ALL, FILTER_STOPPED, FILTER_WAITING
from gui.widgets.accessibility import set_accessible_name

CATEGORY_ALL = "all"
CATEGORY_HTTP_FTP = "http_ftp"
CATEGORY_BITTORRENT = "bittorrent"
CATEGORY_METALINK = "metalink"


class SidebarTree(wx.TreeCtrl):
    def __init__(self, parent, on_filter_changed=None):
        super().__init__(
            parent,
            style=wx.TR_DEFAULT_STYLE | wx.TR_SINGLE | wx.TR_HAS_BUTTONS | wx.TR_HIDE_ROOT | wx.TR_FULL_ROW_HIGHLIGHT,
        )
        set_accessible_name(self, _("Filters"))
        self._on_filter_changed = on_filter_changed
        self._counts = {}
        self._build()
        self.Bind(wx.EVT_TREE_SEL_CHANGED, self._on_sel_changed)

    def _build(self):
        root = self.AddRoot(_("Filters"))

        self._status_nodes = {}
        status_root = self.AppendItem(root, _("Status"))
        self._status_nodes[FILTER_ALL] = self.AppendItem(status_root, _("All Downloads"))
        self._status_nodes[FILTER_ACTIVE] = self.AppendItem(status_root, _("Active"))
        self._status_nodes[FILTER_WAITING] = self.AppendItem(status_root, _("Waiting / Paused"))
        self._status_nodes[FILTER_STOPPED] = self.AppendItem(status_root, _("Stopped / Completed / Errored"))

        self._category_nodes = {}
        category_root = self.AppendItem(root, _("Type"))
        self._category_nodes[CATEGORY_HTTP_FTP] = self.AppendItem(category_root, _("HTTP / FTP"))
        self._category_nodes[CATEGORY_BITTORRENT] = self.AppendItem(category_root, _("BitTorrent"))
        self._category_nodes[CATEGORY_METALINK] = self.AppendItem(category_root, _("Metalink"))

        self._node_to_filter = {v: ("status", k) for k, v in self._status_nodes.items()}
        self._node_to_filter.update({v: ("category", k) for k, v in self._category_nodes.items()})

        self.Expand(status_root)
        self.Expand(category_root)
        self.SelectItem(self._status_nodes[FILTER_ALL])

    def _on_sel_changed(self, event):
        item = event.GetItem()
        kind_key = self._node_to_filter.get(item)
        if not kind_key or self._on_filter_changed is None:
            return
        kind, key = kind_key
        if kind == "status":
            self._on_filter_changed(status_filter=key, category_filter=None)
        else:
            self._on_filter_changed(status_filter=None, category_filter=key)

    def set_status_count(self, status_filter: str, count: int):
        node = self._status_nodes.get(status_filter)
        if not node:
            return
        base = {
            FILTER_ALL: _("All Downloads"),
            FILTER_ACTIVE: _("Active"),
            FILTER_WAITING: _("Waiting / Paused"),
            FILTER_STOPPED: _("Stopped / Completed / Errored"),
        }[status_filter]
        self.SetItemText(node, f"{base} ({count})")
