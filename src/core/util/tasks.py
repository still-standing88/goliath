"""Off-the-UI-thread execution helper for every blocking operation.

Goliath's GUI froze whenever anything touched aria2's JSON-RPC endpoint
(process launch, addUri, tellStatus polling, getGlobalOption in the
settings dialog, ...) because all of that ran directly inside wx event
handlers. Every blocking call in the app now goes through :func:`run_async`
instead:

* ``work`` runs on one of a small pool of daemon worker threads.
* ``on_success(result)`` / ``on_error(exc)`` are marshaled back onto the wx
  main thread via ``wx.CallAfter``, so they may touch widgets freely.
* Callbacks never raise into wx: exceptions inside a callback are logged,
  not fatal.
* During app shutdown ``wx.CallAfter`` can fail; that is swallowed so
  in-flight workers cannot crash the exit path.

GUI code stays readable:

    run_async(lambda: api.pause(gid),
              on_success=lambda _: self._refresh_downloads(),
              on_error=self._show_api_error)
"""

from __future__ import annotations

import logging
import traceback
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Optional

log = logging.getLogger(__name__)

# Few workers is deliberate: aria2c serializes RPC anyway, and each worker
# only ever blocks on a fast local HTTP call.
_EXECUTOR = ThreadPoolExecutor(max_workers=4, thread_name_prefix="goliath-worker")


def _safe_call(fn: Callable, *args) -> None:
    if fn is None:
        return
    try:
        fn(*args)
    except Exception:  # noqa: BLE001 - a callback must never kill wx
        log.error("async callback failed:\n%s", traceback.format_exc())


def run_async(
    work: Callable[[], object],
    on_success: Optional[Callable[[object], None]] = None,
    on_error: Optional[Callable[[Exception], None]] = None,
) -> None:
    """Run ``work()`` on a worker thread; deliver the outcome on the UI thread.

    Parameters:
        work: zero-argument callable executed off the UI thread.
        on_success: receives work()'s return value, runs on the UI thread.
        on_error: receives the raised Exception, runs on the UI thread.
            When omitted, errors are only logged (fire-and-forget calls).
    """

    def _deliver(future) -> None:
        def _dispatch() -> None:
            exc = future.exception()
            if exc is not None:
                _safe_call(on_error, exc)
            else:
                _safe_call(on_success, future.result())

        try:
            # Marshal onto the wx main loop; safe to call from any thread.
            import wx

            wx.CallAfter(_dispatch)
        except Exception:  # noqa: BLE001 - app is shutting down
            log.debug("could not marshal async result (app exiting)")

    future = _EXECUTOR.submit(work)
    future.add_done_callback(_deliver)


def call_in_background(work: Callable[[], object]) -> None:
    """Fire-and-forget variant when the caller does not care about the result."""
    run_async(work)
