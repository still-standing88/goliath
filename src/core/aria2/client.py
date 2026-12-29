"""Low-level JSON-RPC client for aria2c.

This is the "aria2p heritage" half of the bridge: a thin, fully-typed,
snake_case wrapper around every ``aria2.*``/``system.*`` JSON-RPC method aria2
exposes (see aria2-manual.txt / aria2-manual2.txt at the repo root -- this
class implements the complete method surface documented there, cross-checked
against src/core/aria2/option_catalog.py's RPC_METHODS table).

Design notes vs. the two libraries this was assembled from:

- The method coverage and docstrings follow lib-repos/aria2p's ``Client``
  (the most complete of the two reference implementations), but reimplemented
  here without aria2p's ``loguru``/``websocket-client`` dependencies -- this
  project only ships what's already in requirements.txt (``requests``) plus
  a small stdlib-only WebSocket client (see ws_notify.py) for notifications,
  so the frozen/Nuitka build stays lean and cross-platform.
- lib-repos/aria2py contributed the idea of a typed, dataclass-based option
  model with CLI/RPC serialization (see options.py in this package) and the
  auto-detecting ``fetch()``-style helpers, folded into api.py instead of
  duplicated here.
"""

from __future__ import annotations

import itertools
import threading
from typing import Any, Callable, Optional, Union

import requests

from core.aria2.exceptions import Aria2ConnectionError, Aria2RpcError, Aria2TimeoutError

DEFAULT_HOST = "http://127.0.0.1"
DEFAULT_PORT = 6800
DEFAULT_TIMEOUT = 15.0

CallsType = list  # list[tuple[method, params, id]]
Multicalls2Type = list  # list[tuple[method, params]]


class Client:
    """Snake_case JSON-RPC client for a single aria2c RPC endpoint.

    Every ``aria2.*``/``system.*`` method aria2 documents is implemented as a
    method here (``aria2.addUri`` -> :meth:`add_uri`, etc). The class also
    exposes :meth:`call` / :meth:`batch_call` / :meth:`multicall2` for
    anything not covered by a named wrapper (forward-compatible with future
    aria2 RPC methods).
    """

    ADD_URI = "aria2.addUri"
    ADD_TORRENT = "aria2.addTorrent"
    ADD_METALINK = "aria2.addMetalink"
    REMOVE = "aria2.remove"
    FORCE_REMOVE = "aria2.forceRemove"
    PAUSE = "aria2.pause"
    PAUSE_ALL = "aria2.pauseAll"
    FORCE_PAUSE = "aria2.forcePause"
    FORCE_PAUSE_ALL = "aria2.forcePauseAll"
    UNPAUSE = "aria2.unpause"
    UNPAUSE_ALL = "aria2.unpauseAll"
    TELL_STATUS = "aria2.tellStatus"
    GET_URIS = "aria2.getUris"
    GET_FILES = "aria2.getFiles"
    GET_PEERS = "aria2.getPeers"
    GET_SERVERS = "aria2.getServers"
    TELL_ACTIVE = "aria2.tellActive"
    TELL_WAITING = "aria2.tellWaiting"
    TELL_STOPPED = "aria2.tellStopped"
    CHANGE_POSITION = "aria2.changePosition"
    CHANGE_URI = "aria2.changeUri"
    GET_OPTION = "aria2.getOption"
    CHANGE_OPTION = "aria2.changeOption"
    GET_GLOBAL_OPTION = "aria2.getGlobalOption"
    CHANGE_GLOBAL_OPTION = "aria2.changeGlobalOption"
    GET_GLOBAL_STAT = "aria2.getGlobalStat"
    PURGE_DOWNLOAD_RESULT = "aria2.purgeDownloadResult"
    REMOVE_DOWNLOAD_RESULT = "aria2.removeDownloadResult"
    GET_VERSION = "aria2.getVersion"
    GET_SESSION_INFO = "aria2.getSessionInfo"
    SHUTDOWN = "aria2.shutdown"
    FORCE_SHUTDOWN = "aria2.forceShutdown"
    SAVE_SESSION = "aria2.saveSession"
    MULTICALL = "system.multicall"
    LIST_METHODS = "system.listMethods"
    LIST_NOTIFICATIONS = "system.listNotifications"

    METHODS = [
        ADD_URI, ADD_TORRENT, ADD_METALINK, REMOVE, FORCE_REMOVE, PAUSE, PAUSE_ALL,
        FORCE_PAUSE, FORCE_PAUSE_ALL, UNPAUSE, UNPAUSE_ALL, TELL_STATUS, GET_URIS,
        GET_FILES, GET_PEERS, GET_SERVERS, TELL_ACTIVE, TELL_WAITING, TELL_STOPPED,
        CHANGE_POSITION, CHANGE_URI, GET_OPTION, CHANGE_OPTION, GET_GLOBAL_OPTION,
        CHANGE_GLOBAL_OPTION, GET_GLOBAL_STAT, PURGE_DOWNLOAD_RESULT,
        REMOVE_DOWNLOAD_RESULT, GET_VERSION, GET_SESSION_INFO, SHUTDOWN,
        FORCE_SHUTDOWN, SAVE_SESSION, MULTICALL, LIST_METHODS, LIST_NOTIFICATIONS,
    ]

    def __init__(
        self,
        host: str = DEFAULT_HOST,
        port: int = DEFAULT_PORT,
        secret: str = "",
        timeout: float = DEFAULT_TIMEOUT,
        session: Optional[requests.Session] = None,
    ) -> None:
        self.host = host.rstrip("/")
        self.port = port
        self.secret = secret
        self.timeout = timeout
        self._session = session or requests.Session()
        self._id_counter = itertools.count(1)
        self._id_lock = threading.Lock()

    def __repr__(self):
        return f"Client(host={self.host!r}, port={self.port}, secret={'***' if self.secret else ''!r})"

    @property
    def server(self) -> str:
        return f"{self.host}:{self.port}/jsonrpc"

    @property
    def ws_server(self) -> str:
        scheme = "wss" if self.host.startswith("https") else "ws"
        rest = self.host.split("://", 1)[-1]
        return f"{scheme}://{rest}:{self.port}/jsonrpc"

    def _next_id(self) -> int:
        with self._id_lock:
            return next(self._id_counter)

    # -- transport -----------------------------------------------------

    def post(self, payload: str) -> dict:
        try:
            resp = self._session.post(
                self.server,
                data=payload.encode("utf-8"),
                headers={"Content-Type": "application/json"},
                timeout=self.timeout,
            )
        except requests.exceptions.Timeout as exc:
            raise Aria2TimeoutError(f"aria2 RPC call timed out after {self.timeout}s") from exc
        except requests.exceptions.RequestException as exc:
            raise Aria2ConnectionError(f"Could not reach aria2 RPC at {self.server}: {exc}") from exc
        try:
            return resp.json()
        except ValueError as exc:
            raise Aria2ConnectionError(f"aria2 RPC returned non-JSON response: {resp.text[:200]!r}") from exc

    @staticmethod
    def get_params(*args: Any) -> list:
        return [a for a in args if a is not None]

    @staticmethod
    def get_payload(method: str, params: Optional[list] = None, msg_id=None, as_json: bool = True):
        payload: dict = {"jsonrpc": "2.0", "method": method, "id": msg_id if msg_id is not None else -1}
        if params:
            payload["params"] = params
        import json
        return json.dumps(payload) if as_json else payload

    @staticmethod
    def res_or_raise(response: dict) -> Any:
        if "error" in response and response["error"]:
            err = response["error"]
            raise Aria2RpcError(err.get("code"), err.get("message"), err.get("data"))
        return response.get("result")

    def call(self, method: str, params: Optional[list] = None, msg_id=None, insert_secret: bool = True) -> Any:
        params = self.get_params(*(params or []))
        if insert_secret and self.secret:
            if method.startswith("aria2."):
                params = [f"token:{self.secret}", *params]
            elif method == self.MULTICALL:
                for call_dict in params[0]:
                    call_dict["params"] = [f"token:{self.secret}", *call_dict.get("params", [])]
        payload = self.get_payload(method, params, msg_id=msg_id)
        return self.res_or_raise(self.post(payload))

    def batch_call(self, calls: CallsType, insert_secret: bool = True) -> list:
        import json
        payloads = []
        for method, params, msg_id in calls:
            params = self.get_params(*params)
            if insert_secret and self.secret and method.startswith("aria2."):
                params = [f"token:{self.secret}", *params]
            payloads.append(self.get_payload(method, params, msg_id, as_json=False))
        responses = self.post(json.dumps(payloads))
        return [self.res_or_raise(r) for r in responses]

    def multicall2(self, calls: Multicalls2Type, insert_secret: bool = True) -> Any:
        multicall_params = []
        for method, params in calls:
            params = self.get_params(*params)
            if insert_secret and self.secret and method.startswith("aria2."):
                params = [f"token:{self.secret}", *params]
            multicall_params.append({"methodName": method, "params": params})
        payload = self.get_payload(self.MULTICALL, [multicall_params])
        return self.res_or_raise(self.post(payload))

    # -- downloads -------------------------------------------------------

    def add_uri(self, uris: list, options: Optional[dict] = None, position: Optional[int] = None) -> str:
        return self.call(self.ADD_URI, [uris, options, position])

    def add_torrent(self, torrent_b64: str, uris: Optional[list] = None, options: Optional[dict] = None, position: Optional[int] = None) -> str:
        return self.call(self.ADD_TORRENT, [torrent_b64, uris, options, position])

    def add_metalink(self, metalink_b64: str, options: Optional[dict] = None, position: Optional[int] = None) -> list:
        return self.call(self.ADD_METALINK, [metalink_b64, options, position])

    def remove(self, gid: str) -> str:
        return self.call(self.REMOVE, [gid])

    def force_remove(self, gid: str) -> str:
        return self.call(self.FORCE_REMOVE, [gid])

    def pause(self, gid: str) -> str:
        return self.call(self.PAUSE, [gid])

    def pause_all(self) -> str:
        return self.call(self.PAUSE_ALL)

    def force_pause(self, gid: str) -> str:
        return self.call(self.FORCE_PAUSE, [gid])

    def force_pause_all(self) -> str:
        return self.call(self.FORCE_PAUSE_ALL)

    def unpause(self, gid: str) -> str:
        return self.call(self.UNPAUSE, [gid])

    def unpause_all(self) -> str:
        return self.call(self.UNPAUSE_ALL)

    def tell_status(self, gid: str, keys: Optional[list] = None) -> dict:
        return self.call(self.TELL_STATUS, [gid, keys])

    def get_uris(self, gid: str) -> list:
        return self.call(self.GET_URIS, [gid])

    def get_files(self, gid: str) -> list:
        return self.call(self.GET_FILES, [gid])

    def get_peers(self, gid: str) -> list:
        return self.call(self.GET_PEERS, [gid])

    def get_servers(self, gid: str) -> list:
        return self.call(self.GET_SERVERS, [gid])

    def tell_active(self, keys: Optional[list] = None) -> list:
        return self.call(self.TELL_ACTIVE, [keys])

    def tell_waiting(self, offset: int, num: int, keys: Optional[list] = None) -> list:
        return self.call(self.TELL_WAITING, [offset, num, keys])

    def tell_stopped(self, offset: int, num: int, keys: Optional[list] = None) -> list:
        return self.call(self.TELL_STOPPED, [offset, num, keys])

    def change_position(self, gid: str, pos: int, how: str) -> int:
        return self.call(self.CHANGE_POSITION, [gid, pos, how])

    def change_uri(self, gid: str, file_index: int, del_uris: list, add_uris: list, position: Optional[int] = None) -> list:
        return self.call(self.CHANGE_URI, [gid, file_index, del_uris, add_uris, position])

    def get_option(self, gid: str) -> dict:
        return self.call(self.GET_OPTION, [gid])

    def change_option(self, gid: str, options: dict) -> str:
        return self.call(self.CHANGE_OPTION, [gid, options])

    def get_global_option(self) -> dict:
        return self.call(self.GET_GLOBAL_OPTION)

    def change_global_option(self, options: dict) -> str:
        return self.call(self.CHANGE_GLOBAL_OPTION, [options])

    def get_global_stat(self) -> dict:
        return self.call(self.GET_GLOBAL_STAT)

    def purge_download_result(self) -> str:
        return self.call(self.PURGE_DOWNLOAD_RESULT)

    def remove_download_result(self, gid: str) -> str:
        return self.call(self.REMOVE_DOWNLOAD_RESULT, [gid])

    def get_version(self) -> dict:
        return self.call(self.GET_VERSION)

    def get_session_info(self) -> dict:
        return self.call(self.GET_SESSION_INFO)

    def shutdown(self) -> str:
        return self.call(self.SHUTDOWN)

    def force_shutdown(self) -> str:
        return self.call(self.FORCE_SHUTDOWN)

    def save_session(self) -> str:
        return self.call(self.SAVE_SESSION)

    def list_methods(self) -> list:
        return self.call(self.LIST_METHODS, insert_secret=False)

    def list_notifications(self) -> list:
        return self.call(self.LIST_NOTIFICATIONS, insert_secret=False)
