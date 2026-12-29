"""Bottom/side details pane: General / Files / Peers / Servers tabs for the
selected download, per goliath-planning.txt section 2.E.

Empty when nothing is selected (MainWindow collapses the splitter sash in
that case -- see main_window._update_details_visibility).

Threading: every tab's tellStatus/getFiles/getPeers/getServers round trip
runs on a worker thread via core.util.tasks.run_async -- they used to run
inside wx paint/timer handlers and froze the UI whenever the daemon was slow.
Each tab throttles re-fetches of the same GID (the main window polls once a
second) and uses a generation counter so a slow reply for an old selection
can never overwrite the currently shown one.

Editing a download's options is *not* here: it lives in the Properties dialog
(gui/dialogs/properties_dialog.py), which passes ``show_options=True``. The
inline pane is a monitoring surface and a 110-field editor in it would bury
the read-only tabs under tab stops.
"""

from __future__ import annotations

import time

import wx

from core.aria2 import options as aria2_options
from core.aria2.exceptions import Aria2Error
from core.aria2.models import Download, human_size, human_speed
from core.util.tasks import run_async
from gui.widgets.accessibility import labeled_row, set_accessible_name
from gui.widgets.option_editor import OptionDomainNotebook
from gui.widgets.option_groups import download_domains, irrelevant_domains

# Re-fetch the same GID at most this often (main window polls at ~1s).
REFRESH_THROTTLE_SECONDS = 0.9

# aria2.changeOption rejects these outright (aria2-manual.txt, "changeOption"),
# and "gid" is fixed once the download exists -- offering them would only
# produce errors.
UNCHANGEABLE_OPTIONS = (
    "dry-run", "metalink-base-uri", "parameterized-uri", "pause",
    "piece-length", "rpc-save-upload-metadata", "gid",
)


def _download_kind(download: Download) -> str:
    if download.is_torrent:
        return "torrent"
    if download.is_metalink:
        return "metalink"
    return "http"


class DetailsPane(wx.Panel):
    def __init__(self, parent, api, show_options=False):
        super().__init__(parent)
        self._api = api
        self._gid = None
        self._gen = 0
        self._show_options = show_options
        self._options_panel = None
        self._create_ui()

    def _create_ui(self):
        sizer = wx.BoxSizer(wx.VERTICAL)
        self._notebook = wx.Notebook(self)
        set_accessible_name(self._notebook, _("Download details"))

        self._general_panel = _GeneralTab(self._notebook)
        self._files_panel = _FilesTab(self._notebook, self._api, self._get_gid)
        self._peers_panel = _PeersTab(self._notebook, self._api, self._get_gid)
        self._servers_panel = _ServersTab(self._notebook, self._api, self._get_gid)

        self._notebook.AddPage(self._general_panel, _("General"))
        self._notebook.AddPage(self._files_panel, _("Files"))
        self._notebook.AddPage(self._peers_panel, _("Peers"))
        self._notebook.AddPage(self._servers_panel, _("Servers"))
        if self._show_options:
            self._options_panel = _OptionsTab(self._notebook, self._api, self._get_gid)
            self._notebook.AddPage(self._options_panel, _("Options"))

        sizer.Add(self._notebook, 1, wx.EXPAND)
        self.SetSizer(sizer)
        self._notebook.Bind(wx.EVT_NOTEBOOK_PAGE_CHANGED, self._on_page_changed)

    def _on_page_changed(self, event):
        # Switching pages is an explicit user action: bypass the throttle.
        page = self._notebook.GetCurrentPage()
        if hasattr(page, "refresh"):
            page.refresh(force=True)
        event.Skip()

    def _get_gid(self):
        return self._gid

    def show_download(self, gid):
        now = time.monotonic()
        if gid == self._gid and (now - getattr(self, "_last_fetch", 0.0)) < REFRESH_THROTTLE_SECONDS:
            return
        self._gid = gid
        self._last_fetch = now
        if gid is None:
            self._general_panel.clear()
            return
        gen = self._gen = self._gen + 1

        def apply(download):
            if gen != self._gen or gid != self._gid:
                return
            self._general_panel.set_download(download)
            if self._options_panel is not None:
                self._options_panel.set_download_kind(_download_kind(download))
            self.refresh_active_tab()

        def failed(_exc):
            if gen != self._gen or gid != self._gid:
                return
            self._general_panel.set_error(_("Could not load this download's details."))

        run_async(lambda: self._api.get_download(gid), on_success=apply, on_error=failed)

    def refresh_active_tab(self):
        page = self._notebook.GetCurrentPage()
        if hasattr(page, "refresh"):
            page.refresh()

    def has_selection(self):
        return self._gid is not None


class _GeneralTab(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent)
        self._grid = wx.FlexGridSizer(cols=2, hgap=12, vgap=4)
        self._grid.AddGrowableCol(1)
        outer = wx.BoxSizer(wx.VERTICAL)
        outer.Add(self._grid, 0, wx.EXPAND | wx.ALL, 10)
        self.SetSizer(outer)
        self._rows = {}
        for label_key, label in [
            ("gid", _("GID")), ("status", _("Status")), ("dir", _("Save Directory")),
            ("size", _("Size")), ("progress", _("Progress")), ("speed", _("Speed")),
            ("connections", _("Connections")), ("info_hash", _("InfoHash")),
            ("error", _("Error")),
        ]:
            # Read-only fields rather than StaticText: a screen reader can
            # focus them and read the value together with its label.
            self._rows[label_key] = labeled_row(
                self, self._grid, label,
                lambda parent: wx.TextCtrl(parent, style=wx.TE_READONLY),
                help_text=label, right_align=False,
            )

    def clear(self):
        for value in self._rows.values():
            value.SetValue("")
        self.Layout()

    def set_error(self, message):
        self.clear()
        self._rows["status"].SetValue(message)
        self.Layout()

    def set_download(self, d: Download):
        self._rows["gid"].SetValue(d.gid)
        self._rows["status"].SetValue(d.status)
        self._rows["dir"].SetValue(d.dir)
        self._rows["size"].SetValue(f"{human_size(d.completed_length)} / {human_size(d.total_length)}")
        self._rows["progress"].SetValue(f"{d.progress:.1f}%")
        self._rows["speed"].SetValue(f"{_('DL')}: {human_speed(d.download_speed)}   {_('UL')}: {human_speed(d.upload_speed)}")
        self._rows["connections"].SetValue(str(d.connections))
        self._rows["info_hash"].SetValue(d.info_hash or "--")
        self._rows["error"].SetValue(f"{d.error_code}: {d.error_message}" if d.error_code else "--")
        self.Layout()


class _RpcTab(wx.Panel):
    """Base for tabs whose content comes from one RPC call per selection."""

    fetch_delay = REFRESH_THROTTLE_SECONDS

    def __init__(self, parent):
        super().__init__(parent)
        self._req_gen = 0
        self._last_gid = object()   # sentinel != any real gid
        self._last_time = 0.0

    # subclasses implement -------------------------------------------------

    def _fetch(self):
        raise NotImplementedError

    def _apply(self, data):
        raise NotImplementedError

    def _clear(self):
        pass

    def _fetch_error(self):
        return None

    # shared plumbing --------------------------------------------------------

    def do_refresh(self, get_gid, force=False):
        gid = get_gid()
        now = time.monotonic()
        if not force and gid == self._last_gid and (now - self._last_time) < self.fetch_delay:
            return
        self._last_gid = gid
        self._last_time = now
        if not gid:
            self._clear()
            return
        gen = self._req_gen = self._req_gen + 1
        run_async(
            lambda: self._fetch(),
            on_success=lambda data: self._apply_if_current(gen, gid, data),
            on_error=lambda _exc: self._fail_if_current(gen),
        )

    def _current(self, gen, gid):
        return gen == self._req_gen

    def _apply_if_current(self, gen, gid, data):
        if not self._current(gen, gid):
            return
        self._apply(data)

    def _fail_if_current(self, gen):
        if not self._current(gen, None):
            return
        message = self._fetch_error()
        if message:
            self._show_message(message)

    def _show_message(self, message):
        pass


class _FilesTab(_RpcTab):
    def __init__(self, parent, api, get_gid):
        super().__init__(parent)
        self._api = api
        self._get_gid = get_gid
        self._list = wx.ListCtrl(self, style=wx.LC_REPORT | wx.BORDER_SUNKEN)
        set_accessible_name(self._list, _("Files in this download"))
        self._list.InsertColumn(0, _("#"), width=40)
        self._list.InsertColumn(1, _("Path"), width=320)
        self._list.InsertColumn(2, _("Size"), width=90)
        self._list.InsertColumn(3, _("Completed"), width=90)
        try:
            self._list.EnableCheckBoxes(True)
        except AttributeError:
            pass
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self._list, 1, wx.EXPAND | wx.ALL, 4)
        self.SetSizer(sizer)
        self._files = []
        self._suspend_events = False
        self._list.Bind(wx.EVT_LIST_ITEM_CHECKED, self._on_check)
        self._list.Bind(wx.EVT_LIST_ITEM_UNCHECKED, self._on_check)

    def refresh(self, force=False):
        self.do_refresh(self._get_gid, force=force)

    def _fetch(self):
        return self._api.get_files(self._get_gid())

    def _fetch_error(self):
        return None

    def _clear(self):
        self._list.DeleteAllItems()
        self._files = []

    def _apply(self, files):
        self._suspend_events = True
        self._list.DeleteAllItems()
        self._files = files or []
        for f in self._files:
            idx = self._list.InsertItem(self._list.GetItemCount(), f.get("index", ""))
            self._list.SetItem(idx, 1, f.get("path", ""))
            self._list.SetItem(idx, 2, human_size(int(f.get("length", 0) or 0)))
            self._list.SetItem(idx, 3, human_size(int(f.get("completedLength", 0) or 0)))
            try:
                self._list.CheckItem(idx, f.get("selected") == "true")
            except AttributeError:
                pass
        self._suspend_events = False

    def _on_check(self, event):
        if self._suspend_events:
            return
        gid = self._get_gid()
        if not gid:
            return
        selected_indices = [str(i + 1) for i in range(self._list.GetItemCount())
                            if self._list.IsItemChecked(i)]
        options = {"select-file": ",".join(selected_indices) or "1"}
        run_async(
            lambda: self._api.change_option(gid, options),
            on_error=lambda _exc: wx.MessageBox(
                _("Could not change file selection for this download."),
                _("Error"), wx.ICON_ERROR),
        )


class _PeersTab(_RpcTab):
    def __init__(self, parent, api, get_gid):
        super().__init__(parent)
        self._api = api
        self._get_gid = get_gid
        self._list = wx.ListCtrl(self, style=wx.LC_REPORT | wx.BORDER_SUNKEN)
        set_accessible_name(self._list, _("Connected peers"))
        for i, (label, width) in enumerate([
            (_("IP"), 130), (_("Port"), 60), (_("Client"), 90), (_("Down"), 90),
            (_("Up"), 90), (_("Seeder"), 60), (_("Progress"), 80),
        ]):
            self._list.InsertColumn(i, label, width=width)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self._list, 1, wx.EXPAND | wx.ALL, 4)
        self.SetSizer(sizer)

    def refresh(self, force=False):
        self.do_refresh(self._get_gid, force=force)

    def _fetch(self):
        return self._api.get_peers(self._get_gid())

    def _clear(self):
        self._list.DeleteAllItems()

    def _apply(self, peers):
        self._list.DeleteAllItems()
        for p in peers or []:
            idx = self._list.InsertItem(self._list.GetItemCount(), p.get("ip", ""))
            self._list.SetItem(idx, 1, p.get("port", ""))
            self._list.SetItem(idx, 2, p.get("peerId", "")[:16])
            self._list.SetItem(idx, 3, human_speed(int(p.get("downloadSpeed", 0) or 0)))
            self._list.SetItem(idx, 4, human_speed(int(p.get("uploadSpeed", 0) or 0)))
            self._list.SetItem(idx, 5, _("Yes") if p.get("seeder") == "true" else _("No"))
            bitfield = p.get("bitfield", "")
            pct = _bitfield_percent(bitfield)
            self._list.SetItem(idx, 6, f"{pct:.0f}%" if pct is not None else "--")


def _bitfield_percent(bitfield_hex: str):
    if not bitfield_hex:
        return None
    try:
        bits = bin(int(bitfield_hex, 16))[2:]
    except ValueError:
        return None
    if not bits:
        return None
    ones = bits.count("1")
    return (ones / len(bits)) * 100.0


class _ServersTab(_RpcTab):
    def __init__(self, parent, api, get_gid):
        super().__init__(parent)
        self._api = api
        self._get_gid = get_gid
        self._list = wx.ListCtrl(self, style=wx.LC_REPORT | wx.BORDER_SUNKEN)
        set_accessible_name(self._list, _("Connected servers"))
        for i, (label, width) in enumerate([
            (_("File #"), 60), (_("URI"), 260), (_("Current URI"), 260), (_("Speed"), 90),
        ]):
            self._list.InsertColumn(i, label, width=width)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self._list, 1, wx.EXPAND | wx.ALL, 4)
        self.SetSizer(sizer)

    def refresh(self, force=False):
        self.do_refresh(self._get_gid, force=force)

    def _fetch(self):
        return self._api.get_servers(self._get_gid())

    def _clear(self):
        self._list.DeleteAllItems()

    def _apply(self, file_entries):
        self._list.DeleteAllItems()
        for file_entry in file_entries or []:
            for server in file_entry.get("servers", []):
                idx = self._list.InsertItem(self._list.GetItemCount(), str(file_entry.get("index", "")))
                self._list.SetItem(idx, 1, server.get("uri", ""))
                self._list.SetItem(idx, 2, server.get("currentUri", ""))
                self._list.SetItem(idx, 3, human_speed(int(server.get("downloadSpeed", 0) or 0)))


class _OptionsTab(_RpcTab):
    """Per-download options (aria2.getOption/changeOption).

    Presented exactly like the Add Download dialog's Options notebook -- one
    tab per domain, group tree inside, pages built on first view -- so the two
    surfaces behave identically. Domains that cannot apply to this download's
    protocol are dropped, and getOption is only issued once this tab is shown.
    """

    def __init__(self, parent, api, get_gid):
        super().__init__(parent)
        self.fetch_delay = 5.0  # options rarely change under the user's feet
        self._api = api
        self._get_gid = get_gid
        self._notebook = None
        self._baseline = {}
        self._kind = None
        self._built_kind = object()   # sentinel: no notebook built yet
        self._sizer = wx.BoxSizer(wx.VERTICAL)
        self.SetSizer(self._sizer)
        self._placeholder = wx.StaticText(self, label=_("Select a download to view its options."))
        self._placeholder.Wrap(400)
        self._apply_btn = wx.Button(self, label=_("Apply Changes"))
        set_accessible_name(self._apply_btn, _("Apply per-download option changes"))
        self._apply_btn.Bind(wx.EVT_BUTTON, self._on_apply)
        self._apply_btn.Hide()
        self._sizer.Add(self._placeholder, 0, wx.ALL, 10)
        self._sizer.Add(self._apply_btn, 0, wx.ALIGN_RIGHT | wx.ALL, 6)

    def set_download_kind(self, kind):
        """Called with "http"/"torrent"/"metalink" once tellStatus lands, so the
        notebook can drop the domains this download can never use."""
        if kind == self._kind:
            return
        self._kind = kind
        # The type can arrive after the tab was already shown (tellStatus and
        # getOption race); rebuild instead of waiting out the 5s throttle.
        if self._notebook is not None:
            self.refresh(force=True)

    def refresh(self, force=False):
        self.do_refresh(self._get_gid, force=force)

    def _fetch(self):
        return self._api.get_option(self._get_gid())

    def _fetch_error(self):
        return _("Could not load options for this download.")

    def _clear(self):
        self._destroy_content()
        self._placeholder.SetLabel(_("Select a download to view its options."))
        self._placeholder.Show()
        self._apply_btn.Hide()
        self.Layout()

    def _show_message(self, message):
        self._destroy_content()
        self._placeholder.SetLabel(message)
        self._placeholder.Show()
        self._apply_btn.Hide()
        self.Layout()

    def _destroy_content(self):
        if self._notebook is not None:
            self._sizer.Detach(self._notebook)
            self._notebook.Destroy()
            self._notebook = None
        self._built_kind = object()

    def _apply(self, current):
        self._baseline = {**aria2_options.default_values(), **dict(current)}
        # Rebuild only when the visible domain set changes; otherwise merge the
        # fresh values into the existing controls so periodic refreshes never
        # discard what the user is editing.
        if self._notebook is not None and self._built_kind == self._kind:
            self._notebook.set_values(self._baseline, only_clean=True)
            self.Layout()
            return

        self._destroy_content()
        self._placeholder.Hide()
        domains = download_domains(exclude=UNCHANGEABLE_OPTIONS,
                                   exclude_domains=irrelevant_domains(self._kind))
        self._notebook = OptionDomainNotebook(
            self, domains, values=self._baseline,
            accessible_name=_("Per-download option categories"))
        self._built_kind = self._kind
        self._sizer.Insert(0, self._notebook, 1, wx.EXPAND | wx.ALL, 4)
        self._apply_btn.Show()
        self.Layout()

    def _on_apply(self, event):
        gid = self._get_gid()
        if not gid or self._notebook is None:
            return
        changed = self._notebook.get_changed_values(self._baseline)
        if not changed:
            return
        rpc_options = aria2_options.build_rpc_options(changed)
        self._apply_btn.Disable()
        run_async(
            lambda: self._api.change_option(gid, rpc_options),
            on_success=self._on_applied,
            on_error=self._on_apply_failed,
        )

    def _on_applied(self, _result):
        if self._notebook is not None:
            self._baseline.update(self._notebook.get_values())
        self._apply_btn.Enable()
        wx.MessageBox(_("Options updated."), _("Options"), wx.ICON_INFORMATION)

    def _on_apply_failed(self, exc):
        self._apply_btn.Enable()
        wx.MessageBox(str(exc), _("Error"), wx.ICON_ERROR)
