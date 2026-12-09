#!/usr/bin/env python3
"""Catch the NSLU2 RedBoot Telnet window and inspect it without flash writes.

Only Ctrl-C is sent automatically. The interactive prompt accepts a small
allowlist of read-only RedBoot commands.
"""

from __future__ import annotations

import argparse
import select
import socket
import sys
import time


PROMPT = b"RedBoot>"
BOOT_COUNTDOWN = b"== Executing boot script"
# Keep an ARP/SYN handshake alive across the brief RedBoot startup window.
# A refused connection still returns immediately and is retried below.
CONNECT_TIMEOUT = 1.0
RETRY_DELAY = 0.02
INTERRUPT_INTERVAL = 0.1
RECEIVE_TIMEOUT = 0.025
CONNECTED_WAIT = 8.0
PROMPT_SETTLE = 0.2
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


class ConnectionStats:
    def __init__(self) -> None:
        self.saw_countdown = False
        self.interrupts_sent = 0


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
    interrupt_boot: bool = False, stats: ConnectionStats | None = None,
) -> bool:
    tail = b""
    last_interrupt = float("-inf")
    prompt_since = None
    while time.monotonic() < deadline:
        now = time.monotonic()
        # The autoboot script also prints "RedBoot> boot;exec ...". Wait briefly
        # for the rest of that line before accepting a bare interactive prompt.
        if prompt_since is not None and now - prompt_since >= PROMPT_SETTLE:
            # A command suffix could be queued if the process was descheduled.
            # Consume it before declaring the prompt interactive.
            try:
                readable, _, _ = select.select([connection], [], [], 0)
            except OSError:
                return False
            if not readable:
                return True
        if interrupt_boot and prompt_since is None and now - last_interrupt >= INTERRUPT_INTERVAL:
            try:
                connection.sendall(b"\x03")
            except OSError:
                return False
            last_interrupt = now
            if stats is not None:
                stats.interrupts_sent += 1
        connection.settimeout(min(RECEIVE_TIMEOUT, max(0.001, deadline - time.monotonic())))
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
        if data:
            tail = (tail + data)[-512:]
            if stats is not None and BOOT_COUNTDOWN in tail:
                stats.saw_countdown = True
            prompt_since = time.monotonic() if tail.rstrip(b" \t\r\n").endswith(PROMPT) else None
    return False


def catch(host: str, port: int, timeout: float) -> tuple[socket.socket, TelnetFilter] | None:
    start = time.monotonic()
    deadline = start + timeout
    last_error = "no connection"
    attempts = 0
    connections = 0
    countdowns = 0
    interrupts = 0
    while time.monotonic() < deadline:
        attempts += 1
        connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        connection.settimeout(min(CONNECT_TIMEOUT, max(0.001, deadline - time.monotonic())))
        try:
            connection.connect((host, port))
            connections += 1
            print(f"TCP connected after {time.monotonic() - start:.3f}s (attempt {attempts}).", flush=True)
            connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            telnet = TelnetFilter()
            stats = ConnectionStats()
            caught = receive_prompt(
                connection, telnet, min(deadline, time.monotonic() + CONNECTED_WAIT),
                interrupt_boot=True, stats=stats,
            )
            countdowns += stats.saw_countdown
            interrupts += stats.interrupts_sent
            if caught:
                print(f"RedBoot prompt confirmed after {time.monotonic() - start:.3f}s. ",
                      f"Sent {interrupts} Ctrl-C bytes over {connections} connection(s).", flush=True)
                return connection, telnet
            last_error = "connected, but no stable RedBoot prompt appeared"
        except OSError as error:
            if connections == 0:
                last_error = str(error)
        connection.close()
        time.sleep(min(RETRY_DELAY, max(0.0, deadline - time.monotonic())))
    print(f"\nNo RedBoot prompt within {timeout:g} seconds. ",
          f"TCP attempts: {attempts}; connections: {connections}; ",
          f"countdowns seen: {countdowns}; Ctrl-C bytes sent: {interrupts}. ",
          f"Last error: {last_error}.", file=sys.stderr)
    if connections == 0:
        print("Check the wired host route, ARP, and switch forwarding during the brief boot window.",
              file=sys.stderr)
    else:
        print("If the serial adapter is attached, disconnect it while catching RedBoot; ",
              "this unit may select the serial console first.", file=sys.stderr)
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
        "--expect-source", metavar="IP",
        help="stop before power-on if the host route uses a different source address",
    )
    parser.add_argument(
        "--timeout", type=float, default=90.0,
        help="seconds to wait, including repeated boot attempts (default: 90)",
    )
    args = parser.parse_args()
    if not 1 <= args.port <= 65535 or args.timeout <= 0:
        parser.error("--port must be 1..65535 and --timeout must be positive")
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route_probe:
            route_probe.connect((args.host, args.port))
            source = route_probe.getsockname()[0]
            print(f"Host route source: {source}", flush=True)
            if args.expect_source and source != args.expect_source:
                print(f"Expected source {args.expect_source}; fix the host route before power-on.",
                      file=sys.stderr)
                return 1
    except OSError as error:
        print(f"No IPv4 route to {args.host}: {error}", file=sys.stderr)
        return 1
    print("Leave the USB-UART adapter disconnected until RedBoot is halted on this unit.",
          flush=True)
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

