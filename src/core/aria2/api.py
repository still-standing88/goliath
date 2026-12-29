"""High-level facade over the aria2 bridge: process lifecycle + RPC client +
notifications + typed models, in one object the GUI talks to.

This is the piece that plays the role of aria2p's ``API`` class, but wired
to *our* Client/process manager/ws_notify instead of aria2p's, and extended
with the full option catalog (core/aria2/option_catalog.py) so every setting
aria2 supports is reachable, not just the subset aria2p's CLI cared about.
"""

from __future__ import annotations

import base64
import threading
from pathlib import Path
from typing import Callable, List, Optional, Union

from core.aria2.client import Client
from core.aria2.exceptions import Aria2ConnectionError, Aria2Error, Aria2NotRunningError
from core.aria2.models import Download, GlobalStat, FILTER_ACTIVE, FILTER_ALL, FILTER_STOPPED, FILTER_WAITING
from core.aria2.process import Aria2ProcessManager
from core.aria2.ws_notify import NotificationListener

NOTIFICATION_METHODS = [
    "aria2.onDownloadStart",
    "aria2.onDownloadPause",
    "aria2.onDownloadStop",
    "aria2.onDownloadComplete",
    "aria2.onDownloadError",
    "aria2.onBtDownloadComplete",
]


class Aria2API:
    """Own this as a singleton for the app's lifetime (see gui/main_window.py).

    Usage:
        api = Aria2API()
        api.start()                      # spawns/attaches aria2c
        api.subscribe(on_notification)    # optional: live push updates
        downloads = api.get_downloads()
        api.add_uris(["https://example.com/file.zip"])
        ...
        api.shutdown()
    """

    def __init__(
        self,
        rpc_port: int = 6800,
        rpc_secret: Optional[str] = None,
        binary_path: Optional[str] = None,
        extra_launch_args: Optional[List[str]] = None,
        on_process_state_change: Optional[Callable[[str, Optional[str]], None]] = None,
        on_connection_state_change: Optional[Callable[[bool, Optional[Exception]], None]] = None,
    ):
        self.process = Aria2ProcessManager(
            rpc_port=rpc_port,
            rpc_secret=rpc_secret,
            binary_path=binary_path,
            extra_args=extra_launch_args,
            on_state_change=on_process_state_change,
        )
        self.client = Client(port=self.process.rpc_port, secret=self.process.rpc_secret)
        self._on_connection_state_change = on_connection_state_change
        self._listener: Optional[NotificationListener] = None
        self._notification_callbacks: List[Callable[[str, str], None]] = []
        self._lock = threading.Lock()

    # -- lifecycle --------------------------------------------------------

    def start(self) -> None:
        self.process.reconcile_stale_instance()
        self.process.start()

    def stop(self, timeout: float = 8.0) -> None:
        """Stop the managed daemon gracefully (bounded wait).

        Called from the GUI's exit path -- keep the timeout short enough that
        quitting never appears to hang (aria2 also flushes its session every
        60s and on SIGINT, so a hard fallback kill loses nothing recent).
        """
        self.unsubscribe()
        try:
            if self.process.is_running:
                self.client.save_session()
        except Aria2Error:
            pass
        self.process.stop(timeout=timeout)

    def restart(self) -> None:
        self.unsubscribe()
        self.process.restart()
        self.subscribe_if_needed()

    def ping(self) -> bool:
        try:
            self.client.get_version()
            return True
        except Aria2Error:
            return False

    # -- notifications ------------------------------------------------------

    def subscribe(self, callback: Callable[[str, str], None]) -> None:
        """callback(event_name, gid) is invoked for every aria2.on* event.

        event_name is the short form ("start", "pause", "stop", "complete",
        "error", "bt_complete"). Runs on a background thread -- GUI code
        should marshal to the UI thread itself (wx.CallAfter).
        """
        self._notification_callbacks.append(callback)
        self.subscribe_if_needed()

    def subscribe_if_needed(self) -> None:
        if self._listener is not None and self._listener.is_alive():
            return
        self._listener = NotificationListener(
            ws_url=self.client.ws_server,
            secret=self.client.secret,
            on_notification=self._dispatch_notification,
            on_status_change=self._on_connection_state_change,
        )
        self._listener.start()

    def unsubscribe(self) -> None:
        if self._listener is not None:
            self._listener.stop()
            self._listener = None

    def _dispatch_notification(self, method: str, params: list) -> None:
        gid = ""
        if params and isinstance(params[0], dict):
            gid = params[0].get("gid", "")
        short = method.replace("aria2.onDownload", "").replace("aria2.onBt", "bt_")
        short = short[0].lower() + short[1:] if short and short[0].isupper() else short
        short = {
            "start": "start", "pause": "pause", "stop": "stop",
            "complete": "complete", "error": "error",
            "bt_downloadComplete": "bt_complete",
        }.get(short, short)
        for cb in list(self._notification_callbacks):
            try:
                cb(short, gid)
            except Exception:
                pass

    # -- downloads: queries ----------------------------------------------

    def get_downloads(self, status_filter: str = FILTER_ALL) -> List[Download]:
        results: List[Download] = []
        if status_filter in (FILTER_ALL, FILTER_ACTIVE):
            results += [Download(d) for d in self.client.tell_active()]
        if status_filter in (FILTER_ALL, FILTER_WAITING):
            results += [Download(d) for d in self.client.tell_waiting(0, 1000)]
        if status_filter in (FILTER_ALL, FILTER_STOPPED):
            results += [Download(d) for d in self.client.tell_stopped(0, 1000)]
        return results

    def get_download(self, gid: str) -> Download:
        return Download(self.client.tell_status(gid))

    def get_files(self, gid: str) -> list:
        return self.client.get_files(gid)

    def get_peers(self, gid: str) -> list:
        return self.client.get_peers(gid)

    def get_servers(self, gid: str) -> list:
        return self.client.get_servers(gid)

    def get_uris(self, gid: str) -> list:
        return self.client.get_uris(gid)

    def get_global_stat(self) -> GlobalStat:
        return GlobalStat(self.client.get_global_stat())

    def get_version(self) -> dict:
        return self.client.get_version()

    def get_session_info(self) -> dict:
        return self.client.get_session_info()

    # -- downloads: add -----------------------------------------------------

    def add_uris(self, uris: List[str], options: Optional[dict] = None, position: Optional[int] = None) -> str:
        return self.client.add_uri(uris, options=options, position=position)

    def add_torrent_file(self, path: Union[str, Path], uris: Optional[List[str]] = None, options: Optional[dict] = None, position: Optional[int] = None) -> str:
        data = Path(path).read_bytes()
        b64 = base64.b64encode(data).decode("ascii")
        return self.client.add_torrent(b64, uris=uris, options=options, position=position)

    def add_metalink_file(self, path: Union[str, Path], options: Optional[dict] = None, position: Optional[int] = None) -> list:
        data = Path(path).read_bytes()
        b64 = base64.b64encode(data).decode("ascii")
        return self.client.add_metalink(b64, options=options, position=position)

    # -- downloads: control -------------------------------------------------

    def pause(self, gid: str, force: bool = False) -> str:
        return self.client.force_pause(gid) if force else self.client.pause(gid)

    def pause_all(self, force: bool = False) -> str:
        return self.client.force_pause_all() if force else self.client.pause_all()

    def resume(self, gid: str) -> str:
        return self.client.unpause(gid)

    def resume_all(self) -> str:
        return self.client.unpause_all()

    def remove(self, gid: str, force: bool = False) -> str:
        return self.client.force_remove(gid) if force else self.client.remove(gid)

    def remove_result(self, gid: str) -> str:
        return self.client.remove_download_result(gid)

    def purge_results(self) -> str:
        return self.client.purge_download_result()

    def move_to_top(self, gid: str) -> int:
        return self.client.change_position(gid, 0, "POS_SET")

    def move_to_bottom(self, gid: str) -> int:
        return self.client.change_position(gid, 0, "POS_END")

    def move_up(self, gid: str, n: int = 1) -> int:
        return self.client.change_position(gid, -n, "POS_CUR")

    def move_down(self, gid: str, n: int = 1) -> int:
        return self.client.change_position(gid, n, "POS_CUR")

    def change_uris(self, gid: str, file_index: int, del_uris: List[str], add_uris: List[str], position: Optional[int] = None) -> list:
        return self.client.change_uri(gid, file_index, del_uris, add_uris, position)

    # -- options --------------------------------------------------------

    def get_option(self, gid: str) -> dict:
        return self.client.get_option(gid)

    def change_option(self, gid: str, options: dict) -> str:
        return self.client.change_option(gid, options)

    def get_global_option(self) -> dict:
        return self.client.get_global_option()

    def change_global_option(self, options: dict) -> str:
        return self.client.change_global_option(options)

    # -- session / process ------------------------------------------------

    def save_session(self) -> str:
        return self.client.save_session()

    def shutdown(self, force: bool = False) -> str:
        return self.client.force_shutdown() if force else self.client.shutdown()

    def list_methods(self) -> list:
        return self.client.list_methods()

    def list_notifications(self) -> list:
        return self.client.list_notifications()
