"""Global settings window, per goliath-planning.txt section 4.

Layout and accessibility follow XPad's settings dialog
(xpad-src/src/gui/dialogs/settings_dialog.py): a category tree on the left,
a panel area on the right where exactly one small panel is visible at a
time, and Apply/OK/Cancel/Reset along the bottom. Categories are named --
never numbered -- and every option group is small enough to read without
scrolling.

The aria2 sections are generated from core/aria2/option_catalog.py through
gui/widgets/option_groups.py, which places every option in a named domain
(Basic, Connections, HTTP, FTP/SFTP, BitTorrent, Metalink, Advanced,
Logging & RPC) and a named group inside it (Authentication, Timeouts &
Retries, Seeding & Upload, ...). Goliath's own settings (language, theme,
tray behavior, daemon/RPC) are hand-built panels in the same style.

All aria2 RPC access is asynchronous (core/util/tasks.py): live global
options are fetched off-thread after construction and merged into untouched
controls only; Apply pushes changed options to the daemon off-thread.
"""

from __future__ import annotations

import wx

from core.aria2 import options as aria2_options
from core.config.settings import Settings
from core.util.functions import restart_app, set_restart_flag
from core.util.i18n import SUPPORTED_LANGUAGES
from core.util.tasks import run_async
from gui.widgets.accessibility import add_spacer_cell, labeled_row, set_accessible_name
from gui.widgets.option_editor import OptionGroupPanel
from gui.widgets.option_groups import global_domains


class SettingsDialog(wx.Dialog):
    def __init__(self, parent, api=None, on_change=None):
        super().__init__(parent, title=_("Settings"), size=(880, 620),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self._settings = Settings.get_instance()
        self._api = api
        self._on_change = on_change
        self._snapshot = self._settings.get_all()
        self._panels = []            # every panel in the right-hand area
        self._goliath_panels = []    # panels with load_settings()/apply_changes()
        self._option_panels = []     # OptionGroupPanels (aria2 catalog)
        self._panel_map = {}         # tree item -> panel
        self._language_changed = False
        self._baseline = {**aria2_options.default_values(),
                          **self._settings.get_category("aria2_options")}
        self._create_ui()
        self._load_live_options_async()

    # -- UI construction --------------------------------------------------------

    def _create_ui(self):
        main_sizer = wx.BoxSizer(wx.VERTICAL)
        splitter = wx.SplitterWindow(self, style=wx.SP_LIVE_UPDATE)

        self._tree = wx.TreeCtrl(
            splitter, style=wx.TR_DEFAULT_STYLE | wx.TR_SINGLE | wx.TR_HAS_BUTTONS)
        set_accessible_name(self._tree, _("Settings categories"))
        area = wx.Panel(splitter)
        self._area_sizer = wx.BoxSizer(wx.VERTICAL)
        area.SetSizer(self._area_sizer)
        self._area = area

        root = self._tree.AddRoot(_("Settings"))

        app_item = self._tree.AppendItem(root, _("Application"))
        first_item = self._add_panel(app_item, _("General"),
                                     _GeneralPanel(area, self._settings, self._on_language_changed),
                                     goliath=True)
        self._add_panel(app_item, _("Behavior"), _BehaviorPanel(area, self._settings), goliath=True)
        self._add_panel(app_item, _("Interface"), _InterfacePanel(area, self._settings), goliath=True)

        daemon_item = self._tree.AppendItem(root, _("aria2 Daemon"))
        self._add_panel(daemon_item, _("Process"), _ProcessPanel(area, self._settings), goliath=True)

        downloads_item = self._tree.AppendItem(root, _("Download Options"))
        values = dict(self._baseline)
        for domain_title, groups in global_domains():
            domain_item = self._tree.AppendItem(downloads_item, domain_title)
            for group_title, entries in groups:
                panel = OptionGroupPanel(area, entries, values=values)
                self._add_panel(domain_item, group_title, panel)
                self._option_panels.append(panel)

        splitter.SplitVertically(self._tree, area, 230)
        splitter.SetMinimumPaneSize(180)
        main_sizer.Add(splitter, 1, wx.EXPAND)

        btn_sizer = wx.BoxSizer(wx.HORIZONTAL)
        apply_btn = wx.Button(self, wx.ID_APPLY, _("Apply"))
        ok_btn = wx.Button(self, wx.ID_OK, _("OK"))
        cancel_btn = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        reset_btn = wx.Button(self, wx.ID_RESET, _("Reset"))
        btn_sizer.Add(apply_btn, 0, wx.RIGHT, 5)
        btn_sizer.Add(ok_btn, 0, wx.RIGHT, 5)
        btn_sizer.Add(cancel_btn, 0, wx.RIGHT, 5)
        btn_sizer.Add(reset_btn)
        main_sizer.Add(btn_sizer, 0, wx.ALL | wx.ALIGN_RIGHT, 8)

        self.SetSizer(main_sizer)
        ok_btn.SetDefault()

        self._tree.Bind(wx.EVT_TREE_SEL_CHANGED, self._on_tree_sel_changed)
        self.Bind(wx.EVT_BUTTON, self._on_apply, apply_btn)
        self.Bind(wx.EVT_BUTTON, self._on_ok, ok_btn)
        self.Bind(wx.EVT_BUTTON, self._on_cancel, cancel_btn)
        self.Bind(wx.EVT_BUTTON, self._on_reset, reset_btn)

        self._tree.Expand(root)
        self._tree.Expand(app_item)
        self._tree.Expand(daemon_item)
        self._tree.Expand(downloads_item)
        if first_item is not None:
            self._show_panel(first_item)
            self._tree.SelectItem(first_item)

    def _add_panel(self, parent_item, title, panel, goliath=False):
        item = self._tree.AppendItem(parent_item, title)
        panel.Hide()
        self._area_sizer.Add(panel, 1, wx.EXPAND)
        self._panel_map[item] = panel
        self._panels.append(panel)
        if goliath:
            self._goliath_panels.append(panel)
        return item

    # -- tree navigation ---------------------------------------------------------

    def _on_tree_sel_changed(self, event):
        self._show_panel(event.GetItem())

    def _show_panel(self, item):
        for panel in self._panels:
            panel.Hide()
        panel = self._panel_map.get(item)
        if panel is not None:
            panel.Show()
            self._area.Layout()

    # -- async live option load ----------------------------------------------------

    def _load_live_options_async(self):
        if self._api is None:
            return
        run_async(lambda: self._api.get_global_option(), on_success=self._apply_live_options)

    def _apply_live_options(self, live):
        if not isinstance(live, dict) or not self:
            return
        self._baseline.update(live)
        for panel in self._option_panels:
            panel.apply_values(live, only_clean=True)

    # -- apply / revert -------------------------------------------------------------

    def _on_language_changed(self):
        self._language_changed = True

    def _changed_aria2_options(self):
        changed = {}
        for panel in self._option_panels:
            changed.update(panel.get_changed_values(self._baseline))
        return changed

    def _apply_all(self):
        restart_needed = False
        for panel in self._goliath_panels:
            if panel.apply_changes():
                restart_needed = True

        changed = self._changed_aria2_options()
        if changed:
            for key, value in changed.items():
                self._settings.set("aria2_options", key, value)
            rpc_options = aria2_options.build_rpc_options(
                aria2_options.filter_scope(changed, {"global_only", "global_and_download"}))
            if self._api is not None and rpc_options:
                run_async(
                    lambda: self._api.change_global_option(rpc_options),
                    on_error=lambda exc: wx.MessageBox(
                        str(exc), _("Error Applying aria2 Options"), wx.ICON_ERROR),
                )
            self._baseline.update(changed)

        self._settings.save()
        if self._on_change:
            self._on_change()
        return restart_needed or self._language_changed

    def _on_apply(self, event):
        self._apply_all()

    def _on_ok(self, event):
        restart_needed = self._apply_all()
        if restart_needed:
            self._prompt_restart()
        self.EndModal(wx.ID_OK)

    def _on_cancel(self, event):
        self._settings.set_all(self._snapshot)
        self.EndModal(wx.ID_CANCEL)

    def _on_reset(self, event):
        dlg = wx.MessageDialog(self, _("Reset all settings to defaults?"),
                               _("Confirm Reset"), wx.YES_NO | wx.ICON_QUESTION)
        if dlg.ShowModal() == wx.ID_YES:
            self._settings.reset_to_defaults()
            self._snapshot = self._settings.get_all()
            self._baseline = dict(aria2_options.default_values())
            for panel in self._goliath_panels:
                panel.load_settings()
            defaults = dict(self._baseline)
            for panel in self._option_panels:
                panel.apply_values(defaults, only_clean=False, clear_missing=True)
            if self._on_change:
                self._on_change()
        dlg.Destroy()

    def _prompt_restart(self):
        dlg = wx.MessageDialog(
            self,
            _("Some changed settings (language and the aria2 process/RPC settings) "
              "only take effect after restarting Goliath.\n\nRestart now?"),
            _("Restart Required"), wx.YES_NO | wx.ICON_INFORMATION,
        )
        answer = dlg.ShowModal()
        dlg.Destroy()
        if answer == wx.ID_YES:
            set_restart_flag(True)
            restart_app()


# ---------------------------------------------------------------------------
# Goliath's own settings panels, in XPad's two-column accessible form style.
# ---------------------------------------------------------------------------

class _AppPanelBase(wx.Panel):
    """Two-column grid form: right-aligned labels, explicitly named controls,
    and checkboxes that carry their own label text (XPad accessibility
    pattern). Controls are always created after their label so the MSAA name
    inference and the reading order agree."""

    def __init__(self, parent, settings, rows):
        super().__init__(parent)
        self._settings = settings
        self._checkboxes = {}
        self._grid = wx.FlexGridSizer(0, 2, 8, 8)
        self._grid.AddGrowableCol(1, 1)
        outer = wx.BoxSizer(wx.VERTICAL)
        outer.Add(self._grid, 1, wx.EXPAND | wx.ALL, 12)
        self.SetSizer(outer)
        self._build(rows)
        self.load_settings()

    def _build(self, rows):
        raise NotImplementedError

    # -- row builders ------------------------------------------------------------

    def _add_heading(self, text):
        heading = wx.StaticText(self, label=text)
        font = heading.GetFont()
        font.SetWeight(wx.FONTWEIGHT_BOLD)
        heading.SetFont(font)
        self._grid.Add(heading, 0, wx.TOP, 6)
        add_spacer_cell(self._grid)

    def _add_labeled(self, label_text, control_factory, help_text=None):
        """``control_factory(parent)`` runs after the label is created and may
        return a control or a ``(sizer, control)`` pair."""
        return labeled_row(self, self._grid, label_text, control_factory,
                           help_text=help_text)

    def _add_checkbox(self, category, key, label_text, help_text=None):
        add_spacer_cell(self._grid)
        cb = wx.CheckBox(self, label=label_text)
        set_accessible_name(cb, label_text, help_text or label_text)
        self._grid.Add(cb, 0, wx.ALIGN_CENTER_VERTICAL)
        self._checkboxes[(category, key)] = cb
        return cb

    def _text_with_button(self, parent, text_name, button_label, handler):
        """Composite row: text field plus a button, in a sizer."""
        row = wx.BoxSizer(wx.HORIZONTAL)
        text = wx.TextCtrl(parent)
        button = wx.Button(parent, label=button_label)
        set_accessible_name(button, f"{button_label} {text_name}")
        button.Bind(wx.EVT_BUTTON, handler)
        row.Add(text, 1, wx.EXPAND | wx.RIGHT, 6)
        row.Add(button, 0)
        return row, text

    # -- persistence -------------------------------------------------------------

    def load_settings(self):
        for (category, key), cb in self._checkboxes.items():
            cb.SetValue(bool(self._settings.get(category, key, False)))
        self.load_extra()

    def load_extra(self):
        pass

    def apply_changes(self):
        for (category, key), cb in self._checkboxes.items():
            self._settings.set(category, key, cb.GetValue())
        return self.apply_extra()

    def apply_extra(self):
        return False


class _GeneralPanel(_AppPanelBase):
    def __init__(self, parent, settings, on_language_changed):
        self._on_language_changed = on_language_changed
        self._lang_codes = list(SUPPORTED_LANGUAGES.keys())
        super().__init__(parent, settings, rows=None)

    def _build(self, rows):
        self._lang_combo = self._add_labeled(
            _("Language (requires restart)"),
            lambda parent: wx.ComboBox(parent, choices=list(SUPPORTED_LANGUAGES.values()),
                                       style=wx.CB_DROPDOWN | wx.CB_READONLY),
            _("Interface language. Only takes effect after restarting Goliath."))
        self._theme_combo = self._add_labeled(
            _("Theme"),
            lambda parent: wx.ComboBox(parent, choices=[_("System"), _("Light"), _("Dark")],
                                       style=wx.CB_DROPDOWN | wx.CB_READONLY),
            _("Color scheme of the interface."))
        self._dir_text = self._add_labeled(
            _("Default download directory"),
            lambda parent: self._text_with_button(
                parent, _("Default download directory"), _("Browse..."), self._on_browse),
            _("Where new downloads are saved when no other folder is chosen."))
        self._add_checkbox("general", "auto_check_for_updates",
                           _("Automatically check for updates at startup"))
        self._add_checkbox("general", "show_desktop_notifications",
                           _("Show a desktop notification when a download completes or fails"))

    def _on_browse(self, event):
        dlg = wx.DirDialog(self, _("Choose default download directory"))
        if dlg.ShowModal() == wx.ID_OK:
            self._dir_text.SetValue(dlg.GetPath())
        dlg.Destroy()

    def load_extra(self):
        lang = self._settings.get("general", "language", "system")
        self._initial_language = lang
        try:
            index = self._lang_codes.index(lang)
        except ValueError:
            index = 0
        self._lang_combo.SetSelection(index)
        theme = self._settings.get("general", "theme", "system")
        self._theme_combo.SetSelection({"system": 0, "light": 1, "dark": 2}.get(theme, 0))
        self._dir_text.SetValue(self._settings.get("general", "default_download_dir", ""))

    def apply_extra(self):
        language = self._lang_codes[max(self._lang_combo.GetSelection(), 0)]
        self._settings.set("general", "language", language)
        self._settings.set("general", "theme",
                           ["system", "light", "dark"][max(self._theme_combo.GetSelection(), 0)])
        self._settings.set("general", "default_download_dir", self._dir_text.GetValue().strip())
        changed = language != getattr(self, "_initial_language", language)
        if changed:
            self._initial_language = language
            if self._on_language_changed:
                self._on_language_changed()
        return changed


class _BehaviorPanel(_AppPanelBase):
    def __init__(self, parent, settings):
        super().__init__(parent, settings, rows=None)

    def _build(self, rows):
        self._add_heading(_("System tray"))
        self._add_checkbox("general", "hide_to_tray_on_close",
                           _("Minimize to the system tray instead of closing"))
        self._add_checkbox("general", "start_minimized_to_tray",
                           _("Start minimized to the system tray"))
        self._add_heading(_("Confirmations"))
        self._add_checkbox("general", "confirm_before_exit", _("Confirm before exiting"))
        self._add_checkbox("general", "confirm_remove_download",
                           _("Confirm before removing a download"))
        self._add_checkbox("general", "confirm_remove_with_data",
                           _("Confirm before removing a download and its files"))


class _InterfacePanel(_AppPanelBase):
    def __init__(self, parent, settings):
        super().__init__(parent, settings, rows=None)

    def _build(self, rows):
        self._add_heading(_("Main window"))
        self._add_checkbox("general", "show_toolbar", _("Show the toolbar"))
        self._add_checkbox("general", "show_statusbar", _("Show the status bar"))
        self._add_checkbox("general", "minimal_ui",
                           _("Minimal UI (hide toolbar and status bar)"))
        self._add_heading(_("Refresh"))

        def make_spin(parent):
            spin = wx.SpinCtrl(parent, min=250, max=10000, initial=1000)
            spin.SetIncrement(250)
            return spin

        self._refresh_spin = self._add_labeled(
            _("Refresh interval (ms)"), make_spin,
            _("How often the download list is refreshed, in milliseconds."))

    def load_extra(self):
        self._refresh_spin.SetValue(int(self._settings.get("ui", "refresh_interval_ms", 1000)))

    def apply_extra(self):
        self._settings.set("ui", "refresh_interval_ms", int(self._refresh_spin.GetValue()))
        return False


class _ProcessPanel(_AppPanelBase):
    def __init__(self, parent, settings):
        super().__init__(parent, settings, rows=None)

    def _build(self, rows):
        note = wx.StaticText(self, label=_(
            "These settings control how the aria2 daemon is launched or reached, "
            "and only take effect after restarting Goliath."))
        note.Wrap(520)
        self._grid.Add(note, 0, wx.BOTTOM, 6)
        add_spacer_cell(self._grid)

        self._add_checkbox("process", "manage_daemon",
                           _("Let Goliath launch and manage the aria2 daemon"))
        self._host_text = self._add_labeled(
            _("RPC host"), lambda parent: wx.TextCtrl(parent),
            _("Host name of the aria2 JSON-RPC endpoint."))
        self._port_spin = self._add_labeled(
            _("RPC port"),
            lambda parent: wx.SpinCtrl(parent, min=1, max=65535, initial=6800),
            _("TCP port of the aria2 JSON-RPC endpoint."))
        self._secret_text = self._add_labeled(
            _("RPC secret"),
            lambda parent: self._text_with_button(
                parent, _("RPC secret"), _("Generate"), self._on_generate_secret),
            _("Shared secret token (--rpc-secret) used to authenticate RPC calls."))
        self._binary_text = self._add_labeled(
            _("aria2c binary path"),
            lambda parent: self._text_with_button(
                parent, _("aria2c binary path"), _("Browse..."), self._on_browse_binary),
            _("Leave blank to auto-detect the bundled or system-installed aria2c."))

    def _on_generate_secret(self, event):
        import secrets
        self._secret_text.SetValue(secrets.token_hex(16))

    def _on_browse_binary(self, event):
        dlg = wx.FileDialog(self, _("Locate aria2c executable"),
                            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
        if dlg.ShowModal() == wx.ID_OK:
            self._binary_text.SetValue(dlg.GetPath())
        dlg.Destroy()

    def load_extra(self):
        self._host_text.SetValue(self._settings.get("process", "rpc_host", "127.0.0.1"))
        self._port_spin.SetValue(int(self._settings.get("process", "rpc_port", 6800)))
        self._secret_text.SetValue(self._settings.get("process", "rpc_secret", ""))
        self._binary_text.SetValue(self._settings.get("process", "binary_path", ""))

    def apply_changes(self):
        # Snapshot before the base class writes the manage_daemon checkbox,
        # so the restart-needed comparison sees the pre-edit values.
        old = self._settings.get_category("process")
        super().apply_changes()
        return old != self._settings.get_category("process")

    def apply_extra(self):
        self._settings.set("process", "rpc_host", self._host_text.GetValue().strip() or "127.0.0.1")
        self._settings.set("process", "rpc_port", int(self._port_spin.GetValue()))
        self._settings.set("process", "rpc_secret", self._secret_text.GetValue().strip())
        self._settings.set("process", "binary_path", self._binary_text.GetValue().strip())
        return False
