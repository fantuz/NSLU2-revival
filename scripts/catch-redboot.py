#!/usr/bin/env python3
"""Catch the NSLU2 RedBoot Telnet window and inspect it without flash writes.

Only Ctrl-C is sent automatically. The interactive prompt accepts a small
allowlist of read-only RedBoot commands.
"""

from __future__ import annotations

import argparse
import socket
import sys
import time


PROMPT = b"RedBoot>"
READ_ONLY_COMMANDS = {
    "help",
    "help load",
    "help exec",
    "help ip_address",
    "version",
    "fis list",
    "fis free",
    "fconfig -l",
    "ip_address",
}


class TelnetFilter:
    """Remove Telnet controls and decline optional negotiation."""

    def __init__(self) -> None:
        self.state = "data"
        self.negotiation = 0

    def feed(self, chunk: bytes) -> tuple[bytes, bytes]:
        output = bytearray()
        replies = bytearray()
        for byte in chunk:
            if self.state == "data":
                if byte == 255:  # IAC
                    self.state = "iac"
                elif byte != 0:  # Telnet NVT may follow CR with NUL
                    output.append(byte)
            elif self.state == "iac":
                if byte == 255:  # Escaped literal 0xff
                    output.append(byte)
                    self.state = "data"
                elif byte in (251, 252, 253, 254):  # WILL, WONT, DO, DONT
                    self.negotiation = byte
                    self.state = "option"
                elif byte == 250:  # SB
                    self.state = "subnegotiation"
                else:
                    self.state = "data"
            elif self.state == "option":
                if self.negotiation == 251:  # WILL -> DONT
                    replies.extend((255, 254, byte))
                elif self.negotiation == 253:  # DO -> WONT
                    replies.extend((255, 252, byte))
                self.state = "data"
            elif self.state == "subnegotiation":
                if byte == 255:
                    self.state = "subnegotiation_iac"
            elif self.state == "subnegotiation_iac":
                self.state = "data" if byte == 240 else "subnegotiation"
        return bytes(output), bytes(replies)


def show(data: bytes) -> None:
    sys.stdout.write(data.decode("utf-8", errors="replace"))
    sys.stdout.flush()


def receive_prompt(
    connection: socket.socket, telnet: TelnetFilter, deadline: float,
    interrupt_boot: bool = False,
) -> bool:
    tail = b""
    last_interrupt = 0.0
    while time.monotonic() < deadline:
        if interrupt_boot and time.monotonic() - last_interrupt >= 0.2:
            try:
                connection.sendall(b"\x03")
            except OSError:
                return False
            last_interrupt = time.monotonic()
        connection.settimeout(min(0.1, max(0.01, deadline - time.monotonic())))
        try:
            chunk = connection.recv(4096)
        except socket.timeout:
            continue
        except OSError:
            return False
        if not chunk:
            return False
        data, replies = telnet.feed(chunk)
        if replies:
            try:
                connection.sendall(replies)
            except OSError:
                return False
        show(data)
        tail = (tail + data)[-512:]
        if PROMPT in tail:
            return True
    return False


def catch(host: str, port: int, timeout: float) -> tuple[socket.socket, TelnetFilter] | None:
    deadline = time.monotonic() + timeout
    last_error = "no connection"
    while time.monotonic() < deadline:
        connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        connection.settimeout(0.15)
        try:
            connection.connect((host, port))
            connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            telnet = TelnetFilter()
            if receive_prompt(
                connection, telnet, min(deadline, time.monotonic() + 3.0),
                interrupt_boot=True,
            ):
                return connection, telnet
            last_error = "connected, but no RedBoot prompt appeared"
        except OSError as error:
            last_error = str(error)
        connection.close()
        time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
    print(f"\nNo RedBoot prompt within {timeout:g} seconds ({last_error}).", file=sys.stderr)
    return None


def inventory(connection: socket.socket, telnet: TelnetFilter) -> None:
    print("\nCaught RedBoot. Allowed read-only commands:")
    print("  " + ", ".join(sorted(READ_ONLY_COMMANDS)))
    print("Type 'quit' to close this connection; RedBoot will stay halted.")
    print("No flash commands are accepted.")
    while True:
        try:
            command = input("inventory> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        command = " ".join(command.split())
        if command in ("quit", "exit"):
            return
        if not command:
            continue
        if command not in READ_ONLY_COMMANDS:
            print("Rejected: this helper accepts only the listed read-only commands.")
            continue
        try:
            connection.sendall(command.encode("ascii") + b"\r")
        except OSError as error:
            print(f"Connection lost: {error}", file=sys.stderr)
            return
        if not receive_prompt(connection, telnet, time.monotonic() + 10.0):
            print("\nConnection closed or RedBoot prompt did not return.", file=sys.stderr)
            return
        print()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="192.168.0.1", help="RedBoot address")
    parser.add_argument("--port", type=int, default=9000, help="RedBoot Telnet port")
    parser.add_argument(
        "--timeout", type=float, default=90.0,
        help="seconds to wait, including repeated boot attempts (default: 90)",
    )
    args = parser.parse_args()
    if not 1 <= args.port <= 65535 or args.timeout <= 0:
        parser.error("--port must be 1..65535 and --timeout must be positive")
    print(f"Waiting for {args.host}:{args.port}; power on the NSLU2 now.", flush=True)
    result = catch(args.host, args.port, args.timeout)
    if result is None:
        return 1
    connection, telnet = result
    with connection:
        inventory(connection, telnet)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

