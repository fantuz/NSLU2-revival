"""Local fake-RedBoot tests for the network catch helper."""

from __future__ import annotations

import contextlib
import errno
import importlib.util
import io
import json
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch


HELPER = Path(__file__).resolve().parents[1] / "scripts" / "catch-redboot.py"
SPEC = importlib.util.spec_from_file_location("catch_redboot", HELPER)
assert SPEC is not None and SPEC.loader is not None
redboot = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(redboot)


class RecordingConnection:
    def __init__(self) -> None:
        self.sent = []

    def sendall(self, data: bytes) -> None:
        self.sent.append(data)


class CatchRedBootTests(unittest.TestCase):
    def test_trace_creates_unique_local_jsonl_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(redboot, "TRACE_DIRECTORY", Path(directory)):
                first = redboot.TraceLog.create()
                second = redboot.TraceLog.create()
            try:
                self.assertNotEqual(first.path, second.path)
                first.event("sample", duration_ms=12.5, result="timeout")
            finally:
                first.close()
                second.close()
            record = json.loads(first.path.read_text(encoding="utf-8").splitlines()[0])
            self.assertEqual(record["event"], "sample")
            self.assertEqual(record["duration_ms"], 12.5)
            self.assertIn("utc", record)
            self.assertIn("elapsed_s", record)
            self.assertTrue(first.stream.closed)

    def test_trace_records_each_refused_attempt_and_final_histogram(self) -> None:
        # A bound but non-listening loopback port is reserved and refuses TCP.
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as reserved:
            reserved.bind(("127.0.0.1", 0))
            port = reserved.getsockname()[1]
            with tempfile.TemporaryDirectory() as directory:
                with patch.object(redboot, "TRACE_DIRECTORY", Path(directory)):
                    trace = redboot.TraceLog.create()
                stderr = io.StringIO()
                try:
                    with contextlib.redirect_stderr(stderr):
                        result = redboot.catch("127.0.0.1", port, timeout=0.08, trace=trace)
                finally:
                    trace.close()
                self.assertIsNone(result)
                records = [json.loads(line) for line in trace.path.read_text(encoding="utf-8").splitlines()]
        attempts = [record for record in records if record["event"] == "connect_attempt"]
        self.assertGreaterEqual(len(attempts), 1)
        self.assertTrue(all(record["result"] == "refused" for record in attempts))
        self.assertTrue(all(isinstance(record["errno"], int) for record in attempts))
        self.assertTrue(all(record["start_s"] >= 0 for record in attempts))
        self.assertTrue(all(record["duration_ms"] >= 0 for record in attempts))
        summary = records[-1]
        self.assertEqual(summary["event"], "summary")
        self.assertEqual(summary["attempts"], len(attempts))
        self.assertEqual(sum(summary["histogram"].values()), len(attempts))
        self.assertIn("TCP result histogram: refused/", stderr.getvalue())

    def test_connect_error_distinguishes_timeout_and_unreachable(self) -> None:
        self.assertEqual(redboot.connect_error(socket.timeout())[0], "timeout")
        self.assertEqual(
            redboot.connect_error(OSError(errno.EHOSTUNREACH, "unreachable"))[:2],
            ("unreachable", errno.EHOSTUNREACH),
        )

    def test_interrupt_after_delayed_boot_banner_catches_prompt(self) -> None:
        """An early Ctrl-C alone is insufficient; another must follow the banner."""
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(5)
        port = listener.getsockname()[1]
        observed = {"early": b"", "late": b""}
        server_errors = []
        client_done = threading.Event()

        def fake_redboot() -> None:
            try:
                with listener:
                    connection, _ = listener.accept()
                    with connection:
                        connection.settimeout(0.05)
                        # Ignore interrupts until the boot script is ready.
                        ready_at = time.monotonic() + 3.4
                        while time.monotonic() < ready_at:
                            try:
                                observed["early"] += connection.recv(1024)
                            except socket.timeout:
                                pass
                        connection.sendall(
                            b"\xff\xfb\x01== Executing boot script in 1.900 "
                            b"seconds - enter ^C to abort\r\n"
                        )
                        deadline = time.monotonic() + 3
                        while time.monotonic() < deadline:
                            try:
                                chunk = connection.recv(1024)
                            except socket.timeout:
                                continue
                            if not chunk:
                                break
                            observed["late"] += chunk
                            if b"\x03" in observed["late"]:
                                connection.sendall(b"^C\r\nRedBoot> ")
                                client_done.wait(timeout=2)
                                return
                        raise AssertionError("No Ctrl-C arrived after the boot banner")
            except Exception as error:  # Pass thread errors back to the test.
                server_errors.append(error)

        server = threading.Thread(target=fake_redboot, daemon=True)
        server.start()
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(redboot, "TRACE_DIRECTORY", Path(directory)):
                trace = redboot.TraceLog.create()
            try:
                with contextlib.redirect_stdout(output):
                    result = redboot.catch("127.0.0.1", port, timeout=6, trace=trace)
            finally:
                client_done.set()
                trace.close()
            trace_text = trace.path.read_text(encoding="utf-8")
            records = [json.loads(line) for line in trace_text.splitlines()]
        if result is not None:
            result[0].close()
        server.join(timeout=5)

        self.assertFalse(server.is_alive(), "fake server did not finish")
        self.assertFalse(server_errors, server_errors)
        self.assertIsNotNone(result, "helper did not catch RedBoot")
        self.assertIn(b"\x03", observed["early"])
        self.assertIn(b"\x03", observed["late"])
        self.assertIn("RedBoot>", output.getvalue())
        self.assertNotIn("RedBoot>", trace_text)
        self.assertNotIn("Executing boot script", trace_text)
        self.assertTrue(any(record["event"] == "countdown" for record in records))
        self.assertTrue(any(record["event"] == "receive" and record["wire_bytes"] > 0
                            for record in records))
        self.assertTrue(any(record["event"] == "ctrl_c" for record in records))
        self.assertEqual([record for record in records if record["event"] == "connected_end"][-1]["outcome"],
                         "prompt")

    def test_trace_closes_on_keyboard_interrupt_and_exception(self) -> None:
        for error, expected_status in ((KeyboardInterrupt(), 130), (RuntimeError("test"), None)):
            with self.subTest(error=type(error).__name__):
                with tempfile.TemporaryDirectory() as directory:
                    with patch.object(redboot, "TRACE_DIRECTORY", Path(directory)):
                        trace = redboot.TraceLog.create()
                    with patch.object(redboot.TraceLog, "create", return_value=trace), \
                         patch.object(redboot, "catch", side_effect=error), \
                         patch.object(sys, "argv", ["catch-redboot.py", "--host", "127.0.0.1", "--trace"]), \
                         contextlib.redirect_stdout(io.StringIO()), \
                         contextlib.redirect_stderr(io.StringIO()):
                        if expected_status is None:
                            with self.assertRaises(RuntimeError):
                                redboot.main()
                        else:
                            self.assertEqual(redboot.main(), expected_status)
                    self.assertTrue(trace.stream.closed)

    def test_autoboot_command_is_not_mistaken_for_interactive_prompt(self) -> None:
        """Autoboot may print a prompt prefix before the command text arrives."""
        client, server = socket.socketpair()

        def fake_autoboot() -> None:
            with server:
                server.sendall(b"RedBoot>")
                time.sleep(0.05)
                server.sendall(b" boot;exec 0x01d00000\r\n")

        thread = threading.Thread(target=fake_autoboot, daemon=True)
        thread.start()
        output = io.StringIO()
        with client:
            with contextlib.redirect_stdout(output):
                caught = redboot.receive_prompt(
                    client, redboot.TelnetFilter(), time.monotonic() + 1,
                    interrupt_boot=True,
                )
        thread.join(timeout=2)
        self.assertFalse(thread.is_alive())
        self.assertFalse(caught)
        self.assertIn("RedBoot> boot;exec", output.getvalue())

    def test_console_requires_version_response_before_input(self) -> None:
        connection = RecordingConnection()
        telnet = redboot.TelnetFilter()
        with patch.object(redboot, "receive_prompt", return_value=False) as receive, \
             patch("builtins.input") as read_input, \
             contextlib.redirect_stdout(io.StringIO()), \
             contextlib.redirect_stderr(io.StringIO()):
            self.assertFalse(redboot.console(connection, telnet))
        self.assertEqual(connection.sent, [b"version\r"])
        self.assertIs(receive.call_args.args[0], connection)
        self.assertIs(receive.call_args.args[1], telnet)
        read_input.assert_not_called()

    def test_console_load_wait_and_exec_handoff_on_same_socket(self) -> None:
        connection = RecordingConnection()
        telnet = redboot.TelnetFilter()
        output = io.StringIO()
        errors = io.StringIO()
        replies = iter((True, True, False))
        waits = []

        def fake_receive(_connection, _telnet, deadline, **_kwargs):
            waits.append(deadline - time.monotonic())
            return next(replies)

        with tempfile.TemporaryDirectory() as directory:
            with patch.object(redboot, "TRACE_DIRECTORY", Path(directory)):
                trace = redboot.TraceLog.create()
            try:
                with patch.object(redboot, "receive_prompt", side_effect=fake_receive) as receive, \
                     patch("builtins.input", side_effect=["load -r image.bin", "exec"]), \
                     contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                    self.assertTrue(redboot.console(connection, telnet, trace=trace))
            finally:
                trace.close()
            trace_text = trace.path.read_text(encoding="utf-8")
        self.assertEqual(connection.sent, [b"version\r", b"load -r image.bin\r", b"exec\r"])
        self.assertEqual(receive.call_count, 3)
        self.assertGreater(waits[1], 59)
        self.assertGreater(waits[2], 9)
        self.assertIn("Check serial output for the boot result", output.getvalue())
        self.assertEqual(errors.getvalue(), "")
        self.assertNotIn("image.bin", trace_text)
        self.assertIn('"kind": "load"', trace_text)
        self.assertIn('"kind": "exec"', trace_text)

    def test_console_quit_is_local(self) -> None:
        connection = RecordingConnection()
        with patch.object(redboot, "receive_prompt", return_value=True), \
             patch("builtins.input", return_value="quit"), \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(redboot.console(connection, redboot.TelnetFilter()))
        self.assertEqual(connection.sent, [b"version\r"])

    def test_main_console_receives_caught_socket(self) -> None:
        client, server = socket.socketpair()
        telnet = redboot.TelnetFilter()
        with server, patch.object(redboot, "catch", return_value=(client, telnet)), \
             patch.object(redboot, "console", return_value=True) as console, \
             patch.object(sys, "argv", ["catch-redboot.py", "--host", "127.0.0.1", "--console"]), \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(redboot.main(), 0)
        console.assert_called_once_with(client, telnet, trace=None)
        self.assertEqual(client.fileno(), -1)

    def test_main_passes_custom_tcp_connect_timeout(self) -> None:
        with patch.object(redboot, "catch", return_value=None) as catch, \
             patch.object(sys, "argv", ["catch-redboot.py", "--host", "127.0.0.1",
                                       "--connect-timeout", "15"]), \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(redboot.main(), 1)
        catch.assert_called_once_with("127.0.0.1", 9000, 90.0, trace=None,
                                      connect_timeout=15.0)

    def test_inventory_rejects_flash_erase(self) -> None:
        connection = RecordingConnection()
        output = io.StringIO()
        with patch("builtins.input", side_effect=["fis erase", "quit"]):
            with contextlib.redirect_stdout(output):
                redboot.inventory(connection, redboot.TelnetFilter())

        self.assertEqual(connection.sent, [])
        self.assertIn("Rejected", output.getvalue())


if __name__ == "__main__":
    unittest.main()
