#!/usr/bin/env python3
"""Catch the NSLU2 RedBoot Telnet window and inspect it without flash writes.

The default prompt sends only Ctrl-C automatically and accepts a small
allowlist of read-only commands. Optional --console verifies RedBoot with
version, then sends commands typed by the user on the same socket.
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import errno
import json
import os
from pathlib import Path
import select
import socket
import sys
import tempfile
import time


PROMPT = b"RedBoot>"
BOOT_COUNTDOWN = b"== Executing boot script"
# The OEM RedBoot has been observed replying to a SYN almost five seconds
# after the host sent it. Keep the socket open long enough for that reply.
# A refused connection still returns immediately and is retried below.
CONNECT_TIMEOUT = 10.0
RETRY_DELAY = 0.02
INTERRUPT_INTERVAL = 0.1
RECEIVE_TIMEOUT = 0.025
CONNECTED_WAIT = 8.0
PROMPT_SETTLE = 0.2
CONSOLE_COMMAND_TIMEOUT = 10.0
CONSOLE_LOAD_TIMEOUT = 60.0
TRACE_DIRECTORY = Path(__file__).resolve().parents[1] / "out" / "diagnostics"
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
        self.wire_bytes = 0
        self.console_bytes = 0
        self.chunks = 0


class TraceLog:
    """Local JSONL diagnostics; never writes bytes received from RedBoot."""

    def __init__(self, path: Path, stream) -> None:
        self.path = path
        self.stream = stream
        self.started = time.monotonic()
        self.failed = False

    @classmethod
    def create(cls) -> TraceLog:
        TRACE_DIRECTORY.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        fd, name = tempfile.mkstemp(
            prefix=f"redboot-{stamp}-", suffix=".jsonl", dir=TRACE_DIRECTORY,
        )
        try:
            stream = os.fdopen(fd, "w", encoding="utf-8", buffering=1)
        except BaseException:
            os.close(fd)
            raise
        return cls(Path(name), stream)

    def elapsed(self, when: float | None = None) -> float:
        return round((time.monotonic() if when is None else when) - self.started, 6)

    def event(self, name: str, **details) -> None:
        if self.failed:
            return
        record = {
            "event": name,
            "utc": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "elapsed_s": self.elapsed(),
            **details,
        }
        try:
            self.stream.write(json.dumps(record, sort_keys=True) + "\n")
        except OSError as error:
            self.failed = True
            print(f"Trace write failed: {error}", file=sys.stderr)

    def close(self) -> None:
        try:
            self.stream.close()
        except OSError as error:
            print(f"Trace close failed: {error}", file=sys.stderr)


def connect_error(error: OSError) -> tuple[str, int | None, str | None]:
    """Return a portable category plus the actual OS error code and name."""
    code = error.errno
    if code is None:
        code = getattr(error, "winerror", None)
    name = errno.errorcode.get(code) if code is not None else None
    if isinstance(error, TimeoutError) or code in (errno.ETIMEDOUT, 10060):
        category = "timeout"
    elif isinstance(error, ConnectionRefusedError) or code in (errno.ECONNREFUSED, 10061):
        category = "refused"
    elif code in (errno.EHOSTUNREACH, errno.ENETUNREACH, 10051, 10065):
        category = "unreachable"
    else:
        category = "error"
    return category, code, name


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
    trace: TraceLog | None = None, attempt: int | None = None,
) -> bool:
    tail = b""
    last_interrupt = float("-inf")
    prompt_since = None
    outcome = "exception"
    try:
        while time.monotonic() < deadline:
            now = time.monotonic()
            # The autoboot script also prints "RedBoot> boot;exec ...". Wait briefly
            # for the rest of that line before accepting a bare interactive prompt.
            if prompt_since is not None and now - prompt_since >= PROMPT_SETTLE:
                # A command suffix could be queued if the process was descheduled.
                # Consume it before declaring the prompt interactive.
                try:
                    readable, _, _ = select.select([connection], [], [], 0)
                except (OSError, ValueError):
                    outcome = "select_error"
                    return False
                if not readable:
                    outcome = "prompt"
                    return True
            if interrupt_boot and prompt_since is None and now - last_interrupt >= INTERRUPT_INTERVAL:
                try:
                    connection.sendall(b"\x03")
                except OSError as error:
                    outcome = "interrupt_send_error"
                    if trace is not None:
                        trace.event("io_error", attempt=attempt, operation="send_ctrl_c",
                                    errno=error.errno, error_type=type(error).__name__)
                    return False
                last_interrupt = now
                if stats is not None:
                    stats.interrupts_sent += 1
                if trace is not None:
                    trace.event("ctrl_c", attempt=attempt)
            connection.settimeout(min(RECEIVE_TIMEOUT, max(0.001, deadline - time.monotonic())))
            try:
                chunk = connection.recv(4096)
            except socket.timeout:
                continue
            except OSError as error:
                outcome = "receive_error"
                if trace is not None:
                    trace.event("io_error", attempt=attempt, operation="recv",
                                errno=error.errno, error_type=type(error).__name__)
                return False
            if not chunk:
                outcome = "eof"
                return False
            data, replies = telnet.feed(chunk)
            if stats is not None:
                stats.wire_bytes += len(chunk)
                stats.console_bytes += len(data)
                stats.chunks += 1
            if trace is not None:
                trace.event("receive", attempt=attempt, wire_bytes=len(chunk),
                            console_bytes=len(data), telnet_reply_bytes=len(replies))
            if replies:
                try:
                    connection.sendall(replies)
                except OSError as error:
                    outcome = "telnet_reply_error"
                    if trace is not None:
                        trace.event("io_error", attempt=attempt, operation="send_telnet_reply",
                                    errno=error.errno, error_type=type(error).__name__)
                    return False
            show(data)
            if data:
                tail = (tail + data)[-512:]
                if stats is not None and not stats.saw_countdown and BOOT_COUNTDOWN in tail:
                    stats.saw_countdown = True
                    if trace is not None:
                        trace.event("countdown", attempt=attempt)
                candidate = tail.rstrip(b" \t\r\n").endswith(PROMPT)
                if candidate and prompt_since is None and trace is not None:
                    trace.event("prompt_candidate", attempt=attempt)
                prompt_since = time.monotonic() if candidate else None
        outcome = "deadline"
        return False
    finally:
        if trace is not None:
            trace.event("connected_end", attempt=attempt, outcome=outcome,
                        chunks=stats.chunks if stats is not None else None,
                        wire_bytes=stats.wire_bytes if stats is not None else None,
                        console_bytes=stats.console_bytes if stats is not None else None,
                        countdown_seen=stats.saw_countdown if stats is not None else None,
                        ctrl_c_sent=stats.interrupts_sent if stats is not None else None)


def catch(
    host: str, port: int, timeout: float, trace: TraceLog | None = None,
    connect_timeout: float = CONNECT_TIMEOUT,
) -> tuple[socket.socket, TelnetFilter] | None:
    start = time.monotonic()
    deadline = start + timeout
    last_error = "no connection"
    attempts = 0
    connections = 0
    countdowns = 0
    interrupts = 0
    histogram: Counter[str] = Counter()
    outcome = "exception"
    try:
        while time.monotonic() < deadline:
            connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            keep_connection = False
            try:
                connection.settimeout(min(connect_timeout, max(0.001, deadline - time.monotonic())))
                attempts += 1
                connect_started = time.monotonic()
                try:
                    connection.connect((host, port))
                except KeyboardInterrupt:
                    histogram["interrupted"] += 1
                    if trace is not None:
                        trace.event(
                            "connect_attempt", attempt=attempts,
                            start_s=trace.elapsed(connect_started),
                            duration_ms=round((time.monotonic() - connect_started) * 1000, 3),
                            result="interrupted", errno=None, errno_name=None,
                        )
                    raise
                except OSError as error:
                    connect_ended = time.monotonic()
                    category, code, name = connect_error(error)
                    key = f"{category}/{name or code}" if code is not None else category
                    histogram[key] += 1
                    if trace is not None:
                        trace.event(
                            "connect_attempt", attempt=attempts,
                            start_s=trace.elapsed(connect_started),
                            duration_ms=round((connect_ended - connect_started) * 1000, 3),
                            result=category, errno=code, errno_name=name,
                            error_type=type(error).__name__,
                        )
                    if connections == 0:
                        last_error = str(error)
                else:
                    connect_ended = time.monotonic()
                    connections += 1
                    histogram["connected"] += 1
                    if trace is not None:
                        trace.event(
                            "connect_attempt", attempt=attempts,
                            start_s=trace.elapsed(connect_started),
                            duration_ms=round((connect_ended - connect_started) * 1000, 3),
                            result="connected", errno=None, errno_name=None,
                            source_ip=connection.getsockname()[0],
                        )
                    print(f"TCP connected after {time.monotonic() - start:.3f}s (attempt {attempts}).", flush=True)
                    connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    telnet = TelnetFilter()
                    stats = ConnectionStats()
                    caught = receive_prompt(
                        connection, telnet, min(deadline, time.monotonic() + CONNECTED_WAIT),
                        interrupt_boot=True, stats=stats, trace=trace, attempt=attempts,
                    )
                    countdowns += stats.saw_countdown
                    interrupts += stats.interrupts_sent
                    if caught:
                        keep_connection = True
                        outcome = "prompt"
                        print(f"RedBoot prompt confirmed after {time.monotonic() - start:.3f}s. ",
                              f"Sent {interrupts} Ctrl-C bytes over {connections} connection(s).", flush=True)
                        return connection, telnet
                    last_error = "connected, but no stable RedBoot prompt appeared"
            finally:
                if not keep_connection:
                    connection.close()
            time.sleep(min(RETRY_DELAY, max(0.0, deadline - time.monotonic())))
        outcome = "no_prompt"
        histogram_text = ", ".join(f"{key}={count}" for key, count in sorted(histogram.items())) or "none"
        print(f"\nNo RedBoot prompt within {timeout:g} seconds. ",
              f"TCP attempts: {attempts}; connections: {connections}; ",
              f"countdowns seen: {countdowns}; Ctrl-C bytes sent: {interrupts}. ",
              f"Last error: {last_error}.", file=sys.stderr)
        print(f"TCP result histogram: {histogram_text}.", file=sys.stderr)
        if connections == 0:
            print("Check the wired host route, ARP, and switch forwarding during the brief boot window.",
                  file=sys.stderr)
        else:
            print("If the serial adapter is attached, disconnect it while catching RedBoot; ",
                  "this unit may select the serial console first.", file=sys.stderr)
        return None
    except KeyboardInterrupt:
        outcome = "interrupted"
        raise
    finally:
        if trace is not None:
            trace.event("summary", outcome=outcome, attempts=attempts,
                        connections=connections, countdowns_seen=countdowns,
                        ctrl_c_sent=interrupts, histogram=dict(sorted(histogram.items())),
                        last_error=last_error)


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


def console(
    connection: socket.socket, telnet: TelnetFilter, trace: TraceLog | None = None,
) -> bool:
    """Use the caught socket for commands after a read-only response check."""
    print("\nChecking that RedBoot still responds on this connection...")
    try:
        connection.sendall(b"version\r")
    except OSError as error:
        print(f"Could not verify RedBoot: {error}", file=sys.stderr)
        if trace is not None:
            trace.event("console_send_error", kind="version_check", errno=error.errno)
        return False
    if trace is not None:
        trace.event("console_send", kind="version_check", command_bytes=8)
    if not receive_prompt(
        connection, telnet, time.monotonic() + CONSOLE_COMMAND_TIMEOUT,
        stats=ConnectionStats(), trace=trace,
    ):
        print("RedBoot did not return a prompt after version; console was not opened.",
              file=sys.stderr)
        if trace is not None:
            trace.event("console_result", kind="version_check", prompt_returned=False)
        return False
    if trace is not None:
        trace.event("console_result", kind="version_check", prompt_returned=True)
    print("\nDirect RedBoot console. Type 'quit' or 'exit' to close this connection.")
    while True:
        try:
            command = input("console> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return True
        if command.lower() in ("quit", "exit"):
            return True
        if not command:
            continue
        if any(ord(char) < 32 or ord(char) == 127 for char in command):
            print("Enter one printable command per line.")
            continue
        try:
            payload = command.encode("ascii") + b"\r"
        except UnicodeEncodeError:
            print("RedBoot commands must use ASCII characters.")
            continue
        verb = command.split(maxsplit=1)[0].lower()
        kind = verb if verb in ("load", "exec") else "other"
        try:
            connection.sendall(payload)
        except OSError as error:
            print(f"Connection lost before the command was sent: {error}", file=sys.stderr)
            if trace is not None:
                trace.event("console_send_error", kind=kind, errno=error.errno)
            return False
        if trace is not None:
            trace.event("console_send", kind=kind, command_bytes=len(payload))
        wait = CONSOLE_LOAD_TIMEOUT if kind == "load" else CONSOLE_COMMAND_TIMEOUT
        returned = receive_prompt(
            connection, telnet, time.monotonic() + wait,
            stats=ConnectionStats(), trace=trace,
        )
        if trace is not None:
            trace.event("console_result", kind=kind, prompt_returned=returned)
        if returned:
            print()
            continue
        if kind == "exec":
            print("exec was sent; RedBoot did not return a prompt. Check serial output for the boot result.")
            return True
        print(f"RedBoot prompt did not return (waited up to {wait:g} seconds); the console is closing.",
              file=sys.stderr)
        return False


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
    parser.add_argument(
        "--connect-timeout", type=float, default=CONNECT_TIMEOUT,
        help=f"maximum seconds for each TCP handshake (default: {CONNECT_TIMEOUT:g})",
    )
    parser.add_argument(
        "--trace", action="store_true",
        help="write a unique local JSONL trace of connection timing and byte counts",
    )
    parser.add_argument(
        "--console", action="store_true",
        help="verify and use the caught RedBoot socket for direct commands",
    )
    args = parser.parse_args()
    if not 1 <= args.port <= 65535 or args.timeout <= 0 or args.connect_timeout <= 0:
        parser.error("--port must be 1..65535 and timeouts must be positive")
    try:
        trace = TraceLog.create() if args.trace else None
    except OSError as error:
        print(f"Could not create trace file: {error}", file=sys.stderr)
        return 1
    try:
        if trace is not None:
            print(f"Trace file: {trace.path}", flush=True)
            trace.event("session_start", host=args.host, port=args.port,
                        timeout_s=args.timeout, expected_source=args.expect_source,
                        connect_timeout_s=args.connect_timeout, retry_delay_s=RETRY_DELAY,
                        console=args.console)
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route_probe:
                route_probe.connect((args.host, args.port))
                source = route_probe.getsockname()[0]
                print(f"Host route source: {source}", flush=True)
                if trace is not None:
                    trace.event("route", source_ip=source)
                if args.expect_source and source != args.expect_source:
                    print(f"Expected source {args.expect_source}; fix the host route before power-on.",
                          file=sys.stderr)
                    if trace is not None:
                        trace.event("route_mismatch", expected_source=args.expect_source,
                                    source_ip=source)
                    return 1
        except OSError as error:
            print(f"No IPv4 route to {args.host}: {error}", file=sys.stderr)
            if trace is not None:
                category, code, name = connect_error(error)
                trace.event("route_error", result=category, errno=code,
                            errno_name=name, error_type=type(error).__name__)
            return 1
        print("Leave the USB-UART adapter disconnected until RedBoot is halted on this unit.",
              flush=True)
        print(f"Waiting for {args.host}:{args.port}; power on the NSLU2 now.", flush=True)
        result = catch(args.host, args.port, args.timeout, trace=trace,
                       connect_timeout=args.connect_timeout)
        if result is None:
            return 1
        connection, telnet = result
        with connection:
            if args.console:
                return 0 if console(connection, telnet, trace=trace) else 1
            inventory(connection, telnet)
        return 0
    except KeyboardInterrupt:
        if trace is not None:
            trace.event("interrupted")
        print("\nInterrupted.", file=sys.stderr)
        return 130
    except Exception as error:
        if trace is not None:
            trace.event("exception", error_type=type(error).__name__)
        raise
    finally:
        if trace is not None:
            trace.close()


if __name__ == "__main__":
    raise SystemExit(main())
