"""Explicit accessible names for controls.

On Windows, wx derives a control's MSAA name from the nearest preceding
static text in Z-order. That inference silently breaks whenever a control is
constructed before its label (e.g. passing ``wx.TextCtrl(self)`` as an
argument to a row helper that creates the label afterwards): every field then
announces the *previous* row's label and the first field announces nothing.

``wx.Window.SetName`` does not fix this -- it sets the wx name, not the MSAA
name. Overriding ``wx.Accessible.GetName`` does, and it removes the
dependency on widget creation order entirely.
"""

from __future__ import annotations

import wx

# Controls whose contents are items rather than child windows, and whose
# native MSAA implementation already names both the control and its items.
# Overriding their accessible object makes every item report the container's
# name ("Settings categories" on each tree node), so leave them alone.
_ITEM_CONTAINERS = (wx.TreeCtrl, wx.ListCtrl, wx.ListBox, wx.CheckListBox)


class _NamedAccessible(wx.Accessible):
    """Reports a fixed accessible name for the control itself.

    Child elements (tree items, list rows) must fall through to the native
    implementation -- answering for them too made every item in a tree or
    list announce the container's name instead of its own.
    """

    def __init__(self, window, name):
        super().__init__(window)
        self._name = name

    def GetName(self, childId):
        if childId != wx.ACC_SELF:
            return (wx.ACC_NOT_IMPLEMENTED, "")
        return (wx.ACC_OK, self._name)


def set_accessible_name(window, name, tooltip=None):
    """Name ``window`` for screen readers, independent of sibling Z-order.

    Also sets the wx name (used by wx's own lookups and some platforms) and,
    when ``tooltip`` is given, the tooltip text.
    """
    if not name:
        return window
    window.SetName(name)
    if tooltip:
        window.SetToolTip(tooltip)
    if isinstance(window, _ITEM_CONTAINERS):
        # Native item containers expose their items through their own MSAA
        # implementation; replacing it makes every item report the
        # container's name. SetName above is enough for these.
        return window
    try:
        accessible = _NamedAccessible(window, name)
        # Keep a Python reference: wx does not own the accessible object.
        window._goliath_accessible = accessible
        window.SetAccessible(accessible)
    except (AttributeError, NotImplementedError):
        pass
    return window


def labeled_row(parent, grid, label_text, control_factory, help_text=None,
                right_align=True, expand=True):
    """Add a "Label:" + control row to a two-column FlexGridSizer.

    ``control_factory`` is called with ``parent`` *after* the label exists, so
    creation order matches reading order. It may return a control or a
    ``(sizer, control)`` pair for composite rows (text field + button).
    """
    label = wx.StaticText(parent, label=f"{label_text}:")
    label.SetToolTip(help_text or label_text)
    label_flags = wx.ALIGN_CENTER_VERTICAL | (wx.ALIGN_RIGHT if right_align else 0)
    grid.Add(label, 0, label_flags)

    produced = control_factory(parent)
    if isinstance(produced, tuple):
        holder, control = produced
    else:
        holder = control = produced

    set_accessible_name(control, label_text, help_text or label_text)
    grid.Add(holder, 1 if expand else 0, wx.EXPAND if expand else 0)
    return control


def add_spacer_cell(grid):
    """Empty first column for rows whose control carries its own label
    (checkboxes). A real empty StaticText would add a nameless element to the
    accessibility tree, so use a sizer spacer instead."""
    grid.Add((0, 0), 0)
