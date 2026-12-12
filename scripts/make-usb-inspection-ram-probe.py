#!/usr/bin/env python3
"""Build the guarded, read-only NSLU2 USB-inspection RAM probe.

The output is deliberately not a flash image.  It is a raw zImage with a
patched appended DTB plus a separate uncompressed newc initramfs.  The build
checks the expected static block nodes, inspection helper, DTB values, and
conservative address bounds before producing either boot candidate.
"""

import argparse
import hashlib
import io
import json
import lzma
from pathlib import Path
import re
import stat
import struct
import subprocess
import tarfile
import tempfile


KERNEL_SHA256 = "a4dde8bab2dec277bdc8717b0576f7a9a033d079dd7f7443117a18a805e5e0d9"
KERNEL_SIZE = 3_141_155
KERNEL_BASE = 0x01000000
INITRAMFS_BASE = 0x01D00000
REDBOOT_FREE_END = 0x01FF3000
RAM_ONLY_BOOTARGS = "console=ttyS0,115200n8 root=/dev/ram ro rdinit=/init"
XZ_MAGIC = b"\xfd7zXZ\x00"
FDT_MAGIC = b"\xd0\x0d\xfe\xed"
EXPECTED_USB_SERIAL = "4C530599950804111501"
EXPECTED_LABEL = "NSLU2ROOT"
EXPECTED_UUID = "832aa223-f21c-49bc-aa9a-d960e51333be"
EXPECTED_ROOTFS_HASH_PATHS = (
    "bin/busybox",
    "bin/ubus",
    "sbin/init",
    "sbin/procd",
    "sbin/ubusd",
    "sbin/netifd",
    "lib/libc.so",
    "etc/preinit",
    "etc/inittab",
    "etc/init.d/boot",
    "etc/init.d/network",
    "lib/functions.sh",
    "lib/functions/preinit.sh",
    "lib/functions/system.sh",
    "lib/preinit/99_10_run_init",
    "lib/netifd/proto/dhcp.sh",
    "lib/netifd/dhcp.script",
    "lib/modules/6.12.33/modules.builtin",
    "etc/apk/arch",
    "lib/apk/db/installed",
    "lib/firmware/NPE-B",
    "bin/config_generate",
    "etc/board.d/02_network",
    "etc/openwrt_release",
)
DIAGNOSTIC_BASELINE_BYTES = 623_460
DIAGNOSTIC_BUDGET_BYTES = 786_432


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pad4(stream):
    stream.write(b"\0" * (-stream.tell() % 4))


def write_newc_entry(stream, inode, name, mode, uid, gid, mtime, data,
                     rdevmajor=0, rdevminor=0):
    name_bytes = name.encode("utf-8") + b"\0"
    fields = (inode, mode, uid, gid, 1, mtime, len(data), 0, 0,
              rdevmajor, rdevminor, len(name_bytes), 0)
    header = b"070701" + b"".join(f"{value:08x}".encode("ascii") for value in fields)
    assert len(header) == 110
    stream.write(header)
    stream.write(name_bytes)
    pad4(stream)
    stream.write(data)
    pad4(stream)


def _require_regular(entries, path, *, executable=False, nonempty=True):
    if path not in entries or not stat.S_ISREG(entries[path][0]):
        raise ValueError(f"USB inspection rootfs missing regular {path}")
    if nonempty and not entries[path][4]:
        raise ValueError(f"USB inspection rootfs has empty {path}")
    if executable and not entries[path][0] & stat.S_IXUSR:
        raise ValueError(f"USB inspection rootfs helper is not executable: {path}")


def _require_block(entries, path, major, minor):
    if path not in entries or not stat.S_ISBLK(entries[path][0]):
        raise ValueError(f"USB inspection rootfs missing block device /{path}")
    if entries[path][5:] != (major, minor):
        raise ValueError(
            f"Wrong /{path} major/minor: {entries[path][5:]} != {(major, minor)}"
        )
    if stat.S_IMODE(entries[path][0]) != 0o600:
        raise ValueError(f"Wrong /{path} mode; expected 0600")


def validate_entries(entries):
    _require_regular(entries, "sbin/init", executable=True)
    if "bin/sh" not in entries or not stat.S_ISLNK(entries["bin/sh"][0]):
        raise ValueError("The mini rootfs has no BusyBox /bin/sh symlink")
    if "dev/console" not in entries or not stat.S_ISCHR(entries["dev/console"][0]):
        raise ValueError("The mini rootfs has no /dev/console device")
    if entries["dev/console"][5:] != (5, 1):
        raise ValueError("Wrong /dev/console major/minor")

    for path in ("lib/firmware/NPE-B", "etc/udhcpc.script",
                 "sbin/ram-login", "sbin/read-factory-mac", "sbin/wait-crng",
                 "sbin/nslu2-shutdown", "sbin/nslu2-buttond",
                 "sbin/nslu2-test-ram", "sbin/nslu2-test"):
        _require_regular(entries, path)
    for path in ("etc/udhcpc.script", "sbin/ram-login",
                 "sbin/read-factory-mac", "sbin/wait-crng",
                 "sbin/nslu2-shutdown", "sbin/nslu2-buttond",
                 "sbin/nslu2-test-ram", "sbin/nslu2-test"):
        _require_regular(entries, path, executable=True)

    buttond = entries["sbin/nslu2-buttond"][4]
    if (len(buttond) < 20 or buttond[:4] != b"\x7fELF" or
            buttond[4] != 1 or buttond[5] != 2 or
            struct.unpack_from(">H", buttond, 18)[0] != 40):
        raise ValueError("Packed button listener is not 32-bit big-endian ARM ELF")
    for marker in (b"NSLU2_BUTTON_POWER_REQUEST",
                   b"NSLU2_BUTTON_BACKEND: evdev",
                   b"NSLU2_BUTTON_BACKEND: gpio-sysfs gpio=5",
                   b"NSLU2_BUTTON_SELFTEST_OK"):
        if marker not in buttond:
            raise ValueError(f"Packed button listener missing marker: {marker!r}")
    for forbidden in (b"/sbin/halt", b"/sbin/poweroff", b"/sbin/reboot"):
        if forbidden in buttond:
            raise ValueError(
                f"Button listener bypasses PID 1 cleanup path: {forbidden!r}"
            )

    init = entries["sbin/init"][4]
    init_required = (
        b"trap 'shutdown_request halt' USR1",
        b"trap 'shutdown_request poweroff' USR2",
        b"trap 'shutdown_request reboot' TERM",
        b'/sbin/nslu2-shutdown "$action"',
        b"/sbin/nslu2-buttond &",
        b"NSLU2_TEST_ATTESTATION_READY: schema=1",
        b"/tmp/nslu2-ram-attestation",
        b"sha256sum /tmp/nslu2-ram-tests.log",
    )
    for marker in init_required:
        if init.count(marker) != 1:
            raise ValueError(
                f"PID 1 init missing or duplicating shutdown literal: {marker!r}"
            )

    if init.count(b"/sbin/nslu2-test-ram") != 1:
        raise ValueError("PID 1 must auto-run the RAM test helper exactly once")
    for forbidden in (b"/sbin/nslu2-test disk", b"/sbin/nslu2-test all",
                      b"/sbin/nslu2-test campaign",
                      b"/sbin/inspect-usb-readonly"):
        if forbidden in init:
            raise ValueError(f"PID 1 contains forbidden disk-test path: {forbidden!r}")

    ram_test = entries["sbin/nslu2-test-ram"][4]
    for marker in (b"NSLU2_TEST_BEGIN: suite=ram",
                   b"NSLU2_TEST_PASS: ram.",
                   b"NSLU2_TEST_FAIL: ram.",
                   b"NSLU2_TEST_WARN: ram.",
                   b"NSLU2_TEST_INFO: ram.",
                   b"NSLU2_TEST_RESULT: suite=ram",
                   b"NSLU2_TEST_COMPLETE: suite=ram",
                   b"NSLU2_TEST_FAILED: suite=ram"):
        if marker not in ram_test:
            raise ValueError(f"RAM test helper missing marker: {marker!r}")
    ram_required = (
        b"gpio-controller", b"gpio-poweroff-driver", b"button-backend",
        b"telnet-listener-socket", b"eth0-driver", b"loopback-device",
        b"loopback-ipv4", b"pci-usb-controllers", b"usb-root-hubs count=3",
        b"leds-gpio", b"led-status-trigger", b"mtd-sysconf-nvmem",
        b"mtd-layout", b"mtd-flags-readable", b"mtd-redboot-fis-policy",
        b"mtd-sysconf-policy", b"NSLU2_MTD_POLICY",
        b"NSLU2_MTD_FLAGS_SELFTEST_OK", b"nvmem-layout",
        b"rtc-i2c-client", b"rtc-x1205",
        b"check_mtd_layout_entry 0 'RedBoot' 262144",
        b"check_mtd_layout_entry 1 'SysConf' 131072",
        b"check_mtd_layout_entry 2 'Loader' 131072",
        b"check_mtd_layout_entry 3 'Kernel' 1441792",
        b"check_mtd_layout_entry 4 'Ramdisk' 6291456",
        b"check_mtd_layout_entry 5 'FIS directory' 131072",
    )
    for marker in ram_required:
        if marker not in ram_test:
            raise ValueError(f"RAM test helper missing hardware check: {marker!r}")
    ram_sections = (
        b"ram.free", b"ram.uptime", b"ram.processes", b"ram.ip-address",
        b"ram.ip-route", b"ram.ip-neigh", b"ram.listeners",
        b"ram.platform-power", b"ram.button", b"ram.pci", b"ram.usb",
        b"ram.leds", b"ram.rtc", b"ram.mtd-metadata", b"ram.mtd-policy",
        b"ram.nvmem-metadata",
    )
    section_offsets = []
    for section in ram_sections:
        literal = b"NSLU2_TEST_SECTION: " + section
        if ram_test.count(literal) != 1:
            raise ValueError(f"RAM test section missing or duplicated: {section!r}")
        section_offsets.append(ram_test.index(literal))
    if section_offsets != sorted(section_offsets):
        raise ValueError("RAM test sections are out of order")
    for forbidden in (b"/dev/sd", b"/dev/mtd", b"--setrw",
                      b"/sbin/inspect-usb-readonly"):
        if forbidden in ram_test:
            raise ValueError(f"RAM test helper contains disk/flash path: {forbidden!r}")
    forbidden_ram_commands = (
        rb"mount|umount|blockdev|blkid|dd|mknod|mdev|fdisk|sfdisk|mkfs|"
        rb"fsck|flash_erase|nandwrite|chroot|pivot_root|switch_root|reboot|"
        rb"poweroff|halt"
    )
    forbidden_command_pattern = re.compile(
        rb"(?:^|[;&|()]\s*|!\s*|\b(?:if|elif|then|else|do|while|until)\s+)"
        rb"(?:busybox\s+)?(?:" + forbidden_ram_commands + rb")(?:\s|$)"
    )
    for line in ram_test.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(b"#"):
            continue
        if forbidden_command_pattern.search(stripped):
            raise ValueError(f"RAM test helper invokes forbidden command: {line!r}")

    dispatcher = entries["sbin/nslu2-test"][4]
    if dispatcher.count(b"/sbin/nslu2-test-ram") != 1:
        raise ValueError("Diagnostic dispatcher must delegate RAM tests exactly once")
    if dispatcher.count(b"/sbin/inspect-usb-readonly") != 1:
        raise ValueError("Diagnostic dispatcher must delegate disk tests exactly once")
    if dispatcher.count(b"blockdev --getro") != 2:
        raise ValueError("Diagnostic dispatcher must verify both block read-only flags")
    for marker in (b"disk --confirm-readonly", b"all --confirm-readonly",
                   b"campaign --confirm-readonly",
                   b"NSLU2_TEST_BEGIN: suite=disk",
                   b"NSLU2_TEST_BEGIN: suite=all",
                   b"NSLU2_TEST_BEGIN: suite=campaign",
                   b"NSLU2_TEST_REUSE: suite=ram",
                   b"NSLU2_CAMPAIGN_SUMMARY: schema=1",
                   b"NSLU2_TEST_COMPLETE: suite=disk",
                   b"NSLU2_TEST_COMPLETE: suite=all",
                   b"NSLU2_TEST_COMPLETE: suite=campaign"):
        if marker not in dispatcher:
            raise ValueError(f"Diagnostic dispatcher missing marker: {marker!r}")
    for forbidden in (b"--setrw", b"blockdev --setro", b"mount -t",
                      b"umount ", b"mkfs", b"fsck", b"/dev/mtd",
                      b"flash_erase", b"nandwrite"):
        if forbidden in dispatcher:
            raise ValueError(
                f"Diagnostic dispatcher bypasses guarded disk helper: {forbidden!r}"
            )

    shutdown = entries["sbin/nslu2-shutdown"][4]
    shutdown_required = (
        b"NSLU2_SHUTDOWN_BEGIN",
        b"cd /",
        b"umount /mnt/usb",
        b"/sbin/halt -f",
        b"/sbin/poweroff -f",
        b"/sbin/reboot -f",
    )
    for marker in shutdown_required:
        if shutdown.count(marker) != 1:
            raise ValueError(
                f"Shutdown helper missing or duplicating required literal: {marker!r}"
            )
    unmount_at = shutdown.index(b"umount /mnt/usb")
    try:
        sync_at = shutdown.rindex(b"\nsync\n") + 1
    except ValueError as error:
        raise ValueError("Shutdown helper has no final sync command") from error
    if unmount_at >= sync_at:
        raise ValueError("Shutdown helper must attempt USB unmount before sync")
    for command in (b"/sbin/halt -f", b"/sbin/poweroff -f", b"/sbin/reboot -f"):
        if shutdown.index(command) <= sync_at:
            raise ValueError(f"Shutdown final action precedes sync: {command!r}")
    for forbidden in (b"umount -f", b"umount -l", b"--setrw", b"mount -o rw",
                      b"remount", b"mkfs", b"fsck", b"/dev/mtd",
                      b"flash_erase", b"fis write", b"fis erase"):
        if forbidden in shutdown:
            raise ValueError(
                f"Shutdown helper contains forbidden operation: {forbidden!r}"
            )

    if "dev/ptmx" not in entries or not stat.S_ISLNK(entries["dev/ptmx"][0]):
        raise ValueError("USB inspection rootfs missing /dev/ptmx symlink")
    if entries["dev/ptmx"][4] != b"pts/ptmx":
        raise ValueError("Wrong /dev/ptmx symlink target")
    if "dev/pts" not in entries or not stat.S_ISDIR(entries["dev/pts"][0]):
        raise ValueError("USB inspection rootfs missing /dev/pts")

    _require_block(entries, "dev/sda", 8, 0)
    _require_block(entries, "dev/sda1", 8, 1)
    if "mnt/usb" not in entries or not stat.S_ISDIR(entries["mnt/usb"][0]):
        raise ValueError("USB inspection rootfs missing /mnt/usb")
    _require_regular(entries, "sbin/inspect-usb-readonly", executable=True)
    _require_regular(entries, "etc/nslu2-expected-rootfs.sha256")

    expected_hashes = entries["etc/nslu2-expected-rootfs.sha256"][4].decode(
        "ascii", errors="strict"
    ).splitlines()
    if len(expected_hashes) != len(EXPECTED_ROOTFS_HASH_PATHS):
        raise ValueError(
            "Expected-rootfs hash manifest must contain "
            f"{len(EXPECTED_ROOTFS_HASH_PATHS)} lines"
        )
    parsed_hash_paths = []
    for line in expected_hashes:
        match = re.fullmatch(r"[0-9a-f]{64}  ([^/][^\r\n]*)", line)
        if match is None:
            raise ValueError(f"Malformed expected-rootfs hash line: {line!r}")
        path = match.group(1)
        if path.startswith("/") or ".." in Path(path).parts:
            raise ValueError(f"Unsafe expected-rootfs hash path: {path!r}")
        parsed_hash_paths.append(path)
    if tuple(parsed_hash_paths) != EXPECTED_ROOTFS_HASH_PATHS:
        raise ValueError(
            "Unexpected expected-rootfs hash paths: "
            f"{tuple(parsed_hash_paths)!r}"
        )

    helper = entries["sbin/inspect-usb-readonly"][4]
    required = (
        b"blockdev --setro /dev/sda",
        b"blockdev --setro /dev/sda1",
        b"blockdev --getro /dev/sda",
        b"blockdev --getro /dev/sda1",
        b"NSLU2_USB_BLOCK_RO_OK",
        b"NSLU2_USB_SERIAL_BOUND:",
        b"NSLU2_USB_TOPOLOGY",
        b"NSLU2_USB_PARTITION_MAP_OK",
        b"NSLU2_USB_GEOMETRY_OK",
        b"NSLU2_USB_READ_SAMPLE_OK: bytes=8388608",
        b"mount -t ext4 -o ro,noload /dev/sda1 /mnt/usb",
        b"NSLU2_USB_MOUNT_POLICY_OK",
        b"NSLU2_USB_NO_ORPHAN_WRITE_OK",
        b"NSLU2_USB_KERNEL_ERRORS_OK",
        b"NSLU2_USB_ABI_OK",
        b"NSLU2_USB_LOADER_OK",
        b"NSLU2_USB_INIT_CHAIN_OK",
        b"NSLU2_USB_SERVICE_CHAIN_OK",
        b"NSLU2_USB_MODULE_ABI_OK",
        b"NSLU2_USB_PACKAGE_METADATA_OK",
        b"NSLU2_USB_PRISTINE_CONFIG_OK",
        b"expected=0028",
        b"NSLU2_USB_SERVICE_PREREQS",
        b"NSLU2_USB_NETWORK_CONFIG_OK",
        b"sha256sum -c /etc/nslu2-expected-rootfs.sha256",
        b"NSLU2_USB_HASHES_OK",
        b"NSLU2_USB_HANDOFF_READY: schema=4",
        b"NSLU2_USB_SPACE_OK",
        b"NSLU2_USB_ZERO_WRITES_OK",
        b"NSLU2_USB_FINAL_KERNEL_ERRORS_OK",
        EXPECTED_USB_SERIAL.encode(), EXPECTED_LABEL.encode(), EXPECTED_UUID.encode(),
    )
    for marker in required:
        if marker not in helper:
            raise ValueError(f"Inspection helper missing required literal: {marker!r}")
    for forbidden in (b"--setrw", b"mount -o rw", b"remount", b"mkfs", b"fsck",
                      b"pivot_root", b"switch_root", b"chroot",
                      b"/dev/mtd", b"flash_erase", b"fis write", b"fis erase"):
        if forbidden in helper:
            raise ValueError(f"Inspection helper contains forbidden operation: {forbidden!r}")

    safe_dd = (
        b'if ! read_sample_output="$(dd if=/dev/sda1 of=/dev/null '
        b'bs=65536 count=128 2>&1)"; then'
    )
    dd_lines = []
    for raw_line in helper.splitlines():
        line = raw_line.strip()
        if not line or line.startswith(b"#"):
            continue
        if re.search(rb"(?<![A-Za-z0-9_])dd(?![A-Za-z0-9_])", line):
            dd_lines.append(line)
    if dd_lines != [safe_dd]:
        raise ValueError(f"Unexpected dd command lines: {dd_lines!r}")

    marker_chain = (
        b"NSLU2_USB_ENUM_OK",
        b"NSLU2_USB_SERIAL_BOUND",
        b"NSLU2_USB_TOPOLOGY",
        b"NSLU2_USB_PARTITION_MAP_OK",
        b"NSLU2_USB_GEOMETRY_OK",
        b"NSLU2_USB_ID_OK",
        b"NSLU2_USB_BLOCK_RO_OK",
        b"NSLU2_USB_READ_SAMPLE_OK",
        b"NSLU2_USB_MOUNT_RO_OK",
        b"NSLU2_USB_MOUNT_POLICY_OK",
        b"NSLU2_USB_NO_ORPHAN_WRITE_OK",
        b"NSLU2_USB_KERNEL_ERRORS_OK",
        b"NSLU2_USB_FILES_OK",
        b"NSLU2_USB_ABI_OK",
        b"NSLU2_USB_LOADER_OK",
        b"NSLU2_USB_INIT_CHAIN_OK",
        b"NSLU2_USB_SERVICE_CHAIN_OK",
        b"NSLU2_USB_MODULE_ABI_OK",
        b"NSLU2_USB_PACKAGE_METADATA_OK",
        b"NSLU2_USB_PRISTINE_CONFIG_OK",
        b"NSLU2_USB_NETWORK_CONFIG_OK",
        b"NSLU2_USB_HASHES_OK",
        b"NSLU2_USB_SPACE_OK",
        b"NSLU2_USB_ZERO_WRITES_OK",
        b"NSLU2_USB_FINAL_KERNEL_ERRORS_OK",
        b"NSLU2_USB_UNMOUNT_OK",
        b"NSLU2_USB_HANDOFF_READY",
        b"NSLU2_USB_INSPECTION_COMPLETE",
    )
    marker_offsets = []
    for marker in marker_chain:
        if helper.count(marker) != 1:
            raise ValueError(
                f"Inspection helper marker missing or duplicated: {marker!r}"
            )
        marker_offsets.append(helper.index(marker))
    if marker_offsets != sorted(marker_offsets):
        raise ValueError("Inspection helper markers are out of order")

    mount = b"mount -t ext4 -o ro,noload /dev/sda1 /mnt/usb"
    if helper.count(mount) != 1 or helper.count(b"umount /mnt/usb") != 1:
        raise ValueError("Inspection helper must mount and unmount exactly once")
    mount_at = helper.index(mount)
    umount_at = helper.index(b"umount /mnt/usb")
    if not (helper.index(b"NSLU2_USB_READ_SAMPLE_OK") < mount_at <
            helper.index(b"NSLU2_USB_MOUNT_RO_OK") < umount_at <
            helper.index(b"NSLU2_USB_ZERO_WRITES_OK") <
            helper.index(b"NSLU2_USB_UNMOUNT_OK")):
        raise ValueError("Inspection helper mount/unmount ordering is unsafe")

    safe_dd_at = helper.index(safe_dd)
    block_marker_at = helper.index(b"NSLU2_USB_BLOCK_RO_OK")
    mount_policy_at = helper.index(b"NSLU2_USB_MOUNT_POLICY_OK")
    if not (block_marker_at < safe_dd_at <
            helper.index(b"NSLU2_USB_READ_SAMPLE_OK") < mount_at):
        raise ValueError("Inspection helper block-read ordering is unsafe")
    for device, suffix in ((b"/dev/sda", rb"(?![0-9])"),
                           (b"/dev/sda1", rb"\b")):
        setro_pattern = re.compile(
            rb"blockdev --setro " + re.escape(device) + suffix
        )
        setro_offsets = [match.start() for match in setro_pattern.finditer(helper)]
        if len(setro_offsets) != 1 or setro_offsets[0] >= block_marker_at:
            raise ValueError(f"Wrong setro guard for {device!r}")
        getro_pattern = re.compile(
            rb"blockdev --getro " + re.escape(device) + suffix
        )
        getro_offsets = [match.start() for match in getro_pattern.finditer(helper)]
        if (not any(offset < block_marker_at for offset in getro_offsets) or
                not any(mount_at < offset < mount_policy_at for offset in getro_offsets) or
                not any(umount_at < offset < helper.index(b"NSLU2_USB_UNMOUNT_OK")
                        for offset in getro_offsets)):
            raise ValueError(f"Missing regional read-only verification for {device!r}")


def make_initramfs(archive_path):
    entries = {}
    with tarfile.open(archive_path, "r:gz") as archive:
        for item in archive:
            name = item.name.removeprefix("./").rstrip("/")
            if not name or name == ".":
                continue
            if item.isdir():
                mode, data = stat.S_IFDIR | item.mode, b""
                major = minor = 0
            elif item.isfile() or item.islnk():
                source = archive.extractfile(item)
                if source is None:
                    raise ValueError(f"Cannot read {item.name}")
                mode, data = stat.S_IFREG | item.mode, source.read()
                major = minor = 0
            elif item.issym():
                mode, data = stat.S_IFLNK | item.mode, item.linkname.encode("utf-8")
                major = minor = 0
            elif item.ischr():
                mode, data = stat.S_IFCHR | item.mode, b""
                major, minor = item.devmajor, item.devminor
            elif item.isblk():
                mode, data = stat.S_IFBLK | item.mode, b""
                major, minor = item.devmajor, item.devminor
            else:
                raise ValueError(f"Unsupported tar member {item.name}: {item.type!r}")
            entries[name] = (mode, item.uid, item.gid, 0, data, major, minor)

    validate_entries(entries)
    entries["init"] = entries["sbin/init"]

    stream = io.BytesIO()
    for inode, (name, values) in enumerate(sorted(entries.items()), start=1):
        write_newc_entry(stream, inode, name, *values)
    write_newc_entry(stream, len(entries) + 1, "TRAILER!!!", 0, 0, 0, 0, b"")
    result = stream.getvalue()
    if len(result) > DIAGNOSTIC_BUDGET_BYTES:
        raise ValueError(
            f"Initramfs exceeds diagnostic budget: {len(result)} > "
            f"{DIAGNOSTIC_BUDGET_BYTES} bytes"
        )
    if len(result) >= 0x00100000:
        raise ValueError("Initramfs exceeds 1 MiB reserved RAM window")
    return result, entries


def cpio_listing(entries):
    kind = {
        stat.S_IFDIR: "dir", stat.S_IFREG: "file", stat.S_IFLNK: "symlink",
        stat.S_IFCHR: "char", stat.S_IFBLK: "block",
    }
    lines = []
    for name, (mode, uid, gid, _mtime, data, major, minor) in sorted(entries.items()):
        entry_kind = kind.get(stat.S_IFMT(mode), "unknown")
        device = f" {major}:{minor}" if entry_kind in ("char", "block") else ""
        lines.append(
            f"{entry_kind:7s} {stat.S_IMODE(mode):04o} {uid}:{gid} {len(data):8d}{device} {name}"
        )
    return "\n".join(lines) + "\n"


def find_appended_dtb(raw):
    candidates = []
    start = 0
    while True:
        pos = raw.find(FDT_MAGIC, start)
        if pos < 0:
            break
        if pos + 8 <= len(raw):
            total = struct.unpack_from(">I", raw, pos + 4)[0]
            if 64 <= total <= 131072 and pos + total == len(raw):
                candidates.append((pos, total))
        start = pos + 1
    if len(candidates) != 1:
        raise ValueError(f"Expected one appended DTB ending at EOF; found {candidates}")
    return candidates[0]


def measure_decompressed_kernel(raw):
    candidates = []
    start = 0
    while True:
        pos = raw.find(XZ_MAGIC, start)
        if pos < 0:
            break
        try:
            dec = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
            image = dec.decompress(raw[pos:])
            if dec.eof and len(image) > 1_000_000:
                candidates.append((pos, len(image), len(raw) - len(dec.unused_data)))
        except lzma.LZMAError:
            pass
        start = pos + 1
    if len(candidates) != 1:
        raise ValueError(f"Expected one XZ-compressed kernel image; found {candidates}")
    return candidates[0]


def posix_cksum(path):
    fields = subprocess.check_output(["cksum", str(path)], text=True).split()
    if len(fields) < 2:
        raise ValueError(f"Unexpected cksum output for {path}")
    return int(fields[0]), int(fields[1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel", type=Path, required=True)
    parser.add_argument("--mini-rootfs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    raw = args.kernel.read_bytes()
    rootfs = args.mini_rootfs.read_bytes()
    if len(raw) != KERNEL_SIZE or digest(raw) != KERNEL_SHA256:
        raise ValueError("Kernel does not match the published extracted 2025 image")
    if not rootfs:
        raise ValueError("USB inspection rootfs archive is empty")

    cpio, entries = make_initramfs(args.mini_rootfs)
    initramfs_end = INITRAMFS_BASE + len(cpio)
    if not (INITRAMFS_BASE >= KERNEL_BASE + 0x00400000 and
            initramfs_end < INITRAMFS_BASE + 0x00100000 and
            initramfs_end < REDBOOT_FREE_END):
        raise ValueError("RAM load windows overlap or exceed RedBoot free RAM")

    dtb_offset, dtb_size = find_appended_dtb(raw)
    xz_offset, uncompressed_size, xz_end = measure_decompressed_kernel(raw[:dtb_offset])
    if 0x00008000 + uncompressed_size + 0x00200000 >= KERNEL_BASE:
        raise ValueError("Decompressed kernel plus 2 MiB guard overlaps zImage load")

    args.out.mkdir(parents=True, exist_ok=True)
    cpio_path = args.out / "nslu2-usb-inspection-initramfs.cpio"
    kernel_path = args.out / "nslu2-usb-inspection-kernel.bin"
    cpio_path.write_bytes(cpio)

    with tempfile.TemporaryDirectory() as tmp:
        dtb_path = Path(tmp) / "nslu2.dtb"
        dtb_path.write_bytes(raw[dtb_offset:])
        power_button_code = int(subprocess.check_output(
            ["fdtget", "-t", "x", str(dtb_path),
             "/gpio_keys/button-power", "linux,code"],
            text=True,
        ).strip(), 16)
        power_button_gpios = [int(value, 16) for value in subprocess.check_output(
            ["fdtget", "-t", "x", str(dtb_path),
             "/gpio_keys/button-power", "gpios"],
            text=True,
        ).split()]
        poweroff_compatible = subprocess.check_output(
            ["fdtget", "-t", "s", str(dtb_path),
             "/gpio-poweroff", "compatible"],
            text=True,
        ).strip()
        poweroff_gpios = [int(value, 16) for value in subprocess.check_output(
            ["fdtget", "-t", "x", str(dtb_path),
             "/gpio-poweroff", "gpios"],
            text=True,
        ).split()]
        poweroff_timeout_ms = int(subprocess.check_output(
            ["fdtget", "-t", "u", str(dtb_path),
             "/gpio-poweroff", "timeout-ms"],
            text=True,
        ).strip())
        if power_button_code != 116 or power_button_gpios[-2:] != [5, 0]:
            raise ValueError("Appended DTB does not describe active-high GPIO 5 KEY_POWER")
        if (poweroff_compatible != "gpio-poweroff" or
                poweroff_gpios[-2:] != [8, 0] or poweroff_timeout_ms != 5000):
            raise ValueError("Appended DTB does not describe the NSLU2 GPIO 8 poweroff")
        # Keep initial rootfs on ramfs and direct any missing-/init fallback
        # to a RAM device, even if an expendable USB filesystem is present.
        subprocess.run(["fdtput", "-t", "s", str(dtb_path), "/chosen",
                        "bootargs", RAM_ONLY_BOOTARGS], check=True)
        bootargs = subprocess.check_output(
            ["fdtget", "-t", "s", str(dtb_path), "/chosen", "bootargs"],
            text=True,
        ).strip()
        if bootargs != RAM_ONLY_BOOTARGS:
            raise ValueError("DTB does not enforce RAM-only boot arguments")
        for property_name, value in (("linux,initrd-start", INITRAMFS_BASE),
                                     ("linux,initrd-end", initramfs_end)):
            subprocess.run(["fdtput", "-t", "x", str(dtb_path), "/chosen",
                            property_name, f"0x{value:08x}"], check=True)
            observed = subprocess.check_output(
                ["fdtget", "-t", "x", str(dtb_path), "/chosen", property_name],
                text=True,
            ).strip()
            if int(observed, 16) != value:
                raise ValueError(f"DTB property {property_name} verification failed")
        patched_dtb = dtb_path.read_bytes()
        patched = raw[:dtb_offset] + patched_dtb

    patched_dtb_offset, patched_dtb_size = find_appended_dtb(patched)
    if patched_dtb_offset != dtb_offset or len(patched) >= 0x00400000:
        raise ValueError("Patched kernel exceeded the 4 MiB load window")
    kernel_path.write_bytes(patched)

    cpio_sum, cpio_bytes = posix_cksum(cpio_path)
    kernel_sum, kernel_bytes = posix_cksum(kernel_path)
    if cpio_bytes != len(cpio) or kernel_bytes != len(patched):
        raise ValueError("POSIX cksum byte count mismatch")

    cpio_sha = digest(cpio)
    kernel_sha = digest(patched)
    sha256_text = (
        f"{cpio_sha}  {cpio_path.name}\n"
        f"{kernel_sha}  {kernel_path.name}\n"
    )
    posix_text = (
        f"{cpio_sum} {cpio_bytes} {cpio_path.name}\n"
        f"{kernel_sum} {kernel_bytes} {kernel_path.name}\n"
    )
    (args.out / "sha256.txt").write_text(sha256_text)
    (args.out / "posix-cksum.txt").write_text(posix_text)
    (args.out / "cpio-list.txt").write_text(cpio_listing(entries))

    manifest_data = {
        "warning": "RAM/TFTP read-only inspection candidate; never flash",
        "source_kernel": {
            "path": str(args.kernel), "bytes": len(raw), "sha256": digest(raw),
        },
        "source_rootfs": {
            "path": str(args.mini_rootfs), "sha256": digest(rootfs),
        },
        "kernel_image": {
            "file": kernel_path.name, "load": KERNEL_BASE,
            "end": KERNEL_BASE + len(patched), "bytes": len(patched),
            "sha256": kernel_sha, "posix_cksum": kernel_sum,
        },
        "initramfs": {
            "file": cpio_path.name, "load": INITRAMFS_BASE,
            "end": initramfs_end, "bytes": len(cpio),
            "sha256": cpio_sha, "posix_cksum": cpio_sum,
            "diagnostic_baseline_bytes": DIAGNOSTIC_BASELINE_BYTES,
            "diagnostic_delta_bytes": len(cpio) - DIAGNOSTIC_BASELINE_BYTES,
            "diagnostic_budget_bytes": DIAGNOSTIC_BUDGET_BYTES,
            "diagnostic_budget_remaining_bytes": DIAGNOSTIC_BUDGET_BYTES - len(cpio),
        },
        "compressed_kernel": {
            "xz_offset": xz_offset, "xz_end": xz_end,
            "decompressed_bytes": uncompressed_size,
        },
        "appended_dtb": {
            "offset": patched_dtb_offset, "bytes": patched_dtb_size,
            "bootargs": bootargs,
            "linux_initrd_start": INITRAMFS_BASE,
            "linux_initrd_end": initramfs_end,
        },
        "expected_usb": {
            "serial": EXPECTED_USB_SERIAL, "label": EXPECTED_LABEL,
            "uuid": EXPECTED_UUID, "type": "ext4",
            "disk": {"path": "/dev/sda", "major": 8, "minor": 0},
            "partition": {"path": "/dev/sda1", "major": 8, "minor": 1},
        },
        "power_control": {
            "manual_commands": ["halt", "poweroff", "reboot"],
            "pid1_signals": {
                "SIGUSR1": "halt", "SIGUSR2": "poweroff", "SIGTERM": "reboot",
            },
            "front_button": {
                "gpio": 5, "active": "high", "request": "SIGUSR2 to PID 1",
                "linux_key_code": power_button_code,
                "backends": ["evdev KEY_POWER", "GPIO sysfs polling"],
            },
            "hardware_poweroff": {
                "compatible": poweroff_compatible, "gpio": 8,
                "active": "high", "timeout_ms": poweroff_timeout_ms,
            },
            "rear_reset_button_touched": False,
            "cleanup": "unmount /mnt/usb if mounted, then sync before final syscall",
        },
        "diagnostics": {
            "version": 6,
            "auto_run": "/sbin/nslu2-test-ram",
            "automatic_suites": ["ram"],
            "manual_dispatcher": "/sbin/nslu2-test",
            "manual_modes": ["ram", "disk", "all", "campaign"],
            "disk_confirmation": "--confirm-readonly",
            "disk_delegate": "/sbin/inspect-usb-readonly",
            "disk_auto_run": False,
            "ram_log": "/tmp/nslu2-ram-tests.log",
            "ram_attestation": "/tmp/nslu2-ram-attestation",
            "disk_log": "/tmp/nslu2-disk-tests.log",
            "campaign_summary": "/tmp/nslu2-campaign-summary",
            "expected_rootfs_hash_manifest":
                "/etc/nslu2-expected-rootfs.sha256",
            "ram_coverage": [
                "network-and-listener", "memory-and-crng",
                "service-platform-and-headroom", "pci-usb",
                "gpio-button-and-poweroff", "leds", "mtd-nvmem-metadata",
                "mtd-write-policy", "rtc-metadata",
            ],
            "disk_coverage": [
                "exact-media-and-partition-map", "usb-device-serial-binding",
                "usb-topology-and-geometry",
                "block-read-only", "zero-write-counters",
                "usb-link-and-read-timing", "8-mib-read-sample",
                "ext4-ro-noload-policy",
                "kernel-error-screen", "final-kernel-error-screen", "openwrt-readiness",
                "openwrt-abi-init-chain-and-service-prereqs",
                "procd-ubus-netifd-dhcp-service-chain",
                "kernel-package-and-pristine-firstboot-state",
                "pinned-rootfs-hashes", "free-space", "clean-unmount",
            ],
        },
    }
    (args.out / "manifest.json").write_text(
        json.dumps(manifest_data, indent=2, sort_keys=True) + "\n"
    )

    manifest = "\n".join([
        "RAM/TFTP read-only NSLU2 USB inspection probe; never flash these files.",
        "The guarded helper permits only: mount -t ext4 -o ro,noload /dev/sda1 /mnt/usb",
        "Power control: halt/poweroff/reboot signal PID 1; cleanup unmounts /mnt/usb and syncs before the final syscall.",
        "Front power button: GPIO 5 via evdev KEY_POWER or GPIO sysfs; rear reset GPIO 12 is never monitored.",
        "Diagnostics v6: one campaign reuses a same-boot RAM attestation, runs the guarded disk suite, and records USB topology, geometry, and zero-write evidence; schema-4 USB handoff remains unchanged.",
        f"Expected USB: serial {EXPECTED_USB_SERIAL}, label {EXPECTED_LABEL}, UUID {EXPECTED_UUID}, type ext4",
        f"Source kernel: {args.kernel} ({len(raw)} bytes, sha256 {digest(raw)})",
        f"Source USB inspection rootfs: {args.mini_rootfs} (sha256 {digest(rootfs)})",
        f"XZ stream: offset {xz_offset:#x}, end {xz_end:#x}, decompressed Image {uncompressed_size} bytes",
        f"Appended DTB: offset {patched_dtb_offset:#x}, size {patched_dtb_size} bytes",
        f"Boot arguments: {bootargs}",
        f"CPIO load: {INITRAMFS_BASE:#010x}-{initramfs_end - 1:#010x} ({len(cpio)} bytes; {len(cpio):#010x})",
        f"CPIO diagnostic growth: baseline {DIAGNOSTIC_BASELINE_BYTES} bytes, delta {len(cpio) - DIAGNOSTIC_BASELINE_BYTES:+d}, budget {DIAGNOSTIC_BUDGET_BYTES} bytes, remaining {DIAGNOSTIC_BUDGET_BYTES - len(cpio)} bytes",
        f"Kernel load: {KERNEL_BASE:#010x}-{KERNEL_BASE + len(patched) - 1:#010x} ({len(patched)} bytes; {len(patched):#010x})",
        f"{cpio_path.name}: sha256 {cpio_sha}; POSIX cksum {cpio_sum} {cpio_bytes}",
        f"{kernel_path.name}: sha256 {kernel_sha}; POSIX cksum {kernel_sum} {kernel_bytes}",
        "Load CPIO first, kernel last; use exec 0x01000000 only after both RedBoot checksums match.",
    ]) + "\n"
    (args.out / "manifest.txt").write_text(manifest)
    print(manifest, end="")


if __name__ == "__main__":
    main()
