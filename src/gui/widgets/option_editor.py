"""Catalog-driven editors for aria2 options, built the way XPad's settings
panels are (see xpad-src/src/gui/settings_panels/general_panel.py).

Accessibility rules copied from XPad, because they are what make the panels
readable with a screen reader:

* two-column FlexGridSizer, right-aligned ``label + ":"`` in column one and
  the control in column two;
* **boolean options put their text on the wx.CheckBox itself** (the label
  cell stays empty). Goliath used to pair an empty checkbox with a separate
  StaticText, which left the checkbox unlabeled and unreadable;
* each label is created *before* its control, and the control's MSAA name is
  set explicitly through gui/widgets/accessibility.py -- otherwise Windows
  infers the name from Z-order and every field announces the previous row's
  label;
* choices use ``wx.ComboBox`` with ``CB_READONLY`` (XPad's control of
  choice) rather than ``wx.Choice``;
* the catalog's plain-language description becomes the tooltip on both the
  label and the control.

Grouping/navigation lives in option_groups.py (named domains and groups) and
:class:`OptionDomainPanel` below, which reproduces XPad's prefs layout: a
category tree on the left, one small panel visible at a time on the right.
"""

from __future__ import annotations

import wx

from gui.widgets.accessibility import add_spacer_cell, labeled_row, set_accessible_name


def normalize_value(entry: dict, value):
    """Coerce a value to the Python type the catalog declares, for display
    and for reliable change comparison."""
    if value is None:
        return None
    t = entry["type"]
    text = str(value).strip()
    if t == "bool":
        return text.lower() in ("true", "1", "yes", "on")
    if t == "int":
        try:
            return int(float(text))
        except (TypeError, ValueError):
            return text
    if t == "float":
        try:
            return float(text)
        except (TypeError, ValueError):
            return text
    if text == "":
        return None
    return text


def display_name(entry: dict) -> str:
    """"max-connection-per-server" -> "Max connection per server"."""
    return entry["name"].replace("-", " ").replace("_", " ").capitalize()


class OptionGroupPanel(wx.Panel):
    """One named group of options as an XPad-style two-column form."""

    def __init__(self, parent, entries, values=None):
        super().__init__(parent)
        self._entries = entries
        self._controls = {}
        self._dirty = set()
        self._build(values or {})

    # -- construction ---------------------------------------------------------

    def _build(self, values):
        grid = wx.FlexGridSizer(len(self._entries), 2, 8, 8)
        grid.AddGrowableCol(1, 1)

        for entry in self._entries:
            name = entry["name"]
            label_text = display_name(entry)
            help_text = entry.get("description") or label_text
            current = values.get(name, entry.get("default"))

            if entry["type"] == "bool":
                # The checkbox carries its own label so screen readers
                # announce it; the label column stays empty (XPad pattern).
                add_spacer_cell(grid)
                ctrl = wx.CheckBox(self, label=label_text)
                set_accessible_name(ctrl, label_text, help_text)
                ctrl.SetValue(bool(normalize_value(entry, current)) if current is not None else False)
                ctrl.Bind(wx.EVT_CHECKBOX, lambda e, n=name: self._mark_dirty(n))
                grid.Add(ctrl, 0, wx.ALIGN_CENTER_VERTICAL)
                self._controls[name] = ctrl
                continue

            control = labeled_row(
                self, grid, label_text,
                lambda parent, e=entry, c=current, lt=label_text: self._make_control(e, c, lt),
                help_text=help_text,
            )
            self._controls[name] = getattr(control, "text_ctrl", control)

        outer = wx.BoxSizer(wx.VERTICAL)
        outer.Add(grid, 1, wx.EXPAND | wx.ALL, 12)
        self.SetSizer(outer)

    def _mark_dirty(self, name):
        self._dirty.add(name)

    def _make_control(self, entry, current, label_text):
        """Returns the control, or ``(holder, control)`` for composite rows."""
        t = entry["type"]
        name = entry["name"]

        if t == "choice" and entry.get("choices"):
            choices = [str(c) for c in entry["choices"]]
            value = str(current) if current is not None else ""
            if value not in choices:
                value = choices[0] if choices else ""
            ctrl = wx.ComboBox(self, value=value, choices=choices,
                               style=wx.CB_DROPDOWN | wx.CB_READONLY)
            ctrl.Bind(wx.EVT_COMBOBOX, lambda e, n=name: self._mark_dirty(n))
            return ctrl

        if t == "int":
            ctrl = wx.SpinCtrl(self, min=-2_147_483_648, max=2_147_483_647, initial=0)
            try:
                iv = int(float(str(current))) if current not in (None, "") else 0
            except (TypeError, ValueError):
                iv = 0
            ctrl.SetValue(max(ctrl.GetMin(), min(ctrl.GetMax(), iv)))
            ctrl.Bind(wx.EVT_SPINCTRL, lambda e, n=name: self._mark_dirty(n))
            ctrl.Bind(wx.EVT_TEXT, lambda e, n=name: self._mark_dirty(n))
            return ctrl

        ctrl = wx.TextCtrl(self, value="" if current is None else str(current))
        ctrl.Bind(wx.EVT_TEXT, lambda e, n=name: self._mark_dirty(n))
        if t == "path":
            return self._wrap_with_browse(ctrl, name, label_text)
        return ctrl

    def _wrap_with_browse(self, text_ctrl, name, label_text):
        panel = wx.Panel(self)
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        text_ctrl.Reparent(panel)
        sizer.Add(text_ctrl, 1, wx.EXPAND)
        browse = wx.Button(panel, label=_("Browse..."), style=wx.BU_EXACTFIT)
        set_accessible_name(browse, _("Browse for {name}").format(name=label_text))
        sizer.Add(browse, 0, wx.LEFT, 4)
        panel.SetSizer(sizer)

        def on_browse(_evt):
            dlg = wx.DirDialog(self, _("Choose a folder"))
            if dlg.ShowModal() == wx.ID_OK:
                text_ctrl.SetValue(dlg.GetPath())
                self._mark_dirty(name)
            dlg.Destroy()

        browse.Bind(wx.EVT_BUTTON, on_browse)
        panel.text_ctrl = text_ctrl
        return panel, text_ctrl

    # -- values ----------------------------------------------------------------

    def _entry(self, name):
        for e in self._entries:
            if e["name"] == name:
                return e
        return {"name": name, "type": "str"}

    def get_values(self) -> dict:
        result = {}
        for name, ctrl in self._controls.items():
            if isinstance(ctrl, wx.CheckBox):
                result[name] = ctrl.GetValue()
            elif isinstance(ctrl, wx.ComboBox):
                value = ctrl.GetValue().strip()
                result[name] = value or None
            elif isinstance(ctrl, wx.SpinCtrl):
                result[name] = ctrl.GetValue()
            elif isinstance(ctrl, wx.TextCtrl):
                value = ctrl.GetValue().strip()
                result[name] = value or None
            else:
                result[name] = None
        return result

    def apply_values(self, values: dict, only_clean: bool = True,
                     clear_missing: bool = False) -> None:
        for name, ctrl in self._controls.items():
            value = values.get(name)
            if value is None:
                if clear_missing:
                    self._set_empty(ctrl)
                continue
            if only_clean and name in self._dirty:
                continue
            entry = self._entry(name)
            if isinstance(ctrl, wx.CheckBox):
                ctrl.SetValue(bool(normalize_value(entry, value)))
            elif isinstance(ctrl, wx.ComboBox):
                if ctrl.FindString(str(value)) != wx.NOT_FOUND:
                    ctrl.SetValue(str(value))
            elif isinstance(ctrl, wx.SpinCtrl):
                try:
                    iv = int(float(str(value)))
                except (TypeError, ValueError):
                    continue
                ctrl.SetValue(max(ctrl.GetMin(), min(ctrl.GetMax(), iv)))
            elif isinstance(ctrl, wx.TextCtrl):
                ctrl.SetValue(str(value))
        if clear_missing:
            self._dirty.clear()

    @staticmethod
    def _set_empty(ctrl):
        if isinstance(ctrl, wx.CheckBox):
            ctrl.SetValue(False)
        elif isinstance(ctrl, wx.ComboBox):
            ctrl.SetSelection(0)
        elif isinstance(ctrl, wx.SpinCtrl):
            ctrl.SetValue(0)
        elif isinstance(ctrl, wx.TextCtrl):
            ctrl.SetValue("")

    def get_changed_values(self, baseline: dict) -> dict:
        """Options differing from ``baseline``, compared after normalizing
        both sides through the catalog type (so "True" vs "true" is not a
        spurious change)."""
        changed = {}
        for name, value in self.get_values().items():
            entry = self._entry(name)
            current_n = normalize_value(entry, value)
            base_raw = baseline.get(name)
            if base_raw is None:
                base_raw = entry.get("default")
            base_n = normalize_value(entry, base_raw)
            if current_n is None and base_n is None:
                continue
            if isinstance(current_n, bool) or isinstance(base_n, bool):
                if bool(current_n) != bool(base_n):
                    changed[name] = value
            elif str(current_n) != str(base_n):
                changed[name] = value
        return changed


class OptionDomainPanel(wx.Panel):
    """XPad prefs layout for one domain: group tree on the left, the selected
    group's form on the right.

    Used inside each Add Download / details-pane tab so a domain with many
    options (BitTorrent, HTTP, ...) is navigated by named group instead of
    scrolling one long list.
    """

    def __init__(self, parent, groups, values=None, tree_width=190):
        super().__init__(parent)
        self._panels = []
        self._panel_map = {}

        splitter = wx.SplitterWindow(self, style=wx.SP_LIVE_UPDATE)
        self._tree = wx.TreeCtrl(
            splitter,
            style=wx.TR_DEFAULT_STYLE | wx.TR_SINGLE | wx.TR_HAS_BUTTONS | wx.TR_HIDE_ROOT,
        )
        set_accessible_name(self._tree, _("Option groups"))
        area = wx.Panel(splitter)
        area_sizer = wx.BoxSizer(wx.VERTICAL)
        area.SetSizer(area_sizer)

        root = self._tree.AddRoot(_("Groups"))
        first_item = None
        for title, entries in groups:
            item = self._tree.AppendItem(root, title)
            panel = OptionGroupPanel(area, entries, values=values)
            panel.Hide()
            area_sizer.Add(panel, 1, wx.EXPAND)
            self._panel_map[item] = panel
            self._panels.append(panel)
            if first_item is None:
                first_item = item

        splitter.SplitVertically(self._tree, area, tree_width)
        splitter.SetMinimumPaneSize(150)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(splitter, 1, wx.EXPAND)
        self.SetSizer(sizer)

        self._tree.Bind(wx.EVT_TREE_SEL_CHANGED, self._on_sel_changed)
        if first_item is not None:
            self._show(first_item)
            self._tree.SelectItem(first_item)

    def _on_sel_changed(self, event):
        self._show(event.GetItem())

    def _show(self, item):
        for panel in self._panels:
            panel.Hide()
        panel = self._panel_map.get(item)
        if panel is not None:
            panel.Show()
            panel.GetParent().Layout()

    # -- aggregate access over all groups in this domain -----------------------

    @property
    def group_panels(self):
        return list(self._panels)

    def get_values(self) -> dict:
        merged = {}
        for panel in self._panels:
            merged.update(panel.get_values())
        return merged

    def get_changed_values(self, baseline: dict) -> dict:
        changed = {}
        for panel in self._panels:
            changed.update(panel.get_changed_values(baseline))
        return changed

    def apply_values(self, values, only_clean=True, clear_missing=False):
        for panel in self._panels:
            panel.apply_values(values, only_clean=only_clean, clear_missing=clear_missing)


class _LazyDomainPage(wx.Panel):
    """Notebook page that builds its option form the first time it is shown."""

    def __init__(self, parent, groups, values_provider):
        super().__init__(parent)
        self._groups = groups
        self._values_provider = values_provider
        self._content = None
        self._sizer = wx.BoxSizer(wx.VERTICAL)
        self.SetSizer(self._sizer)

    @property
    def is_built(self) -> bool:
        return self._content is not None

    def build(self):
        if self._content is not None:
            return
        values = self._values_provider() or {}
        if len(self._groups) == 1:
            # A single group needs no tree: show its form directly.
            self._content = OptionGroupPanel(self, self._groups[0][1], values=values)
        else:
            self._content = OptionDomainPanel(self, self._groups, values=values)
        self._sizer.Add(self._content, 1, wx.EXPAND)
        self.Layout()

    def get_values(self) -> dict:
        return self._content.get_values() if self._content is not None else {}

    def get_changed_values(self, baseline: dict) -> dict:
        return self._content.get_changed_values(baseline) if self._content is not None else {}

    def apply_values(self, values, only_clean=True, clear_missing=False):
        if self._content is not None:
            self._content.apply_values(values, only_clean=only_clean, clear_missing=clear_missing)


class OptionDomainNotebook(wx.Notebook):
    """One tab per option domain, each tab holding the XPad-style group tree.

    Shared by the Add Download dialog and the Properties dialog's Options tab
    so both navigate options identically. Pages are built on first view, which
    keeps ~110 controls from being created up front; values arriving later
    (live global options, per-download options) reach unbuilt pages through
    :meth:`set_values`.
    """

    def __init__(self, parent, domains, values=None, accessible_name=None):
        super().__init__(parent)
        self._values = dict(values or {})
        self._pages = []
        for title, groups in domains:
            page = _LazyDomainPage(self, groups, lambda: self._values)
            self.AddPage(page, title)
            self._pages.append(page)
        if accessible_name:
            set_accessible_name(self, accessible_name)
        self.Bind(wx.EVT_NOTEBOOK_PAGE_CHANGED, self._on_page_changed)
        if self._pages:
            self._pages[0].build()

    def _on_page_changed(self, event):
        index = event.GetSelection()
        if 0 <= index < len(self._pages):
            self._pages[index].build()
        event.Skip()

    # -- values ---------------------------------------------------------------

    def set_values(self, values: dict, only_clean=True):
        """Merge newly known values in: unbuilt pages pick them up when built,
        built pages take them in their untouched controls only."""
        self._values.update(values)
        for page in self._pages:
            page.apply_values(values, only_clean=only_clean)

    def get_values(self) -> dict:
        merged = {}
        for page in self._pages:
            merged.update(page.get_values())
        return merged

    def get_changed_values(self, baseline: dict) -> dict:
        changed = {}
        for page in self._pages:
            changed.update(page.get_changed_values(baseline))
        return changed
