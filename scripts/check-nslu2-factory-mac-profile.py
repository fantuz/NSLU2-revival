#!/usr/bin/env python3
"""Validate the optional NSLU2 factory-MAC OpenWrt profile."""

from argparse import ArgumentParser
from pathlib import Path
import os
import stat
import subprocess


PINNED_OPENWRT = "8e9e284c88457c131d172d5bf57aa2b176affc64"
BASELINE_SEED = """CONFIG_TARGET_ixp4xx=y
CONFIG_TARGET_ixp4xx_generic=y
CONFIG_TARGET_ixp4xx_generic_DEVICE_linksys_nslu2=y
CONFIG_DEVEL=y
CONFIG_BUILD_LOG=y
CONFIG_KERNEL_BUILD_USER="nslu2-revival"
CONFIG_KERNEL_BUILD_DOMAIN="ci"
"""


def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        raise SystemExit(f"{label}: missing {needle!r}")


def read(path: Path) -> str:
    if not path.is_file():
        raise SystemExit(f"missing file: {path}")
    return path.read_text(encoding="utf-8")


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(root), *args], text=True
    ).strip()


def check_profile_sources(revival: Path, openwrt: Path) -> tuple[Path, Path, Path]:
    profile = revival / "profiles/factory-mac"
    board_path = profile / "files/etc/board.d/03_nslu2_factory_mac"
    helper_path = profile / "files/lib/functions/nslu2-factory-mac.sh"
    patch_path = profile / "openwrt-kernel.patch"

    board = read(board_path)
    helper = read(helper_path)
    kernel_patch = read(patch_path)

    for line in (
        ". /lib/functions/uci-defaults.sh",
        ". /lib/functions/system.sh",
        ". /lib/functions/nslu2-factory-mac.sh",
        '[ "$(board_name)" = "linksys,nslu2" ] || exit 0',
        'ucidef_set_interface_lan "eth0" "dhcp"',
        'mtd_get_mac_binary "RedBoot" 0x3ffb0',
        'ucidef_set_interface_macaddr "lan" "$factory_mac"',
        'ucidef_set_label_macaddr "$factory_mac"',
        'nslu2_factory_mac_is_valid "$factory_mac"',
        "DHCP recovery fallback may use the kernel MAC",
    ):
        require(board, line, "factory-MAC board overlay")

    for line in (
        "nslu2_factory_mac_is_valid()",
        "00:00:00:00:00:00|ff:ff:ff:ff:ff:ff",
        'first_octet="${mac%%:*}"',
        '[ "$((0x$first_octet & 3))" -eq 0 ]',
    ):
        require(helper, line, "factory-MAC validator")

    forbidden = (
        "flash_erase",
        "mtd write",
        "fis write",
        "fis erase",
        "upgrade",
        "dd of=/dev/mtd",
    )
    combined = (board + "\n" + helper).lower()
    for token in forbidden:
        if token in combined:
            raise SystemExit(
                f"factory-MAC overlay must remain read-only; found {token!r}"
            )

    documentation = read(revival / "docs/openwrt-factory-mac.md")
    documentation_flat = " ".join(documentation.split())
    for text in (
        "it is not an every-boot consistency guard",
        "Never move a booted root to another NSLU2",
        "never clone a root after its first boot",
        "recovery fallback, not fail-closed deterministic identity",
        "`SysConf`, `Loader`, `Kernel`, or `Ramdisk`",
        "profile does not claim full flash write protection",
        "persistent image remains unqualified",
    ):
        require(documentation_flat, text, "factory-MAC lifecycle documentation")

    test_template = read(revival / "tests/factory-mac-profile-template.md")
    test_template_flat = " ".join(test_template.split())
    for text in (
        "Canonical never-booted root image SHA-256:",
        "Permanent unit-to-media binding:",
        "Root has never booted on another NSLU2",
        "No booted root was moved or cloned between units",
        "No invalid-read DHCP recovery fallback occurred",
        "`MTD_WRITEABLE` (`0x400`) flag bit is clear for both `RedBoot` and `FIS directory`",
        "`SysConf` remains outside the upstream RedBoot read-only policy",
        "Full persistent-image promotion remains blocked",
    ):
        require(test_template_flat, text, "factory-MAC hardware template")

    changed_paths = {
        line[6:]
        for line in kernel_patch.splitlines()
        if line.startswith("+++ b/")
    }
    if changed_paths != {"target/linux/ixp4xx/config-6.18"}:
        raise SystemExit(
            f"kernel patch changes unexpected paths: {sorted(changed_paths)}"
        )

    additions = [
        line[1:]
        for line in kernel_patch.splitlines()
        if line.startswith("+") and not line.startswith("+++")
    ]
    expected_additions = [
        "# CONFIG_MTD_PARTITIONED_MASTER is not set",
        "CONFIG_MTD_REDBOOT_PARTS_READONLY=y",
    ]
    if additions != expected_additions:
        raise SystemExit(
            "kernel patch must add only the read-only parser policy and the "
            f"explicit partitioned-master disable; got {additions!r}"
        )
    deletions = [
        line
        for line in kernel_patch.splitlines()
        if line.startswith("-") and not line.startswith("---")
    ]
    if deletions:
        raise SystemExit(f"kernel patch must be additive; got {deletions!r}")

    system_sh = read(openwrt / "package/base-files/files/lib/functions/system.sh")
    require(system_sh, "mtd_get_mac_binary()", "pinned OpenWrt system.sh")
    require(system_sh, 'part=$(find_mtd_part "$mtdname")', "pinned OpenWrt system.sh")
    require(system_sh, 'get_mac_binary "$part" "$offset"', "pinned OpenWrt system.sh")

    network = read(
        openwrt / "target/linux/ixp4xx/base-files/etc/board.d/02_network"
    )
    require(network, "linksys,nslu2|\\", "pinned IXP4xx network defaults")
    require(
        network,
        'ucidef_set_interface_lan "eth0" "dhcp"',
        "pinned IXP4xx network defaults",
    )

    return board_path, helper_path, patch_path


def main() -> None:
    parser = ArgumentParser()
    parser.add_argument("--openwrt", type=Path, required=True)
    parser.add_argument("--revival-root", type=Path, default=Path("."))
    parser.add_argument(
        "--applied",
        action="store_true",
        help="also verify the patched target config and installed rootfs overlay",
    )
    args = parser.parse_args()

    openwrt = args.openwrt.resolve()
    revival = args.revival_root.resolve()

    openwrt_head = git(openwrt, "rev-parse", "HEAD")
    if openwrt_head != PINNED_OPENWRT:
        raise SystemExit(
            f"OpenWrt checkout is {openwrt_head}, expected {PINNED_OPENWRT}"
        )

    baseline_seed = read(
        revival / "kernel/openwrt-6.18.66/openwrt.seed.config"
    )
    if baseline_seed != BASELINE_SEED:
        raise SystemExit(
            "immutable 6.18 baseline seed changed; this optional profile must "
            "not alter it"
        )

    source_lock = read(revival / "kernel/openwrt-6.18.66/source.lock")
    require(
        source_lock,
        f"OPENWRT_COMMIT={PINNED_OPENWRT}",
        "immutable 6.18 source lock",
    )

    board_path, helper_path, patch_path = check_profile_sources(revival, openwrt)
    target_config_path = openwrt / "target/linux/ixp4xx/config-6.18"
    target_config = read(target_config_path)
    require(target_config, "CONFIG_MTD_REDBOOT_PARTS=y", "IXP4xx kernel config")

    if "CONFIG_MTD_PARTITIONED_MASTER=y" in target_config:
        raise SystemExit("MTD partitioned master must remain disabled")

    if not args.applied:
        if git(openwrt, "status", "--porcelain", "--untracked-files=all"):
            raise SystemExit("clean validation requires an unmodified OpenWrt checkout")
        if "CONFIG_MTD_REDBOOT_PARTS_READONLY=y" in target_config:
            raise SystemExit("pinned baseline unexpectedly already enables read-only")
        subprocess.run(
            ["git", "-C", str(openwrt), "apply", "--check", str(patch_path)],
            check=True,
        )
        print("optional NSLU2 factory-MAC profile matches the clean pinned source")
        print("baseline: unchanged; profile is not applied")
        return

    require(
        target_config,
        "CONFIG_MTD_REDBOOT_PARTS_READONLY=y",
        "applied IXP4xx kernel config",
    )
    require(
        target_config,
        "# CONFIG_MTD_PARTITIONED_MASTER is not set",
        "applied IXP4xx kernel config",
    )

    installed_board = openwrt / "files/etc/board.d/03_nslu2_factory_mac"
    installed_helper = openwrt / "files/lib/functions/nslu2-factory-mac.sh"
    if read(installed_board) != read(board_path):
        raise SystemExit("installed board overlay differs from the profile source")
    if read(installed_helper) != read(helper_path):
        raise SystemExit("installed MAC validator differs from the profile source")
    if not os.access(installed_board, os.X_OK):
        raise SystemExit("installed board overlay is not executable")
    if stat.S_IMODE(installed_helper.stat().st_mode) & 0o111:
        raise SystemExit("installed helper should not be executable")

    print("applied NSLU2 factory-MAC profile matches the pinned source")
    print("flash policy: RedBoot/FIS read-only; no master MTD; SysConf not covered")
    print("network: DHCP with validated RedBoot MAC at partition offset 0x3ffb0")


if __name__ == "__main__":
    main()

