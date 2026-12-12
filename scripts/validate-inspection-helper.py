#!/usr/bin/env python3
"""Validate the guarded NSLU2 read-only USB helper and root hash manifest."""

from pathlib import Path
import re
import sys


SAFE_DD = 'if ! read_sample_output="$(dd if=/dev/sda1 of=/dev/null bs=65536 count=128 2>&1)"; then'
SAFE_MOUNT = "mount -t ext4 -o ro,noload /dev/sda1 /mnt/usb"
EXPECTED_HASH_PATHS = (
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
MARKER_CHAIN = (
    "NSLU2_USB_ENUM_OK",
    "NSLU2_USB_SERIAL_BOUND",
    "NSLU2_USB_TOPOLOGY",
    "NSLU2_USB_PARTITION_MAP_OK",
    "NSLU2_USB_GEOMETRY_OK",
    "NSLU2_USB_ID_OK",
    "NSLU2_USB_BLOCK_RO_OK",
    "NSLU2_USB_READ_SAMPLE_OK",
    "NSLU2_USB_MOUNT_RO_OK",
    "NSLU2_USB_MOUNT_POLICY_OK",
    "NSLU2_USB_NO_ORPHAN_WRITE_OK",
    "NSLU2_USB_KERNEL_ERRORS_OK",
    "NSLU2_USB_FILES_OK",
    "NSLU2_USB_ABI_OK",
    "NSLU2_USB_LOADER_OK",
    "NSLU2_USB_INIT_CHAIN_OK",
    "NSLU2_USB_SERVICE_CHAIN_OK",
    "NSLU2_USB_MODULE_ABI_OK",
    "NSLU2_USB_PACKAGE_METADATA_OK",
    "NSLU2_USB_PRISTINE_CONFIG_OK",
    "NSLU2_USB_NETWORK_CONFIG_OK",
    "NSLU2_USB_HASHES_OK",
    "NSLU2_USB_SPACE_OK",
    "NSLU2_USB_ZERO_WRITES_OK",
    "NSLU2_USB_FINAL_KERNEL_ERRORS_OK",
    "NSLU2_USB_UNMOUNT_OK",
    "NSLU2_USB_HANDOFF_READY",
    "NSLU2_USB_INSPECTION_COMPLETE",
)


def fail(message):
    raise SystemExit(f"inspection-helper validation failed: {message}")


def validate_manifest(path):
    lines = path.read_text(encoding="ascii").splitlines()
    if len(lines) != len(EXPECTED_HASH_PATHS):
        fail(
            f"hash manifest has {len(lines)} lines instead of "
            f"{len(EXPECTED_HASH_PATHS)}"
        )
    observed_paths = []
    for line in lines:
        match = re.fullmatch(r"[0-9a-f]{64}  ([^/][^\r\n]*)", line)
        if match is None:
            fail(f"malformed hash line: {line!r}")
        relative = match.group(1)
        if relative.startswith("/") or ".." in Path(relative).parts:
            fail(f"unsafe hash path: {relative!r}")
        observed_paths.append(relative)
    if tuple(observed_paths) != EXPECTED_HASH_PATHS:
        fail(f"unexpected hash paths: {tuple(observed_paths)!r}")


def validate_helper(path):
    helper = path.read_text(encoding="utf-8")
    source_lines = [
        raw.strip() for raw in helper.splitlines()
        if raw.strip() and not raw.lstrip().startswith("#")
    ]

    dd_lines = [
        line for line in source_lines
        if re.search(r"(?<![A-Za-z0-9_])dd(?![A-Za-z0-9_])", line)
    ]
    if dd_lines != [SAFE_DD]:
        fail(f"unexpected dd lines: {dd_lines!r}")

    if helper.count(SAFE_MOUNT) != 1:
        fail("safe ro,noload mount must occur exactly once")
    if helper.count("umount /mnt/usb") != 1:
        fail("USB unmount must occur exactly once")

    forbidden_patterns = (
        r"--setrw\b",
        r"/dev/mtd",
        r"(?<![A-Za-z0-9_])(?:mkfs|fsck|fdisk|sfdisk|chroot|pivot_root|"
        r"switch_root|flash_erase|nandwrite)(?![A-Za-z0-9_])",
        r"(?<![A-Za-z0-9_])mount\s+[^\n]*(?:\brw\b|\bremount\b)",
        r"\bfis\s+(?:write|erase)\b",
    )
    source = "\n".join(source_lines)
    for pattern in forbidden_patterns:
        if re.search(pattern, source, flags=re.IGNORECASE):
            fail(f"forbidden operation matches {pattern!r}")

    marker_offsets = []
    for marker in MARKER_CHAIN:
        if helper.count(marker) != 1:
            fail(f"marker missing or duplicated: {marker}")
        marker_offsets.append(helper.index(marker))
    if marker_offsets != sorted(marker_offsets):
        fail("marker chain is out of order")

    safe_dd_at = helper.index(SAFE_DD)
    mount_at = helper.index(SAFE_MOUNT)
    umount_at = helper.index("umount /mnt/usb")
    block_marker_at = helper.index("NSLU2_USB_BLOCK_RO_OK")
    mount_policy_at = helper.index("NSLU2_USB_MOUNT_POLICY_OK")
    unmount_marker_at = helper.index("NSLU2_USB_UNMOUNT_OK")
    zero_writes_at = helper.index("NSLU2_USB_ZERO_WRITES_OK")
    sample_ok_at = helper.index("NSLU2_USB_READ_SAMPLE_OK")
    final_errors_at = helper.index("NSLU2_USB_FINAL_KERNEL_ERRORS_OK")
    if not (
        block_marker_at < safe_dd_at < sample_ok_at
        < mount_at < helper.index("NSLU2_USB_MOUNT_RO_OK")
        < umount_at < zero_writes_at < final_errors_at < unmount_marker_at
    ):
        fail("block read, mount, or unmount ordering is unsafe")
    for records in ("128+0 records in", "128+0 records out"):
        if f"grep -Fxq '{records}'" not in helper[safe_dd_at:sample_ok_at]:
            fail(f"no complete sample assertion for {records}")
    if "\nrequire_clean_kernel_log\n" not in helper[umount_at:final_errors_at]:
        fail("no kernel error screen after unmount")

    for device, suffix in (("/dev/sda", r"(?![0-9])"), ("/dev/sda1", r"\b")):
        setro_pattern = re.compile(rf"blockdev --setro {re.escape(device)}{suffix}")
        setro_offsets = [match.start() for match in setro_pattern.finditer(helper)]
        if len(setro_offsets) != 1 or setro_offsets[0] >= block_marker_at:
            fail(f"wrong setro guard for {device}")
        getro_pattern = re.compile(rf"blockdev --getro {re.escape(device)}{suffix}")
        offsets = [match.start() for match in getro_pattern.finditer(helper)]
        if not any(offset < block_marker_at for offset in offsets):
            fail(f"no pre-read getro check for {device}")
        if not any(mount_at < offset < mount_policy_at for offset in offsets):
            fail(f"no post-mount getro check for {device}")
        if not any(umount_at < offset < unmount_marker_at for offset in offsets):
            fail(f"no post-unmount getro check for {device}")

    required = (
        "expected exactly one partition: sda1",
        'readlink -f /sys/class/block/sda/device',
        'readlink -f "$usb_sysfs_path"',
        '"$usb_device_path"/*)',
        '[ "$partition_sectors" -ge 16384 ]',
        "norecovery mount option is missing",
        "orphan cleanup on readonly fs",
        "ucidef_set_interface_lan \"eth0\" \"dhcp\"",
        "sha256sum -c /etc/nslu2-expected-rootfs.sha256",
        "available_kib",
        "7f454c460102",
        "expected=0028",
        "NSLU2_USB_SERVICE_PREREQS",
        "ld-musl-armeb.so.1",
        "expected=libc.so",
        "NSLU2_USB_INIT_CHAIN_OK",
        "NSLU2_USB_SERVICE_CHAIN_OK",
        "/mnt/usb/etc/rc.d/S10boot",
        "../init.d/boot",
        "/mnt/usb/etc/rc.d/S20network",
        "../init.d/network",
        "/mnt/usb/lib/netifd/proto/dhcp.sh",
        "/mnt/usb/lib/netifd/dhcp.script",
        "kernel release mismatch",
        "expected=6.12.33",
        "expected=armeb_xscale",
        "required APK package metadata missing",
        "P:$package",
        "pristine first-boot path already exists",
        "/mnt/usb/etc/config/network",
        "/mnt/usb/etc/board.json",
        "NSLU2_USB_HANDOFF_READY: schema=4",
        "Out of memory",
        "page allocation failure",
        "uptime_start=",
        "stage=before-read",
        "stage=after-read-before-mount",
        "stage=after-unmount",
        "cached_kib=",
        "sunreclaim_kib=",
        "swap_total_kib=",
        'block_write_fingerprint /sys/class/block/sda',
        'block_write_fingerprint /sys/class/block/sda1',
        '/sys/class/block/sda/queue/logical_block_size',
        '/sys/class/block/sda/queue/physical_block_size',
        '/sys/class/block/sda1/start',
        'partition_end=$((partition_start + partition_sectors))',
        'disk_write_after',
        'partition_write_after',
        'usb_busnum',
        'usb_devpath',
        'usb_vendor',
        'usb_product',
    )
    for literal in required:
        if literal not in helper:
            fail(f"required assertion missing: {literal!r}")


def main():
    if len(sys.argv) != 3:
        raise SystemExit(
            "usage: validate-inspection-helper.py HELPER EXPECTED_HASH_MANIFEST"
        )
    validate_helper(Path(sys.argv[1]))
    validate_manifest(Path(sys.argv[2]))
    print("NSLU2_INSPECTION_HELPER_VALIDATION_OK")


if __name__ == "__main__":
    main()
