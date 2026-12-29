import json
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from core.aria2.binary import find_aria2c
from core.aria2.client import Client
from core.aria2.process import Aria2ProcessManager, _request_rpc_shutdown
from core.util.processes import background_process_kwargs


class BackgroundProcessTests(unittest.TestCase):
    def test_windows_helpers_have_no_console(self):
        with patch("core.util.processes.sys.platform", "win32"), patch.object(
            subprocess, "CREATE_NO_WINDOW", 0x08000000, create=True
        ):
            kwargs = background_process_kwargs()
        self.assertEqual(kwargs["creationflags"], 0x08000000)
        self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
        self.assertNotIn("start_new_session", kwargs)

    def test_unix_helpers_are_detached_from_terminal(self):
        for platform in ("darwin", "linux"):
            with self.subTest(platform=platform), patch("core.util.processes.sys.platform", platform):
                kwargs = background_process_kwargs()
            self.assertTrue(kwargs["start_new_session"])
            self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
            self.assertNotIn("creationflags", kwargs)

    def test_real_helper_has_no_console_or_controlling_terminal(self):
        code = """
import json, os, sys
if sys.platform == 'win32':
    import ctypes
    console = bool(ctypes.windll.kernel32.GetConsoleWindow())
else:
    console = os.getsid(0) != os.getpid()
print(json.dumps({'console': console, 'stdin': sys.stdin.read()}))
"""
        completed = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True,
            check=True, timeout=10, **background_process_kwargs(),
        )
        self.assertEqual(json.loads(completed.stdout), {"console": False, "stdin": ""})


class ProcessShutdownTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        data_dir = patch("core.aria2.process.get_user_data_dir", return_value=Path(directory.name))
        data_dir.start()
        self.addCleanup(data_dir.stop)
        self.manager = Aria2ProcessManager(rpc_port=16800, rpc_secret="test-secret")
        self.proc = Mock(pid=1234)
        self.proc.poll.return_value = None
        self.manager._proc = self.proc

    def test_windows_shutdown_uses_rpc_without_console_signals(self):
        with patch("core.aria2.process.sys.platform", "win32"), patch(
            "core.aria2.process._request_rpc_shutdown", return_value=True
        ) as shutdown, patch("core.aria2.process.os.kill") as kill:
            self.manager.stop(timeout=4)
        shutdown.assert_called_once_with(16800, "test-secret")
        kill.assert_not_called()
        self.proc.wait.assert_called_once_with(timeout=4)
        self.proc.kill.assert_not_called()

    def test_windows_unresponsive_daemon_is_killed_only_after_timeout(self):
        self.proc.wait.side_effect = [subprocess.TimeoutExpired("aria2c", 4), None]
        with patch("core.aria2.process.sys.platform", "win32"), patch(
            "core.aria2.process._request_rpc_shutdown", return_value=False
        ):
            self.manager.stop(timeout=4)
        self.assertEqual(self.proc.wait.call_args_list[0].kwargs, {"timeout": 4})
        self.proc.kill.assert_called_once_with()
        self.assertTrue(self.manager._stopping.is_set())

    def test_unix_shutdown_signals_only_child_process_group(self):
        for platform in ("darwin", "linux"):
            with self.subTest(platform=platform), patch(
                "core.aria2.process.sys.platform", platform
            ), patch("core.aria2.process.os.getpgid", return_value=1234, create=True), patch(
                "core.aria2.process.os.killpg", create=True
            ) as killpg, patch("core.aria2.process._request_rpc_shutdown") as shutdown:
                self.manager.stop(timeout=4)
                killpg.assert_called_once_with(1234, signal.SIGINT)
                shutdown.assert_not_called()
                self.proc.kill.assert_not_called()

    def test_rpc_shutdown_sends_authenticated_request(self):
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.read.return_value = b'{"result":"OK"}'
        with patch("core.aria2.process.urllib.request.urlopen", return_value=response) as urlopen:
            self.assertTrue(_request_rpc_shutdown(16800, "test-secret"))
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "http://127.0.0.1:16800/jsonrpc")
        payload = json.loads(request.data)
        self.assertEqual(payload["method"], "aria2.shutdown")
        self.assertEqual(payload["params"], ["token:test-secret"])


class Aria2LifecycleTests(unittest.TestCase):
    def test_real_daemon_saves_and_restores_session_without_terminal(self):
        binary = find_aria2c()
        if binary is None:
            self.skipTest("aria2c is not installed")
        # Use an isolated data directory and free local port, never the user's session.
        with tempfile.TemporaryDirectory() as directory, socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
            listener.close()
            root = Path(directory)
            with patch("core.aria2.process.get_user_data_dir", return_value=root):
                manager = Aria2ProcessManager(rpc_port=port, binary_path=str(binary))
            client = Client(port=port, secret=manager.rpc_secret, timeout=1)

            def wait_ready():
                deadline = time.monotonic() + 10
                while time.monotonic() < deadline:
                    try:
                        client.get_version()
                        return
                    except Exception:
                        time.sleep(0.05)
                self.fail("aria2 RPC did not become ready")

            try:
                manager.start()
                wait_ready()
                client.add_uri(["https://example.invalid/goliath-session-test.zip"], {"pause": "true"})
                with patch.object(manager._proc, "kill", wraps=manager._proc.kill) as kill:
                    manager.stop()
                    kill.assert_not_called()
                manager._watchdog.join(timeout=2)
                self.assertFalse(manager.is_running)
                self.assertFalse((root / "aria2.lock").exists())
                self.assertIn("goliath-session-test.zip", (root / "aria2.session").read_text())
                manager.start()
                wait_ready()
                downloads = client.tell_waiting(0, 10)
                self.assertEqual(len(downloads), 1)
                self.assertEqual(downloads[0]["status"], "paused")
            finally:
                manager.stop()
                if manager._watchdog:
                    manager._watchdog.join(timeout=2)
