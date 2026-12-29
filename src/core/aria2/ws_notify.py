"""Minimal, stdlib-only WebSocket client used to receive aria2's push
notifications (``aria2.onDownloadStart``, ``...onDownloadComplete``, etc.).

Why not ``websocket-client``/``websockets``: this project ships as a frozen
Nuitka executable and requirements.txt intentionally stays small (see
README's "aria2 bridge" section). RFC 6455's client handshake + unmasked
text-frame decoding is ~150 lines of stdlib ``socket`` code, so we implement
just enough of the protocol to reliably receive aria2's JSON-RPC
notifications: text frames, ping/pong, and close. No compression
extensions, no fragmentation edge cases beyond simple continuation, since
aria2 never sends anything but small single-frame JSON text messages.

The GUI plugs into this with a plain callback -- see core/aria2/events.py
for the wx-aware adapter that marshals these onto the UI thread.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import socket
import struct
import threading
import time
from typing import Callable, Optional
from urllib.parse import urlparse

_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

OPCODE_CONTINUATION = 0x0
OPCODE_TEXT = 0x1
OPCODE_BINARY = 0x2
OPCODE_CLOSE = 0x8
OPCODE_PING = 0x9
OPCODE_PONG = 0xA


class _WebSocket:
    """Bare client-side WebSocket connection (RFC 6455 subset)."""

    def __init__(self, url: str, timeout: float = 10.0):
        parsed = urlparse(url)
        self.host = parsed.hostname or "127.0.0.1"
        self.port = parsed.port or (443 if parsed.scheme == "wss" else 80)
        self.resource = parsed.path or "/"
        if parsed.query:
            self.resource += f"?{parsed.query}"
        self.secure = parsed.scheme == "wss"
        self.timeout = timeout
        self._sock: Optional[socket.socket] = None

    def connect(self) -> None:
        raw = socket.create_connection((self.host, self.port), timeout=self.timeout)
        if self.secure:
            import ssl
            ctx = ssl.create_default_context()
            raw = ctx.wrap_socket(raw, server_hostname=self.host)
        self._sock = raw
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        request = (
            f"GET {self.resource} HTTP/1.1\r\n"
            f"Host: {self.host}:{self.port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n"
            "\r\n"
        )
        self._sock.sendall(request.encode("ascii"))
        self._read_handshake_response(key)
        # The handshake timeout above must NOT stay active for the session:
        # aria2 sends WebSocket pings every ~10s, so 30s of total silence
        # reliably means a dead connection -- but the old 10s timeout also
        # tore down healthy idle connections, causing constant
        # connect/disconnect flapping in the status bar.
        self._sock.settimeout(30.0)

    def _read_handshake_response(self, key: str) -> None:
        data = b""
        self._sock.settimeout(self.timeout)
        while b"\r\n\r\n" not in data:
            chunk = self._sock.recv(4096)
            if not chunk:
                raise ConnectionError("aria2 WebSocket handshake closed before completion")
            data += chunk
        header_blob = data.split(b"\r\n\r\n", 1)[0].decode("iso-8859-1")
        status_line = header_blob.splitlines()[0]
        if " 101 " not in status_line:
            raise ConnectionError(f"aria2 WebSocket handshake rejected: {status_line}")
        expected_accept = base64.b64encode(
            hashlib.sha1((key + _GUID).encode("ascii")).digest()
        ).decode("ascii")
        if expected_accept.lower() not in header_blob.lower():
            raise ConnectionError("aria2 WebSocket handshake failed Sec-WebSocket-Accept check")

    def send_text(self, message: str) -> None:
        self._send_frame(OPCODE_TEXT, message.encode("utf-8"))

    def send_pong(self, payload: bytes = b"") -> None:
        self._send_frame(OPCODE_PONG, payload)

    def _send_frame(self, opcode: int, payload: bytes) -> None:
        mask_bit = 0x80
        header = bytes([0x80 | opcode])
        length = len(payload)
        if length < 126:
            header += bytes([mask_bit | length])
        elif length < 65536:
            header += bytes([mask_bit | 126]) + struct.pack("!H", length)
        else:
            header += bytes([mask_bit | 127]) + struct.pack("!Q", length)
        mask = os.urandom(4)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self._sock.sendall(header + mask + masked)

    def _recv_exact(self, n: int) -> bytes:
        buf = b""
        while len(buf) < n:
            chunk = self._sock.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("aria2 WebSocket connection closed")
            buf += chunk
        return buf

    def recv_frame(self):
        """Return (opcode, payload_bytes) for the next complete message."""
        payload = b""
        first_opcode = None
        while True:
            b0, b1 = self._recv_exact(2)
            fin = bool(b0 & 0x80)
            opcode = b0 & 0x0F
            masked = bool(b1 & 0x80)
            length = b1 & 0x7F
            if length == 126:
                (length,) = struct.unpack("!H", self._recv_exact(2))
            elif length == 127:
                (length,) = struct.unpack("!Q", self._recv_exact(8))
            mask_key = self._recv_exact(4) if masked else None
            frame_payload = self._recv_exact(length) if length else b""
            if mask_key:
                frame_payload = bytes(b ^ mask_key[i % 4] for i, b in enumerate(frame_payload))
            if opcode != OPCODE_CONTINUATION:
                first_opcode = opcode
            payload += frame_payload
            if fin:
                return first_opcode if first_opcode is not None else opcode, payload

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._send_frame(OPCODE_CLOSE, b"")
            except OSError:
                pass
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None


class NotificationListener(threading.Thread):
    """Background thread that keeps a WebSocket open to aria2 and forwards
    ``aria2.on*`` notifications to a callback.

    The callback runs on this background thread; callers that need to touch
    UI toolkit objects must marshal it back onto the main thread themselves
    (see core/aria2/events.py for the wx.CallAfter adapter used by the GUI).
    """

    def __init__(
        self,
        ws_url: str,
        secret: str,
        on_notification: Callable[[str, list], None],
        on_status_change: Optional[Callable[[bool, Optional[Exception]], None]] = None,
        reconnect_delay: float = 3.0,
    ):
        super().__init__(daemon=True, name="Aria2NotificationListener")
        self._ws_url = ws_url
        self._secret = secret
        self._on_notification = on_notification
        self._on_status_change = on_status_change
        self._reconnect_delay = reconnect_delay
        self._stop_event = threading.Event()
        self._ws: Optional[_WebSocket] = None

    def stop(self) -> None:
        self._stop_event.set()
        if self._ws is not None:
            self._ws.close()

    def run(self) -> None:
        while not self._stop_event.is_set():
            try:
                self._ws = _WebSocket(self._ws_url)
                self._ws.connect()
                if self._on_status_change:
                    self._on_status_change(True, None)
                self._read_loop()
            except Exception as exc:  # noqa: BLE001 - reconnect on anything
                if self._on_status_change:
                    self._on_status_change(False, exc)
            finally:
                if self._ws is not None:
                    self._ws.close()
                    self._ws = None
            if not self._stop_event.is_set():
                time.sleep(self._reconnect_delay)

    def _read_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                opcode, payload = self._ws.recv_frame()
            except socket.timeout as exc:
                raise ConnectionError("aria2 WebSocket read timed out") from exc
            if opcode == OPCODE_TEXT:
                self._handle_message(payload)
            elif opcode == OPCODE_PING:
                self._ws.send_pong(payload)
            elif opcode == OPCODE_CLOSE:
                raise ConnectionError("aria2 closed the WebSocket connection")

    def _handle_message(self, payload: bytes) -> None:
        try:
            message = json.loads(payload.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return
        method = message.get("method")
        if not method:
            return
        params = message.get("params", [])
        self._on_notification(method, params)
