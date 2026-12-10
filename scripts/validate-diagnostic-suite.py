#!/usr/bin/env python3
"""Static safety and coverage checks for the combined NSLU2 diagnostics."""

from pathlib import Path
import re
import sys


RAM_SECTIONS = (
    "ram.service-readiness", "ram.free", "ram.uptime", "ram.processes", "ram.ip-address",
    "ram.ip-route", "ram.ip-neigh", "ram.listeners", "ram.platform-power",
    "ram.button", "ram.pci", "ram.usb", "ram.leds", "ram.rtc",
    "ram.mtd-metadata", "ram.mtd-policy", "ram.nvmem-metadata",
)
RAM_HARDWARE_LITERALS = (
    "gpio-controller", "gpio-poweroff-driver", "button-backend",
    "telnet-listener-socket", "eth0-driver", "loopback-device",
    "loopback-ipv4", "pci-usb-controllers", "usb-root-hubs count=3",
    "leds-gpio", "led-status-trigger", "mtd-sysconf-nvmem", "mtd-layout",
    "mtd-flags-readable", "mtd-redboot-fis-policy", "mtd-sysconf-policy",
    "NSLU2_MTD_POLICY", "NSLU2_MTD_FLAGS_SELFTEST_OK",
    "nvmem-layout", "rtc-i2c-client", "rtc-x1205",
    "service-abi", "NSLU2_SERVICE_PLATFORM",
    "check_mtd_layout_entry 0 'RedBoot' 262144",
    "check_mtd_layout_entry 1 'SysConf' 131072",
    "check_mtd_layout_entry 2 'Loader' 131072",
    "check_mtd_layout_entry 3 'Kernel' 1441792",
    "check_mtd_layout_entry 4 'Ramdisk' 6291456",
    "check_mtd_layout_entry 5 'FIS directory' 131072",
)
FORBIDDEN_COMMAND = re.compile(
    r"(?:^|[;&|()]\s*|!\s*|\b(?:if|elif|then|else|do|while|until)\s+)"
    r"(?:busybox\s+)?(?:mount|umount|blockdev|blkid|dd|mknod|mdev|fdisk|"
    r"sfdisk|mkfs|fsck|flash_erase|nandwrite|chroot|pivot_root|switch_root|"
    r"reboot|poweroff|halt)(?:\s|$)"
)


def fail(message):
    raise SystemExit(f"diagnostic-suite validation failed: {message}")


def validate_ram(ram):
    required_markers = (
        "NSLU2_TEST_BEGIN: suite=ram",
        "NSLU2_TEST_PASS: ram.",
        "NSLU2_TEST_FAIL: ram.",
        "NSLU2_TEST_WARN: ram.",
        "NSLU2_TEST_INFO: ram.",
        "NSLU2_TEST_RESULT: suite=ram status=PASS",
        "NSLU2_TEST_RESULT: suite=ram status=FAIL",
        "NSLU2_TEST_COMPLETE: suite=ram",
        "NSLU2_TEST_FAILED: suite=ram",
    )
    for marker in required_markers:
        if ram.count(marker) != 1:
            fail(f"RAM marker missing or duplicated: {marker}")
    for literal in RAM_HARDWARE_LITERALS:
        if literal not in ram:
            fail(f"RAM hardware assertion missing: {literal}")
    for literal in (
        "NSLU2_TEST_BEGIN: suite=ram version=2",
        "mtd_writeable_state 0xc00",
        "mtd_writeable_state 0x800",
        "mtd_policy_promotion_state yes no no no",
        "mtd_policy_promotion_state no no no no",
        "mtd_flags_value & 1024",
        "mtd_flags_base=\"/sys/class/mtd/mtd$mtd_flags_index\"",
        "\"$mtd_flags_base/flags\"",
        "persistent-image-promotion=blocked",
        "layout_valid=$mtd_policy_layout_valid",
        "scope=running-kernel",
        "future-usb-root-qualified=no",
    ):
        if literal not in ram:
            fail(f"RAM MTD-policy assertion missing: {literal}")

    offsets = []
    for section in RAM_SECTIONS:
        literal = f"NSLU2_TEST_SECTION: {section}"
        if ram.count(literal) != 1:
            fail(f"RAM section missing or duplicated: {section}")
        offsets.append(ram.index(literal))
    if offsets != sorted(offsets):
        fail("RAM sections are out of order")
    if not (
        ram.index("NSLU2_TEST_BEGIN: suite=ram") < offsets[0]
        < ram.index("NSLU2_TEST_RESULT: suite=ram status=PASS")
        < ram.index("NSLU2_TEST_COMPLETE: suite=ram")
        < ram.index("NSLU2_TEST_RESULT: suite=ram status=FAIL")
        < ram.index("NSLU2_TEST_FAILED: suite=ram")
    ):
        fail("RAM terminal marker ordering is invalid")

    for forbidden in ("/dev/sd", "/dev/mtd", "--setrw",
                      "/sbin/inspect-usb-readonly"):
        if forbidden in ram:
            fail(f"RAM helper contains forbidden path/literal: {forbidden}")
    for raw_line in ram.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if FORBIDDEN_COMMAND.search(line):
            fail(f"RAM helper invokes forbidden command: {line!r}")
        if re.search(r">\s*/sys(?:/|$)|\btee\s+/sys(?:/|$)", line):
            fail(f"RAM helper writes sysfs: {line!r}")


def validate_dispatcher(dispatcher):
    if dispatcher.count("/sbin/nslu2-test-ram") != 1:
        fail("dispatcher must delegate RAM exactly once")
    if dispatcher.count("/sbin/inspect-usb-readonly") != 1:
        fail("dispatcher must delegate guarded disk inspection exactly once")
    if dispatcher.count("blockdev --getro") != 2:
        fail("dispatcher must verify both post-helper block RO flags")
    for forbidden in (
        "--setrw", "blockdev --setro", "mount -t", "umount ", "mkfs",
        "fsck", "/dev/mtd", "flash_erase", "nandwrite",
    ):
        if forbidden in dispatcher:
            fail(f"dispatcher bypasses guarded helper: {forbidden}")

    for literal in (
        "/tmp/nslu2-ram-attestation",
        "/tmp/nslu2-disk-tests.log",
        "/tmp/nslu2-campaign-summary",
        "NSLU2_TEST_CAMPAIGN_ATTESTATION_CHECK",
        "NSLU2_TEST_REUSE: suite=ram",
        "NSLU2_CAMPAIGN_SUMMARY: schema=1",
        "sha256sum \"$ram_log_path\"",
        "NSLU2_TEST_BEGIN: suite=campaign version=1",
        "campaign --confirm-readonly",
    ):
        if literal not in dispatcher:
            fail(f"campaign dispatcher literal missing: {literal}")
    if re.search(
        r"(?m)^\s*(?:\.|source)\s+[\"']?\$ram_attestation_path", dispatcher
    ):
        fail("campaign must parse, not source, the RAM attestation")

    disk_match = re.search(
        r"run_disk_body\(\) \{(.*?)\n\}\n\nrun_disk\(\)", dispatcher, re.S
    )
    if disk_match is None:
        fail("cannot isolate run_disk_body function")
    disk = disk_match.group(1)
    disk_required = (
        "NSLU2_TEST_BEGIN: suite=disk",
        "/sbin/inspect-usb-readonly",
        "NSLU2_TEST_FAIL: disk.guarded-helper",
        "NSLU2_TEST_PASS: disk.guarded-helper",
        "NSLU2_TEST_PASS: disk.block-readonly",
        "NSLU2_TEST_FAIL: disk.block-readonly",
        "NSLU2_TEST_FAIL: disk.clean-unmount",
        "NSLU2_TEST_PASS: disk.clean-unmount",
        "NSLU2_TEST_RESULT: suite=disk status=PASS",
        "NSLU2_TEST_COMPLETE: suite=disk",
        "NSLU2_TEST_RESULT: suite=disk status=FAIL",
        "NSLU2_TEST_FAILED: suite=disk",
    )
    for literal in disk_required:
        if disk.count(literal) != 1:
            fail(f"disk dispatcher literal missing or duplicated: {literal}")
    for device, suffix in (("/dev/sda", r"(?![0-9])"), ("/dev/sda1", r"\b")):
        matches = re.findall(rf"blockdev --getro {re.escape(device)}{suffix}", disk)
        if len(matches) != 1:
            fail(f"disk dispatcher getro count is wrong for {device}")
    if not (
        disk.index("NSLU2_TEST_BEGIN: suite=disk")
        < disk.index("/sbin/inspect-usb-readonly")
        < disk.index("blockdev --getro /dev/sda")
        < disk.index("NSLU2_TEST_RESULT: suite=disk status=PASS")
        < disk.index("NSLU2_TEST_COMPLETE: suite=disk")
        < disk.index("NSLU2_TEST_RESULT: suite=disk status=FAIL")
        < disk.index("NSLU2_TEST_FAILED: suite=disk")
    ):
        fail("disk dispatcher ordering is invalid")

    disk_wrapper_match = re.search(
        r"run_disk\(\) \{(.*?)\n\}\n\nwrite_campaign_summary\(\)",
        dispatcher,
        re.S,
    )
    if disk_wrapper_match is None:
        fail("cannot isolate disk logging wrapper")
    disk_wrapper = disk_wrapper_match.group(1)
    for literal in (
        ': > "$disk_log_path"',
        'run_disk_body > "$disk_log_path" 2>&1',
        'cat "$disk_log_path"',
    ):
        if literal not in disk_wrapper:
            fail(f"disk logging wrapper literal missing: {literal}")

    campaign_match = re.search(
        r"\n  campaign\)(.*?)\n  all\)", dispatcher, re.S
    )
    if campaign_match is None:
        fail("cannot isolate campaign-mode case")
    campaign = campaign_match.group(1)
    campaign_required = (
        "--confirm-readonly",
        "NSLU2_TEST_BEGIN: suite=campaign",
        "reuse_ram_attestation",
        "NSLU2_TEST_SKIP: disk reason=ram-attestation-invalid",
        "run_disk",
        "write_campaign_summary",
        "NSLU2_TEST_RESULT: suite=campaign status=FAIL stage=ram-attestation",
        "NSLU2_TEST_RESULT: suite=campaign status=FAIL stage=disk",
        "NSLU2_TEST_RESULT: suite=campaign status=FAIL stage=summary",
        "NSLU2_TEST_RESULT: suite=campaign status=PASS",
        "NSLU2_TEST_COMPLETE: suite=campaign",
        "NSLU2_TEST_FAILED: suite=campaign",
    )
    for literal in campaign_required:
        if literal not in campaign:
            fail(f"campaign-mode literal missing: {literal}")
    if "run_ram" in campaign:
        fail("campaign mode must reuse, not rerun, the RAM suite")
    if not campaign.index("reuse_ram_attestation") < campaign.index("run_disk"):
        fail("campaign mode does not validate RAM before disk")

    for literal in (
        "attested_schema",
        "attested_boot_id",
        "attested_status",
        "attested_log_path",
        "attested_log_sha256",
        "current_boot_id",
        "computed_log_sha256",
        "ram-begin-marker-missing",
        "ram-pass-marker-missing",
        "ram-complete-marker-missing",
        "ram-failure-marker-present",
        "summary_sha256",
        "failure_stage=",
    ):
        if literal not in dispatcher:
            fail(f"campaign attestation/summary assertion missing: {literal}")

    all_match = re.search(r"\n  all\)(.*?)\n  \*\) usage", dispatcher, re.S)
    if all_match is None:
        fail("cannot isolate all-mode case")
    all_mode = all_match.group(1)
    all_required = (
        "NSLU2_TEST_BEGIN: suite=all", "run_ram", "NSLU2_TEST_SKIP: disk",
        "run_disk", "NSLU2_TEST_RESULT: suite=all status=FAIL stage=ram",
        "NSLU2_TEST_RESULT: suite=all status=FAIL stage=disk",
        "NSLU2_TEST_RESULT: suite=all status=PASS",
        "NSLU2_TEST_COMPLETE: suite=all", "NSLU2_TEST_FAILED: suite=all",
    )
    for literal in all_required:
        if literal not in all_mode:
            fail(f"all-mode literal missing: {literal}")
    if not all_mode.index("run_ram") < all_mode.index("run_disk"):
        fail("all mode does not run RAM before disk")


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: validate-diagnostic-suite.py RAM_HELPER DISPATCHER")
    validate_ram(Path(sys.argv[1]).read_text(encoding="utf-8"))
    validate_dispatcher(Path(sys.argv[2]).read_text(encoding="utf-8"))
    print("NSLU2_DIAGNOSTIC_SUITE_VALIDATION_OK")


if __name__ == "__main__":
    main()
