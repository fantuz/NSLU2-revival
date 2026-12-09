#!/usr/bin/env python3
"""Validate the NSLU2 graceful-power profile against pinned source trees."""

from argparse import ArgumentParser
from pathlib import Path
import subprocess

PINNED_OPENWRT = "8e9e284c88457c131d172d5bf57aa2b176affc64"
PINNED_LINUX_REF = "v6.18"


def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        raise SystemExit(f"{label}: missing {needle!r}")


def block(text: str, start: str, end_marker: str, label: str) -> str:
    offset = text.find(start)
    if offset < 0:
        raise SystemExit(f"{label}: block start {start!r} not found")
    end = text.find(end_marker, offset)
    if end < 0:
        raise SystemExit(f"{label}: block end {end_marker!r} not found")
    return text[offset:end]


def read(root: Path, relative: str) -> str:
    path = root / relative
    if not path.is_file():
        raise SystemExit(f"missing pinned source file: {path}")
    return path.read_text(encoding="utf-8")


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(root), *args], text=True
    ).strip()


def main() -> None:
    parser = ArgumentParser()
    parser.add_argument("--openwrt", type=Path, required=True)
    parser.add_argument("--linux", type=Path, required=True)
    parser.add_argument(
        "--profile",
        type=Path,
        default=Path("profiles/graceful-power/openwrt.config"),
    )
    args = parser.parse_args()

    openwrt_head = git(args.openwrt, "rev-parse", "HEAD")
    if openwrt_head != PINNED_OPENWRT:
        raise SystemExit(
            f"OpenWrt checkout is {openwrt_head}, expected {PINNED_OPENWRT}"
        )
    linux_ref = git(args.linux, "describe", "--tags", "--exact-match")
    if linux_ref != PINNED_LINUX_REF:
        raise SystemExit(f"Linux checkout is {linux_ref}, expected {PINNED_LINUX_REF}")

    profile = args.profile.read_text(encoding="utf-8")
    for line in (
        "CONFIG_IMAGEOPT=y",
        "CONFIG_PACKAGE_kmod-input-gpio-keys=y",
        "CONFIG_PACKAGE_kmod-button-hotplug=y",
        "# CONFIG_PACKAGE_kmod-gpio-button-hotplug is not set",
        "CONFIG_TARGET_BUTTON_CUSTOMIZATION=y",
        "# CONFIG_TARGET_BUTTON_CUSTOMIZATION_FAILSAFE_DISABLED is not set",
        "CONFIG_TARGET_BUTTON_CUSTOMIZATION_RESET_DISABLED=y",
        "# CONFIG_TARGET_BUTTON_CUSTOMIZATION_POWER_DISABLED is not set",
    ):
        require(profile, line, "profile")
    if "CONFIG_ACPI" in profile:
        raise SystemExit("profile must not enable ACPI on IXP4xx")
    if "CONFIG_PACKAGE_kmod-gpio-button-hotplug=y" in profile:
        raise SystemExit("profile selects two drivers for the same gpio-keys device")

    dts = read(
        args.linux,
        "arch/arm/boot/dts/intel/ixp/intel-ixp42x-linksys-nslu2.dts",
    )
    power_key = block(dts, "\t\tbutton-power {", "\n\t\t};", "power key")
    require(power_key, "linux,code = <KEY_POWER>;", "power key")
    require(power_key, "gpios = <&gpio0 5 GPIO_ACTIVE_HIGH>;", "power key")

    poweroff = block(dts, "\tgpio-poweroff {", "\n\t};", "gpio-poweroff")
    require(poweroff, 'compatible = "gpio-poweroff";', "gpio-poweroff")
    require(poweroff, "gpios = <&gpio0 8 GPIO_ACTIVE_HIGH>;", "gpio-poweroff")
    require(poweroff, "timeout-ms = <5000>;", "gpio-poweroff")

    target_config = read(args.openwrt, "target/linux/ixp4xx/config-6.18")
    require(target_config, "CONFIG_POWER_RESET_GPIO=y", "IXP4xx config")

    target_makefile = read(args.openwrt, "target/linux/ixp4xx/Makefile")
    require(target_makefile, "kmod-input-gpio-keys", "IXP4xx default packages")

    button_hotplug = read(
        args.openwrt, "package/kernel/button-hotplug/src/button-hotplug.c"
    )
    require(
        button_hotplug,
        'BH_MAP(KEY_POWER,\t"power")',
        "button-hotplug KEY_POWER mapping",
    )

    handler = read(args.openwrt, "package/base-files/files/etc/rc.button/power")
    require(handler, '[ "${ACTION}" = "released" ] || exit 0', "power handler")
    require(handler, "exec /sbin/poweroff", "power handler")

    base_makefile = read(args.openwrt, "package/base-files/Makefile")
    require(
        base_makefile,
        "CONFIG_TARGET_BUTTON_CUSTOMIZATION_RESET_DISABLED",
        "reset-handler removal",
    )
    require(base_makefile, "rm -f $(1)/etc/rc.button/reset", "reset-handler removal")

    print("NSLU2 graceful-power profile matches pinned sources")
    print("power: GPIO5 KEY_POWER -> button-hotplug -> /sbin/poweroff")
    print("cutoff: gpio-poweroff GPIO8, timeout 5000 ms")
    print("reset: normal-runtime handler removed; no factory-reset long press")


if __name__ == "__main__":
    main()
