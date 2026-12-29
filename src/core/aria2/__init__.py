"""Goliath's aria2 bridge: a merged, modernized, fully-typed replacement for
the two reference libraries under lib-repos/ (aria2p, aria2py).

Public surface:

- :mod:`core.aria2.client` -- ``Client``: snake_case JSON-RPC client, full
  ``aria2.*``/``system.*`` method coverage (aria2p heritage, re-implemented
  without loguru/websocket-client so the frozen build stays lean).
- :mod:`core.aria2.options` / :mod:`core.aria2.option_catalog` -- typed,
  exhaustive option catalog + CLI/RPC serialization helpers (aria2py
  heritage: dataclass-style to_command_options()/to_rpc_options(), extended
  to the full documented option set instead of a curated subset).
- :mod:`core.aria2.process` -- ``Aria2ProcessManager``: launches, supervises,
  crash-detects/restarts, and gracefully shuts down the aria2c subprocess
  without a terminal window (RPC shutdown on Windows; SIGINT via a dedicated
  process group on macOS/Linux, with forced termination as a last resort).
- :mod:`core.aria2.binary` -- locates the aria2c executable across dev,
  frozen/Nuitka, and system-PATH scenarios, independent of where the
  aria2-wheel package happens to be installed.
- :mod:`core.aria2.models` -- ``Download``/``GlobalStat``: typed views over
  the raw dicts the RPC returns (string->int/float, progress %, ETA, name).
- :mod:`core.aria2.ws_notify` -- stdlib-only WebSocket client for aria2's
  push notifications (``aria2.onDownload*``).
- :mod:`core.aria2.api` -- ``Aria2API``: the single façade the GUI talks to,
  combining all of the above.
- :mod:`core.aria2.events` -- wx.CallAfter adapter for the background-thread
  callbacks the process manager / notification listener produce.
"""

from core.aria2.api import Aria2API
from core.aria2.exceptions import (
    Aria2BinaryNotFoundError,
    Aria2ConnectionError,
    Aria2Error,
    Aria2NotRunningError,
    Aria2ProcessError,
    Aria2RpcError,
    Aria2TimeoutError,
)
from core.aria2.models import Download, GlobalStat, human_eta, human_size, human_speed

__all__ = [
    "Aria2API",
    "Aria2Error",
    "Aria2ConnectionError",
    "Aria2TimeoutError",
    "Aria2RpcError",
    "Aria2BinaryNotFoundError",
    "Aria2ProcessError",
    "Aria2NotRunningError",
    "Download",
    "GlobalStat",
    "human_size",
    "human_speed",
    "human_eta",
]
