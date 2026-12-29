"""Typed, ergonomic wrappers around the raw dicts aria2's JSON-RPC returns.

aria2 returns every numeric value as a *string* (JSON-RPC quirk, documented
in aria2-manual.txt) -- these wrappers do the string->int/float/bool
conversions once, in one place, and expose the handful of derived values
(progress %, ETA, human-readable name/size) every part of the GUI needs
(download list columns, details pane, status bar, tray tooltip).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


def _int(value, default=0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _float(value, default=0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def human_size(num_bytes: float) -> str:
    if num_bytes < 0:
        num_bytes = 0
    units = ["B", "KiB", "MiB", "GiB", "TiB", "PiB"]
    size = float(num_bytes)
    for unit in units:
        if size < 1024.0 or unit == units[-1]:
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} PiB"


def human_speed(bytes_per_sec: float) -> str:
    return f"{human_size(bytes_per_sec)}/s"


def human_eta(seconds: Optional[float]) -> str:
    if seconds is None or seconds <= 0 or seconds == float("inf"):
        return "--"
    seconds = int(seconds)
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}h {minutes}m"
    if minutes:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


STATUS_ACTIVE = "active"
STATUS_WAITING = "waiting"
STATUS_PAUSED = "paused"
STATUS_ERROR = "error"
STATUS_COMPLETE = "complete"
STATUS_REMOVED = "removed"

FILTER_ALL = "all"
FILTER_ACTIVE = "active"
FILTER_WAITING = "waiting"
FILTER_STOPPED = "stopped"


@dataclass
class DownloadFile:
    index: int
    path: str
    length: int
    completed_length: int
    selected: bool
    uris: list = field(default_factory=list)

    @classmethod
    def from_raw(cls, raw: dict) -> "DownloadFile":
        return cls(
            index=_int(raw.get("index")),
            path=raw.get("path", ""),
            length=_int(raw.get("length")),
            completed_length=_int(raw.get("completedLength")),
            selected=raw.get("selected") == "true",
            uris=raw.get("uris", []),
        )


class Download:
    """Wraps one ``aria2.tellStatus``-shaped dict (also what ``tellActive``/
    ``tellWaiting``/``tellStopped`` return, one element per download)."""

    def __init__(self, raw: dict):
        self.raw = raw

    # -- identity / status --------------------------------------------------

    @property
    def gid(self) -> str:
        return self.raw.get("gid", "")

    @property
    def status(self) -> str:
        return self.raw.get("status", "")

    @property
    def is_active(self) -> bool:
        return self.status == STATUS_ACTIVE

    @property
    def is_paused(self) -> bool:
        return self.status == STATUS_PAUSED

    @property
    def is_waiting(self) -> bool:
        return self.status == STATUS_WAITING

    @property
    def is_error(self) -> bool:
        return self.status == STATUS_ERROR

    @property
    def is_complete(self) -> bool:
        return self.status == STATUS_COMPLETE

    @property
    def is_removed(self) -> bool:
        return self.status == STATUS_REMOVED

    @property
    def is_torrent(self) -> bool:
        return "bittorrent" in self.raw or bool(self.raw.get("infoHash"))

    @property
    def is_metalink(self) -> bool:
        name = self.name.lower()
        return name.endswith(".metalink") or name.endswith(".meta4")

    # -- size / progress ------------------------------------------------

    @property
    def total_length(self) -> int:
        return _int(self.raw.get("totalLength"))

    @property
    def completed_length(self) -> int:
        return _int(self.raw.get("completedLength"))

    @property
    def upload_length(self) -> int:
        return _int(self.raw.get("uploadLength"))

    @property
    def download_speed(self) -> int:
        return _int(self.raw.get("downloadSpeed"))

    @property
    def upload_speed(self) -> int:
        return _int(self.raw.get("uploadSpeed"))

    @property
    def progress(self) -> float:
        total = self.total_length
        if total <= 0:
            return 0.0
        return min(100.0, (self.completed_length / total) * 100.0)

    @property
    def eta_seconds(self) -> Optional[float]:
        remaining = self.total_length - self.completed_length
        if remaining <= 0 or self.download_speed <= 0:
            return None
        return remaining / self.download_speed

    # -- BitTorrent -------------------------------------------------------

    @property
    def info_hash(self) -> str:
        return self.raw.get("infoHash", "")

    @property
    def num_seeders(self) -> int:
        return _int(self.raw.get("numSeeders"))

    @property
    def connections(self) -> int:
        return _int(self.raw.get("connections"))

    @property
    def share_ratio(self) -> float:
        if self.total_length <= 0:
            return 0.0
        return self.upload_length / self.total_length

    # -- naming / paths -----------------------------------------------------

    @property
    def dir(self) -> str:
        return self.raw.get("dir", "")

    @property
    def files(self) -> list:
        return [DownloadFile.from_raw(f) for f in self.raw.get("files", [])]

    @property
    def name(self) -> str:
        bt = self.raw.get("bittorrent")
        if bt and isinstance(bt, dict):
            info = bt.get("info", {})
            if info.get("name"):
                return info["name"]
        files = self.raw.get("files", [])
        if files:
            path = files[0].get("path", "")
            if path:
                import os as _os
                return _os.path.basename(path)
            uris = files[0].get("uris", [])
            if uris:
                return uris[0].get("uri", self.gid)
        return self.gid or "(unknown)"

    # -- errors / relations ---------------------------------------------

    @property
    def error_code(self) -> str:
        return self.raw.get("errorCode", "")

    @property
    def error_message(self) -> str:
        return self.raw.get("errorMessage", "")

    @property
    def followed_by(self) -> list:
        return self.raw.get("followedBy", [])

    @property
    def belongs_to(self) -> str:
        return self.raw.get("belongsTo", "")

    # -- display helpers ----------------------------------------------------

    @property
    def size_display(self) -> str:
        return human_size(self.total_length)

    @property
    def speed_display(self) -> str:
        return human_speed(self.download_speed) if self.is_active else ""

    @property
    def eta_display(self) -> str:
        return human_eta(self.eta_seconds) if self.is_active else "--"

    def __repr__(self):
        return f"Download(gid={self.gid!r}, name={self.name!r}, status={self.status!r})"


class GlobalStat:
    """Wraps ``aria2.getGlobalStat``."""

    def __init__(self, raw: dict):
        self.raw = raw

    @property
    def download_speed(self) -> int:
        return _int(self.raw.get("downloadSpeed"))

    @property
    def upload_speed(self) -> int:
        return _int(self.raw.get("uploadSpeed"))

    @property
    def num_active(self) -> int:
        return _int(self.raw.get("numActive"))

    @property
    def num_waiting(self) -> int:
        return _int(self.raw.get("numWaiting"))

    @property
    def num_stopped(self) -> int:
        return _int(self.raw.get("numStopped"))

    @property
    def num_stopped_total(self) -> int:
        return _int(self.raw.get("numStoppedTotal"))
