"""File -> Add New Download / Add Torrent / Add Metalink, per
goliath-planning.txt section 3 ("The Add Dialog").

Layout: a Source section (URIs, one per line, treated as mirrors of the same
resource -- or a torrent/metalink file picker), a Destination row, then an
Options notebook with one tab per named domain (Basic, Connections, HTTP,
FTP/SFTP, BitTorrent, Metalink). Domains with several groups of options show
a prefs-style group tree inside the tab (see
gui/widgets/option_editor.OptionDomainNotebook), so navigation is by name --
never "1/2/3" page numbers. Accessibility follows XPad's settings panels:
right-aligned labels, controls named after their label, and checkboxes that
carry their own label text.

The options shown here *override* aria2's globals for this download only, so
the current global values are pulled in as the starting point -- but lazily:
the getGlobalOption round trip only happens the first time the user actually
touches the Options notebook, so merely adding a URI and pressing Add costs
no extra RPC.

Submitting runs on a background thread (core/util/tasks.py) so the UI never
blocks waiting for aria2's addUri/addTorrent/addMetalink reply.
"""

from __future__ import annotations

import wx

from core.aria2 import options as aria2_options
from core.util.tasks import run_async
from gui.widgets.accessibility import set_accessible_name
from gui.widgets.option_editor import OptionDomainNotebook
from gui.widgets.option_groups import download_domains, irrelevant_domains

MODE_URI = "uri"
MODE_TORRENT = "torrent"
MODE_METALINK = "metalink"

# "dir" has its own Destination row with a folder picker, so it is kept out of
# the Options notebook instead of appearing twice.
DEDICATED_OPTIONS = ("dir",)

# A plain URI may still turn out to be a magnet link or a .torrent, so only an
# explicitly chosen torrent file lets us rule a protocol's options out.
MODE_DOWNLOAD_KIND = {
    MODE_URI: None,
    MODE_TORRENT: "torrent",
    MODE_METALINK: "metalink",
}


class AddDownloadDialog(wx.Dialog):
    def __init__(self, parent, api, mode=MODE_URI, default_dir=""):
        title = {
            MODE_URI: _("Add New Download"),
            MODE_TORRENT: _("Add Torrent File"),
            MODE_METALINK: _("Add Metalink File"),
        }[mode]
        super().__init__(parent, title=title, size=(760, 620),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self._api = api
        self._mode = mode
        self._default_dir = default_dir
        self._file_path = None
        self._submitting = False
        self._globals_requested = False
        self._create_ui()

    # -- UI construction ---------------------------------------------------------

    def _create_ui(self):
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self._build_source_box(), 0, wx.EXPAND | wx.ALL, 10)
        sizer.Add(self._build_destination_box(), 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)
        sizer.Add(self._build_options_box(), 1, wx.EXPAND | wx.ALL, 10)

        btn_sizer = wx.StdDialogButtonSizer()
        self._ok_btn = wx.Button(self, wx.ID_OK, _("Add"))
        self._ok_btn.SetDefault()
        cancel_btn = wx.Button(self, wx.ID_CANCEL)
        btn_sizer.AddButton(self._ok_btn)
        btn_sizer.AddButton(cancel_btn)
        btn_sizer.Realize()
        sizer.Add(btn_sizer, 0, wx.ALIGN_RIGHT | wx.ALL, 10)

        self.SetSizer(sizer)
        self.Bind(wx.EVT_BUTTON, self._on_ok, self._ok_btn)

    def _build_source_box(self):
        box = wx.StaticBoxSizer(wx.VERTICAL, self, _("Source"))
        parent = box.GetStaticBox()
        if self._mode == MODE_URI:
            label = wx.StaticText(parent, label=_(
                "URIs (one per line; several lines are treated as mirrors of the same file):"))
            box.Add(label, 0, wx.ALL, 8)
            self._uri_text = wx.TextCtrl(parent, style=wx.TE_MULTILINE)
            set_accessible_name(
                self._uri_text, _("Download URIs"),
                _("Enter one URI per line. HTTP, FTP, SFTP and magnet links are supported."))
            self._uri_text.SetMinSize((-1, 90))
            box.Add(self._uri_text, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        else:
            name = _("Torrent file") if self._mode == MODE_TORRENT else _("Metalink file")
            row = wx.BoxSizer(wx.HORIZONTAL)
            label = wx.StaticText(parent, label=f"{name}:")
            self._file_text = wx.TextCtrl(parent, style=wx.TE_READONLY)
            set_accessible_name(self._file_text, name, name)
            browse_btn = wx.Button(parent, label=_("Browse..."))
            set_accessible_name(browse_btn, _("Browse for {name}").format(name=name))
            browse_btn.Bind(wx.EVT_BUTTON, self._on_browse)
            row.Add(label, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
            row.Add(self._file_text, 1, wx.EXPAND | wx.RIGHT, 6)
            row.Add(browse_btn, 0)
            box.Add(row, 0, wx.EXPAND | wx.ALL, 8)
        return box

    def _build_destination_box(self):
        box = wx.StaticBoxSizer(wx.VERTICAL, self, _("Destination"))
        parent = box.GetStaticBox()
        row = wx.BoxSizer(wx.HORIZONTAL)
        label = wx.StaticText(parent, label=_("Save to folder:"))
        self._dir_text = wx.TextCtrl(parent, value=self._default_dir)
        set_accessible_name(self._dir_text, _("Save to folder"),
                            _("Folder this download is saved into."))
        browse = wx.Button(parent, label=_("Browse..."))
        set_accessible_name(browse, _("Browse for save folder"))
        browse.Bind(wx.EVT_BUTTON, self._on_browse_dir)
        row.Add(label, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        row.Add(self._dir_text, 1, wx.EXPAND | wx.RIGHT, 6)
        row.Add(browse, 0)
        box.Add(row, 0, wx.EXPAND | wx.ALL, 8)
        return box

    def _build_options_box(self):
        box = wx.StaticBoxSizer(wx.VERTICAL, self, _("Options"))
        parent = box.GetStaticBox()
        hint = wx.StaticText(parent, label=_(
            "These override the global defaults from Settings for this download only."))
        box.Add(hint, 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)

        kind = MODE_DOWNLOAD_KIND[self._mode]
        domains = download_domains(exclude=DEDICATED_OPTIONS,
                                   exclude_domains=irrelevant_domains(kind))
        self._baseline = aria2_options.default_values()
        self._notebook = OptionDomainNotebook(
            parent, domains, values=self._baseline,
            accessible_name=_("Download option categories"))
        self._notebook.Bind(wx.EVT_SET_FOCUS, self._on_options_focus)
        self._notebook.Bind(wx.EVT_NOTEBOOK_PAGE_CHANGED, self._on_options_focus)

        box.Add(self._notebook, 1, wx.EXPAND | wx.ALL, 6)
        return box

    def _on_options_focus(self, event):
        self._load_globals_once()
        event.Skip()

    def _load_globals_once(self):
        """Fetch the live global options the first time the user shows interest
        in the Options notebook -- they are the baseline these fields override."""
        if self._globals_requested or self._api is None:
            return
        self._globals_requested = True
        run_async(lambda: self._api.get_global_option(), on_success=self._apply_globals,
                  on_error=lambda _exc: None)

    def _apply_globals(self, live):
        if not self or not isinstance(live, dict):
            return
        self._baseline.update(live)
        self._notebook.set_values(live, only_clean=True)

    # -- pickers -------------------------------------------------------------------

    def _on_browse(self, event):
        wildcard = (_("Torrent files (*.torrent)|*.torrent") if self._mode == MODE_TORRENT
                    else _("Metalink files (*.metalink;*.meta4)|*.metalink;*.meta4"))
        dlg = wx.FileDialog(self, _("Choose a file"),
                            wildcard=f"{wildcard}|{_('All files')} (*.*)|*.*",
                            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
        if dlg.ShowModal() == wx.ID_OK:
            self._file_path = dlg.GetPath()
            self._file_text.SetValue(self._file_path)
        dlg.Destroy()

    def _on_browse_dir(self, event):
        dlg = wx.DirDialog(self, _("Choose a save directory"))
        if dlg.ShowModal() == wx.ID_OK:
            self._dir_text.SetValue(dlg.GetPath())
        dlg.Destroy()

    # -- submit ---------------------------------------------------------------------

    def _build_options(self):
        # Only fields the user actually changed away from the global defaults
        # are sent: echoing every global back would pin this download to the
        # values that happened to be current when the dialog opened.
        options = {k: v for k, v in self._notebook.get_changed_values(self._baseline).items()
                   if v not in (None, "")}
        save_dir = self._dir_text.GetValue().strip()
        if save_dir:
            options["dir"] = save_dir
        return aria2_options.build_rpc_options(options)

    def _validate(self):
        if self._mode == MODE_URI:
            if not self._uri_text.GetValue().strip():
                return _("Enter at least one URI.")
            return None
        if not self._file_path:
            return (_("Choose a torrent file.") if self._mode == MODE_TORRENT
                    else _("Choose a metalink file."))
        return None

    def _submit(self):
        options = self._build_options()
        if self._mode == MODE_URI:
            uris = [line.strip() for line in self._uri_text.GetValue().splitlines() if line.strip()]
            work = lambda: self._api.add_uris(uris, options=options)  # noqa: E731
        elif self._mode == MODE_TORRENT:
            path = self._file_path
            work = lambda: self._api.add_torrent_file(path, options=options)  # noqa: E731
        else:
            path = self._file_path
            work = lambda: self._api.add_metalink_file(path, options=options)  # noqa: E731

        self._submitting = True
        self._ok_btn.Disable()
        wx.BeginBusyCursor()
        run_async(work, on_success=self._on_submit_success, on_error=self._on_submit_error)

    def _on_submit_success(self, _gid):
        if not self:
            return
        self._end_busy_cursor()
        self.EndModal(wx.ID_OK)

    def _on_submit_error(self, exc):
        if not self:
            return
        self._submitting = False
        self._ok_btn.Enable()
        self._end_busy_cursor()
        wx.MessageBox(str(exc), _("Error"), wx.ICON_ERROR)

    @staticmethod
    def _end_busy_cursor():
        while wx.IsBusy():
            wx.EndBusyCursor()

    def _on_ok(self, event):
        if self._submitting:
            return
        error = self._validate()
        if error:
            wx.MessageBox(error, _("Add Download"), wx.ICON_WARNING)
            return
        self._submit()
