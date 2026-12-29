"""Exception hierarchy for the Goliath aria2 bridge (src.core.aria2).

Every error that can surface from talking to aria2c -- transport failures,
JSON-RPC protocol errors, and "the binary isn't where we expected" errors --
is normalized to a subclass of Aria2Error so GUI code can catch one thing
and show the user a sane message instead of leaking urllib/socket internals.
"""

from __future__ import annotations


class Aria2Error(Exception):
    """Base class for every error raised by the aria2 bridge."""


class Aria2ConnectionError(Aria2Error):
    """Could not reach the aria2c RPC endpoint (process down, wrong port, network)."""


class Aria2TimeoutError(Aria2ConnectionError):
    """The RPC call exceeded its timeout."""


class Aria2RpcError(Aria2Error):
    """The remote aria2c process answered with a JSON-RPC error object.

    Attributes:
        code: JSON-RPC error code (aria2 mostly uses 1 for generic errors).
        message: Human readable message from aria2.
        data: Optional extra payload aria2 attached to the error.
    """

    def __init__(self, code, message, data=None):
        self.code = code
        self.message = message
        self.data = data
        super().__init__(f"[{code}] {message}")


class Aria2BinaryNotFoundError(Aria2Error):
    """No usable aria2c executable could be located on this system."""


class Aria2ProcessError(Aria2Error):
    """The managed aria2c subprocess failed to start, crashed, or would not stop."""


class Aria2NotRunningError(Aria2Error):
    """An operation required a live aria2c connection but none is established."""
