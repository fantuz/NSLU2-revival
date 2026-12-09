"""Local fake-RedBoot tests for the network catch helper."""

from __future__ import annotations

import contextlib
import importlib.util
import io
from pathlib import Path
import socket
import threading
import time
import unittest
from unittest.mock import patch


HELPER = Path(__file__).resolve().parents[1] / "scripts" / "catch-redboot.py"
SPEC = importlib.util.spec_from_file_location("catch_redboot", HELPER)
assert SPEC is not None and SPEC.loader is not None
redboot = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(redboot)


class CatchRedBootTests(unittest.TestCase):
    def test_interrupt_after_delayed_boot_banner_catches_prompt(self) -> None:
        """An early Ctrl-C alone is insufficient; another must follow the banner."""
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(5)
        port = listener.getsockname()[1]
        observed = {"early": b"", "late": b""}
        server_errors = []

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
                                time.sleep(0.35)
                                return
                        raise AssertionError("No Ctrl-C arrived after the boot banner")
            except Exception as error:  # Pass thread errors back to the test.
                server_errors.append(error)

        server = threading.Thread(target=fake_redboot, daemon=True)
        server.start()
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = redboot.catch("127.0.0.1", port, timeout=6)
        if result is not None:
            result[0].close()
        server.join(timeout=5)

        self.assertFalse(server.is_alive(), "fake server did not finish")
        self.assertFalse(server_errors, server_errors)
        self.assertIsNotNone(result, "helper did not catch RedBoot")
        self.assertIn(b"\x03", observed["early"])
        self.assertIn(b"\x03", observed["late"])
        self.assertIn("RedBoot>", output.getvalue())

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

    def test_inventory_rejects_flash_erase(self) -> None:
        class RecordingConnection:
            def __init__(self) -> None:
                self.sent = []

            def sendall(self, data: bytes) -> None:
                self.sent.append(data)

        connection = RecordingConnection()
        output = io.StringIO()
        with patch("builtins.input", side_effect=["fis erase", "quit"]):
            with contextlib.redirect_stdout(output):
                redboot.inventory(connection, redboot.TelnetFilter())

        self.assertEqual(connection.sent, [])
        self.assertIn("Rejected", output.getvalue())


if __name__ == "__main__":
    unittest.main()

