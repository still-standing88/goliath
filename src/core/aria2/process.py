"""Own, launch, supervise and gracefully shut down the aria2c subprocess.

## Why not Popen.terminate()/.kill()

Per aria2's own documentation and https://docs.python.org/3/library/subprocess.html,
``Popen.terminate()``/``Popen.kill()`` do not let aria2c shut down cleanly
(no chance to flush ``--save-session``, close its RPC socket, etc). The
correct way to stop it is to send it the *same signal a Ctrl+C/Ctrl+Break
would send*, which requires the child to have been started in its own
process group so that signal doesn't also hit us:

    import os, signal, subprocess, sys
    from subprocess import Popen

    popen_kwargs = (
        {"start_new_session": True} if sys.platform != "win32"
        else {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    )
    with Popen(("aria2c", "--enable-rpc"), **popen_kwargs) as p:
        try:
            ...
        finally:
            if sys.platform == "win32":
                os.kill(p.pid, signal.CTRL_BREAK_EVENT)
            else:
                os.killpg(os.getpgid(p.pid), signal.SIGINT)

That is exactly what :meth:`Aria2ProcessManager.stop` below does. See also
the README's "aria2 subprocess lifecycle" section.

## Crash / stale-instance handling

On :meth:`start`, this manager first checks ``~/.goliath/aria2.lock`` (JSON:
pid/port/secret written by our own previous run). If that pid is still
alive, we assume it is a leftover aria2c from a crashed/killed Goliath
process (not something the user started by hand -- we never adopt a random
aria2c we didn't launch). It is asked to quit over RPC (``aria2.shutdown``)
so it flushes ``--save-session`` first, since we cannot send a console
signal to a process that is not our child; only if that fails is it
force-killed, which loses any download added since the last session write.
Once running, a background watchdog thread notices an unexpected exit and
restarts aria2c automatically (bounded retries with backoff), invoking a
caller-supplied callback so the GUI can reflect connection state changes.
"""

from __future__ import annotations

import json
import os
import secrets
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable, List, Optional

from core.aria2.binary import find_aria2c
from core.aria2.exceptions import Aria2BinaryNotFoundError, Aria2ProcessError
from core.util.functions import get_user_data_dir

LOCK_FILE_NAME = "aria2.lock"
DEFAULT_RPC_PORT = 6800
MAX_RESTART_ATTEMPTS = 5
RESTART_BACKOFF_SECONDS = 2.0


def _popen_kwargs() -> dict:
    """Windows/Unix-appropriate kwargs so the child gets its own process
    group, as required for the graceful-shutdown signal to work (see
    module docstring) without also killing this (parent) process.
    """
    if sys.platform == "win32":
        return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session": True}


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if sys.platform == "win32":
        try:
            out = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                capture_output=True, text=True, timeout=5,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            return str(pid) in out.stdout
        except Exception:
            return False
    else:
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            return True  # exists, just not ours
        except Exception:
            return False


def _looks_like_aria2c(pid: int) -> bool:
    """Best-effort check that `pid` is actually an aria2c process, so we
    never force-kill an unrelated process that happens to reuse a recycled
    PID from our stale lock file."""
    if sys.platform == "win32":
        try:
            out = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                capture_output=True, text=True, timeout=5,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            return "aria2c" in out.stdout.lower()
        except Exception:
            return False
    else:
        try:
            comm_path = Path(f"/proc/{pid}/comm")
            if comm_path.exists():
                return "aria2c" in comm_path.read_text().lower()
        except Exception:
            pass
        return False


def _force_kill_pid(pid: int) -> None:
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/F", "/T"],
            capture_output=True, timeout=5, creationflags=subprocess.CREATE_NO_WINDOW,
        )
    else:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def _rpc_shutdown(port, secret, pid: int, timeout: float = 6.0) -> bool:
    """Ask an orphaned aria2c to shut down over RPC so it flushes its session.

    Uses urllib rather than core.aria2.client to keep this module free of a
    circular import. Returns True only if the process actually exited.
    """
    if not port:
        return False
    payload = json.dumps({
        "jsonrpc": "2.0", "id": "goliath-reconcile", "method": "aria2.shutdown",
        "params": [f"token:{secret or ''}"],
    }).encode("utf-8")
    request = urllib.request.Request(
        f"http://127.0.0.1:{int(port)}/jsonrpc", data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            if "error" in json.loads(response.read()):
                return False
    except (urllib.error.URLError, OSError, ValueError, json.JSONDecodeError):
        return False

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not _pid_alive(pid):
            return True
        time.sleep(0.2)
    return False


class Aria2ProcessManager:
    """Supervises a single aria2c ``--enable-rpc`` daemon subprocess."""

    def __init__(
        self,
        rpc_port: int = DEFAULT_RPC_PORT,
        rpc_secret: Optional[str] = None,
        binary_path: Optional[str] = None,
        extra_args: Optional[List[str]] = None,
        on_state_change: Optional[Callable[[str, Optional[str]], None]] = None,
    ):
        """
        Parameters:
            rpc_port: --rpc-listen-port.
            rpc_secret: --rpc-secret; a fresh random one is generated if omitted.
            binary_path: explicit aria2c path override (Settings -> General).
            extra_args: additional ``--flag=value`` strings (from Settings,
                built from core/aria2/options.py against option_catalog.py).
            on_state_change: callback(state, detail) with state in
                {"starting","running","stopped","crashed","restarting","failed"},
                invoked from the watchdog thread -- marshal to the UI thread
                yourself (see gui usage: wx.CallAfter).
        """
        self.rpc_port = rpc_port
        self.rpc_secret = rpc_secret or secrets.token_hex(16)
        self.binary_path = binary_path
        self.extra_args = extra_args or []
        self.on_state_change = on_state_change

        self._proc: Optional[subprocess.Popen] = None
        self._watchdog: Optional[threading.Thread] = None
        self._stopping = threading.Event()
        self._restart_count = 0
        self._data_dir = get_user_data_dir()
        self._lock_path = self._data_dir / LOCK_FILE_NAME

    # -- lifecycle --------------------------------------------------------

    def reconcile_stale_instance(self) -> None:
        """Call once at app startup, before :meth:`start`. Detects an aria2c
        left running by a previous, crashed/killed Goliath process (via our
        own lock file) and stops it so we don't end up with two daemons
        fighting over the same RPC port / session file.

        The stop is attempted over RPC first: force-killing loses everything
        added since the last ``--save-session-interval`` tick, whereas
        ``aria2.shutdown`` makes aria2 flush its session on the way out (we
        cannot send it a console signal -- it is not our child)."""
        if not self._lock_path.exists():
            return
        try:
            data = json.loads(self._lock_path.read_text(encoding="utf-8"))
            pid = int(data.get("pid", -1))
        except (ValueError, OSError, json.JSONDecodeError):
            self._lock_path.unlink(missing_ok=True)
            return
        if pid > 0 and _pid_alive(pid) and _looks_like_aria2c(pid):
            if not _rpc_shutdown(data.get("port"), data.get("secret"), pid):
                _force_kill_pid(pid)
                time.sleep(0.3)
        self._lock_path.unlink(missing_ok=True)

    def start(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            return  # already running

        binary = find_aria2c(self.binary_path)
        if binary is None or not binary.is_file():
            raise Aria2BinaryNotFoundError(
                "Could not locate the aria2c executable. Set it explicitly in "
                "Settings -> General -> aria2c path."
            )

        self._stopping.clear()
        self._notify("starting", None)

        session_file = self._data_dir / "aria2.session"
        if not session_file.exists():
            session_file.touch()

        args = [
            str(binary),
            "--enable-rpc=true",
            f"--rpc-listen-port={self.rpc_port}",
            f"--rpc-secret={self.rpc_secret}",
            "--rpc-listen-all=false",
            "--rpc-allow-origin-all=false",
            # Belt-and-braces orphan protection: if Goliath dies without
            # running its clean shutdown path (crash, force-kill), aria2c
            # notices our pid is gone and exits instead of lingering on the
            # RPC port. reconcile_stale_instance() covers anything this misses.
            f"--stop-with-process={os.getpid()}",
            f"--dir={self._data_dir / 'downloads'}",
            f"--input-file={session_file}",
            f"--save-session={session_file}",
            # Without --force-save, aria2 drops completed downloads (and
            # BitTorrent seeds, which it counts as complete) from the session
            # file, so they vanish from the list on the next launch.
            "--force-save=true",
            # aria2 only writes the session on this interval and at exit. A
            # long interval means a download added moments before an unclean
            # exit is never persisted.
            "--save-session-interval=15",
            "--auto-save-interval=60",
            "--continue=true",
            *self.extra_args,
        ]
        (self._data_dir / "downloads").mkdir(parents=True, exist_ok=True)

        try:
            self._proc = subprocess.Popen(
                args,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                **_popen_kwargs(),
            )
        except OSError as exc:
            self._notify("failed", str(exc))
            raise Aria2ProcessError(f"Failed to launch aria2c: {exc}") from exc

        self._write_lock()
        self._restart_count = 0
        self._notify("running", None)

        self._watchdog = threading.Thread(target=self._watch, daemon=True, name="Aria2Watchdog")
        self._watchdog.start()

    def stop(self, timeout: float = 8.0) -> None:
        """Gracefully stop aria2c the way the manual mandates (see module
        docstring) -- never Popen.terminate()/.kill() directly."""
        self._stopping.set()
        proc = self._proc
        if proc is None or proc.poll() is not None:
            self._cleanup_lock()
            self._notify("stopped", None)
            return

        try:
            if sys.platform == "win32":
                os.kill(proc.pid, signal.CTRL_BREAK_EVENT)
            else:
                os.killpg(os.getpgid(proc.pid), signal.SIGINT)
        except (ProcessLookupError, OSError):
            pass

        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            # aria2c did not shut down in time; last resort only.
            try:
                proc.kill()
                proc.wait(timeout=3)
            except Exception:
                pass

        self._cleanup_lock()
        self._notify("stopped", None)

    def restart(self) -> None:
        self.stop()
        self.start()

    # -- watchdog ----------------------------------------------------------

    def _watch(self) -> None:
        proc = self._proc
        if proc is None:
            return
        proc.wait()  # blocks until aria2c exits, for any reason
        if self._stopping.is_set():
            return  # we asked for this exit; not a crash

        self._notify("crashed", f"aria2c exited unexpectedly (code {proc.returncode})")
        self._cleanup_lock()

        if self._restart_count >= MAX_RESTART_ATTEMPTS:
            self._notify("failed", "aria2c crashed repeatedly; giving up automatic restarts")
            return

        self._restart_count += 1
        delay = RESTART_BACKOFF_SECONDS * self._restart_count
        self._notify("restarting", f"attempt {self._restart_count}/{MAX_RESTART_ATTEMPTS} in {delay:.0f}s")
        time.sleep(delay)
        if self._stopping.is_set():
            return
        try:
            self.start()
        except Aria2ProcessError as exc:
            self._notify("failed", str(exc))

    # -- helpers ------------------------------------------------------------

    def _write_lock(self) -> None:
        payload = {
            "pid": self._proc.pid if self._proc else -1,
            "port": self.rpc_port,
            "secret": self.rpc_secret,
            "started_at": time.time(),
        }
        try:
            self._lock_path.write_text(json.dumps(payload), encoding="utf-8")
        except OSError:
            pass

    def _cleanup_lock(self) -> None:
        try:
            self._lock_path.unlink(missing_ok=True)
        except OSError:
            pass

    def _notify(self, state: str, detail: Optional[str]) -> None:
        if self.on_state_change:
            try:
                self.on_state_change(state, detail)
            except Exception:
                pass

    @property
    def is_running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    @property
    def pid(self) -> Optional[int]:
        return self._proc.pid if self._proc else None
