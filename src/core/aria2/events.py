"""wx-aware adapter: marshals aria2 notification/process-state callbacks
(which fire on background threads -- see ws_notify.py / process.py) onto
the wx main thread via wx.CallAfter, and offers a polling fallback timer
for GUI code that would rather refresh on a tick than react per-event.
"""

from __future__ import annotations

from typing import Callable, Optional

import wx


class Aria2EventBridge:
    """Wrap an Aria2API so its background-thread callbacks become
    wx.CallAfter dispatches, safe to touch widgets from.
    """

    def __init__(self, api, on_download_event: Optional[Callable[[str, str], None]] = None,
                 on_process_state: Optional[Callable[[str, Optional[str]], None]] = None,
                 on_connection_state: Optional[Callable[[bool, Optional[Exception]], None]] = None):
        self._api = api
        self._on_download_event = on_download_event
        self._on_process_state = on_process_state
        self._on_connection_state = on_connection_state

        api.process.on_state_change = self._process_state_thunk
        api._on_connection_state_change = self._connection_state_thunk
        if on_download_event is not None:
            api.subscribe(self._download_event_thunk)

    def _download_event_thunk(self, event_name: str, gid: str) -> None:
        if self._on_download_event:
            wx.CallAfter(self._on_download_event, event_name, gid)

    def _process_state_thunk(self, state: str, detail: Optional[str]) -> None:
        if self._on_process_state:
            wx.CallAfter(self._on_process_state, state, detail)

    def _connection_state_thunk(self, connected: bool, error: Optional[Exception]) -> None:
        if self._on_connection_state:
            wx.CallAfter(self._on_connection_state, connected, error)
