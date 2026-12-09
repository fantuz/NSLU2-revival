#!/usr/bin/env python3
"""Validate and package the pinned OpenWrt NSLU2 RAM/TFTP kernel candidate.

This script deliberately produces a raw zImage plus appended NSLU2 DTB.  It is
not a flash image.  Every output is rejected unless the effective kernel
configuration, device tree, and conservative RedBoot RAM bounds match the
Phase 1 baseline contract.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import lzma
from pathlib import Path
import re
import struct
import subprocess


KERNEL_BASE = 0x01000000
KERNEL_WINDOW_END = 0x01400000
REDBOOT_FREE_END = 0x01FF3000
IMAGE_BASE = 0x00008000
IMAGE_GUARD = 0x00200000
XZ_MAGIC = b"\xfd7zXZ\x00"
FDT_MAGIC = b"\xd0\x0d\xfe\xed"

REQUIRED_BUILTINS = (
    "CONFIG_ARCH_IXP4XX",
    "CONFIG_ARM_APPENDED_DTB",
    "CONFIG_BLK_DEV_SD",
    "CONFIG_CPU_BIG_ENDIAN",
    "CONFIG_EXT4_FS",
    "CONFIG_FW_LOADER",
    "CONFIG_IXP4XX_ETH",
    "CONFIG_IXP4XX_NPE",
    "CONFIG_IXP4XX_QMGR",
    "CONFIG_PCI",
    "CONFIG_PCI_IXP4XX",
    "CONFIG_REALTEK_PHY",
    "CONFIG_SCSI",
    "CONFIG_SERIAL_8250",
    "CONFIG_SERIAL_8250_CONSOLE",
    "CONFIG_USB_EHCI_HCD",
    "CONFIG_USB_EHCI_PCI",
    "CONFIG_USB_OHCI_HCD",
    "CONFIG_USB_OHCI_HCD_PCI",
    "CONFIG_USB_STORAGE",
)

# Phase 1 is a faithful upstream baseline.  Requiring these known removal
# candidates prevents a trim experiment from silently entering this artifact.
BASELINE_UNTRIMMED = (
    "CONFIG_CC_OPTIMIZE_FOR_PERFORMANCE",
    "CONFIG_GPIO_GW_PLD",
    "CONFIG_I2C_IOP3XX",
    "CONFIG_IXP4XX_HSS",
    "CONFIG_PATA_IXP4XX_CF",
    "CONFIG_USB_EHCI_HCD_PLATFORM",
    "CONFIG_USB_UHCI_HCD",
)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_kconfig(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("CONFIG_") and "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
        elif line.startswith("# CONFIG_") and line.endswith(" is not set"):
            values[line[2:-11]] = "n"
    return values


def require_builtins(config: dict[str, str], symbols: tuple[str, ...]) -> None:
    wrong = {symbol: config.get(symbol, "missing") for symbol in symbols
             if config.get(symbol) != "y"}
    if wrong:
        raise ValueError(f"Required built-in kernel options differ: {wrong}")


def fdt_string(path: Path, node: str, prop: str) -> str:
    return subprocess.check_output(
        ["fdtget", "-t", "s", str(path), node, prop], text=True
    ).strip()


def find_xz_image(raw: bytes) -> tuple[int, int, int]:
    candidates: list[tuple[int, int, int]] = []
    start = 0
    while True:
        offset = raw.find(XZ_MAGIC, start)
        if offset < 0:
            break
        try:
            decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
            image = decoder.decompress(raw[offset:])
            consumed = len(raw[offset:]) - len(decoder.unused_data)
            if decoder.eof and len(image) > 1_000_000:
                candidates.append((offset, consumed, len(image)))
        except lzma.LZMAError:
            pass
        start = offset + 1
    if len(candidates) != 1:
        raise ValueError(f"Expected one XZ-compressed Linux Image, found {candidates}")
    return candidates[0]


def compiler_from_header(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    match = re.search(
        r'^#define\s+LINUX_COMPILER\s+"([^"]+)"\s*$',
        text,
        re.MULTILINE,
    )
    if not match:
        raise ValueError(f"No LINUX_COMPILER in {path}")
    return match.group(1)


def posix_cksum(path: Path) -> tuple[int, int]:
    fields = subprocess.check_output(["cksum", str(path)], text=True).split()
    return int(fields[0]), int(fields[1])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zimage", type=Path, required=True)
    parser.add_argument("--dtb", type=Path, required=True)
    parser.add_argument("--kernel-config", type=Path, required=True)
    parser.add_argument("--compiler-header", type=Path, required=True)
    parser.add_argument("--kernel-release", type=Path, required=True)
    parser.add_argument("--source-lock", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--kernel-version", required=True)
    parser.add_argument("--gcc-version", required=True)
    parser.add_argument("--openwrt-commit", required=True)
    args = parser.parse_args()

    config = read_kconfig(args.kernel_config)
    require_builtins(config, REQUIRED_BUILTINS)
    require_builtins(config, BASELINE_UNTRIMMED)
    if config.get("CONFIG_KERNEL_XZ") != "y":
        raise ValueError("Baseline kernel is not configured for XZ compression")
    if config.get("CONFIG_CC_OPTIMIZE_FOR_SIZE") == "y":
        raise ValueError("Phase 1 must not enable the later -Os experiment")

    compatible = fdt_string(args.dtb, "/", "compatible")
    model = fdt_string(args.dtb, "/", "model")
    bootargs = fdt_string(args.dtb, "/chosen", "bootargs")
    if "linksys,nslu2" not in compatible:
        raise ValueError(f"Unexpected DT compatible: {compatible!r}")
    if "NSLU2" not in model:
        raise ValueError(f"Unexpected DT model: {model!r}")
    for token in ("console=ttyS0,115200n8", "root=/dev/sda1", "rootwait"):
        if token not in bootargs:
            raise ValueError(f"DT bootargs omit {token!r}: {bootargs!r}")

    zimage = args.zimage.read_bytes()
    dtb = args.dtb.read_bytes()
    if not dtb.startswith(FDT_MAGIC):
        raise ValueError("NSLU2 DTB has no FDT magic")
    dtb_size = struct.unpack_from(">I", dtb, 4)[0]
    if dtb_size != len(dtb):
        raise ValueError(f"DTB totalsize {dtb_size} != file size {len(dtb)}")

    xz_offset, xz_size, image_size = find_xz_image(zimage)
    raw = zimage + dtb
    raw_size = len(raw)
    raw_end = KERNEL_BASE + raw_size
    image_guard_end = IMAGE_BASE + image_size + IMAGE_GUARD
    if raw_size >= KERNEL_WINDOW_END - KERNEL_BASE:
        raise ValueError("Raw kernel reaches the conservative 4 MiB load-window limit")
    if raw_end > REDBOOT_FREE_END:
        raise ValueError("Raw kernel exceeds the OEM RedBoot available RAM")
    if image_guard_end >= KERNEL_BASE:
        raise ValueError("Decompressed Image plus 2 MiB guard overlaps zImage load")
    if raw[-len(dtb):] != dtb:
        raise AssertionError("Appended DTB verification failed")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    output = args.out_dir / f"nslu2-openwrt-{args.kernel_version}-raw-kernel.bin"
    output.write_bytes(raw)
    checksum, checksum_size = posix_cksum(output)
    if checksum_size != raw_size:
        raise AssertionError("POSIX checksum length mismatch")

    compiler = compiler_from_header(args.compiler_header)
    built_release = args.kernel_release.read_text(encoding="utf-8").strip()
    if args.gcc_version not in compiler:
        raise ValueError(
            f"Built compiler does not contain pinned GCC {args.gcc_version}: {compiler}"
        )
    if built_release != args.kernel_version:
        raise ValueError(
            f"Built kernel release {built_release!r} != pinned {args.kernel_version!r}"
        )

    manifest = {
        "schema": 1,
        "warning": "RAM/TFTP candidate only; never flash this raw image",
        "hardware_status": "CI-built; physical NSLU2 boot not yet validated",
        "source": {
            "openwrt_commit": args.openwrt_commit,
            "kernel_version": args.kernel_version,
            "source_lock_sha256": sha256(args.source_lock.read_bytes()),
            "compiler": compiler,
            "built_kernel_release": built_release,
        },
        "target": {
            "openwrt_target": "ixp4xx",
            "openwrt_subtarget": "generic",
            "openwrt_device": "linksys_nslu2",
            "dt_model": model,
            "dt_compatible": compatible,
            "bootargs": bootargs,
        },
        "artifact": {
            "filename": output.name,
            "sha256": sha256(raw),
            "posix_cksum": checksum,
            "size_bytes": raw_size,
            "size_hex": f"0x{raw_size:08x}",
            "zimage_size_bytes": len(zimage),
            "zimage_sha256": sha256(zimage),
            "dtb_size_bytes": len(dtb),
            "dtb_sha256": sha256(dtb),
            "xz_offset": f"0x{xz_offset:x}",
            "xz_stream_size_bytes": xz_size,
            "decompressed_image_size_bytes": image_size,
        },
        "ram_contract": {
            "redboot_load_base": "0x01000000",
            "candidate_end_exclusive": f"0x{raw_end:08x}",
            "conservative_window_end_exclusive": "0x01400000",
            "redboot_available_end_exclusive": "0x01ff3000",
            "decompressed_image_base": "0x00008000",
            "decompressed_image_guard_bytes": IMAGE_GUARD,
            "decompressed_image_guard_end_exclusive": f"0x{image_guard_end:08x}",
        },
        "config_assertions": {
            "required_builtins": list(REQUIRED_BUILTINS),
            "baseline_untrimmed": list(BASELINE_UNTRIMMED),
            "optimize_for_size": False,
        },
    }
    (args.out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (args.out_dir / "sha256.txt").write_text(
        f"{manifest['artifact']['sha256']}  {output.name}\n", encoding="utf-8"
    )
    (args.out_dir / "posix-cksum.txt").write_text(
        f"{checksum} {raw_size} {output.name}\n", encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
,
        text,
        re.MULTILINE,
    )
    if not match:
        raise ValueError(f"No LINUX_COMPILER in {path}")
    return match.group(1)


def posix_cksum(path: Path) -> tuple[int, int]:
    fields = subprocess.check_output(["cksum", str(path)], text=True).split()
    return int(fields[0]), int(fields[1])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zimage", type=Path, required=True)
    parser.add_argument("--dtb", type=Path, required=True)
    parser.add_argument("--kernel-config", type=Path, required=True)
    parser.add_argument("--compiler-header", type=Path, required=True)
    parser.add_argument("--kernel-release", type=Path, required=True)
    parser.add_argument("--source-lock", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--kernel-version", required=True)
    parser.add_argument("--gcc-version", required=True)
    parser.add_argument("--openwrt-commit", required=True)
    args = parser.parse_args()

    config = read_kconfig(args.kernel_config)
    require_builtins(config, REQUIRED_BUILTINS)
    require_builtins(config, BASELINE_UNTRIMMED)
    if config.get("CONFIG_KERNEL_XZ") != "y":
        raise ValueError("Baseline kernel is not configured for XZ compression")
    if config.get("CONFIG_CC_OPTIMIZE_FOR_SIZE") == "y":
        raise ValueError("Phase 1 must not enable the later -Os experiment")

    compatible = fdt_string(args.dtb, "/", "compatible")
    model = fdt_string(args.dtb, "/", "model")
    bootargs = fdt_string(args.dtb, "/chosen", "bootargs")
    if "linksys,nslu2" not in compatible:
        raise ValueError(f"Unexpected DT compatible: {compatible!r}")
    if "NSLU2" not in model:
        raise ValueError(f"Unexpected DT model: {model!r}")
    for token in ("console=ttyS0,115200n8", "root=/dev/sda1", "rootwait"):
        if token not in bootargs:
            raise ValueError(f"DT bootargs omit {token!r}: {bootargs!r}")

    zimage = args.zimage.read_bytes()
    dtb = args.dtb.read_bytes()
    if not dtb.startswith(FDT_MAGIC):
        raise ValueError("NSLU2 DTB has no FDT magic")
    dtb_size = struct.unpack_from(">I", dtb, 4)[0]
    if dtb_size != len(dtb):
        raise ValueError(f"DTB totalsize {dtb_size} != file size {len(dtb)}")

    xz_offset, xz_size, image_size = find_xz_image(zimage)
    raw = zimage + dtb
    raw_size = len(raw)
    raw_end = KERNEL_BASE + raw_size
    image_guard_end = IMAGE_BASE + image_size + IMAGE_GUARD
    if raw_size >= KERNEL_WINDOW_END - KERNEL_BASE:
        raise ValueError("Raw kernel reaches the conservative 4 MiB load-window limit")
    if raw_end > REDBOOT_FREE_END:
        raise ValueError("Raw kernel exceeds the OEM RedBoot available RAM")
    if image_guard_end >= KERNEL_BASE:
        raise ValueError("Decompressed Image plus 2 MiB guard overlaps zImage load")
    if raw[-len(dtb):] != dtb:
        raise AssertionError("Appended DTB verification failed")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    output = args.out_dir / f"nslu2-openwrt-{args.kernel_version}-raw-kernel.bin"
    output.write_bytes(raw)
    checksum, checksum_size = posix_cksum(output)
    if checksum_size != raw_size:
        raise AssertionError("POSIX checksum length mismatch")

    compiler = compiler_from_header(args.compiler_header)
    built_release = args.kernel_release.read_text(encoding="utf-8").strip()
    if args.gcc_version not in compiler:
        raise ValueError(
            f"Built compiler does not contain pinned GCC {args.gcc_version}: {compiler}"
        )
    if built_release != args.kernel_version:
        raise ValueError(
            f"Built kernel release {built_release!r} != pinned {args.kernel_version!r}"
        )

    manifest = {
        "schema": 1,
        "warning": "RAM/TFTP candidate only; never flash this raw image",
        "hardware_status": "CI-built; physical NSLU2 boot not yet validated",
        "source": {
            "openwrt_commit": args.openwrt_commit,
            "kernel_version": args.kernel_version,
            "source_lock_sha256": sha256(args.source_lock.read_bytes()),
            "compiler": compiler,
            "built_kernel_release": built_release,
        },
        "target": {
            "openwrt_target": "ixp4xx",
            "openwrt_subtarget": "generic",
            "openwrt_device": "linksys_nslu2",
            "dt_model": model,
            "dt_compatible": compatible,
            "bootargs": bootargs,
        },
        "artifact": {
            "filename": output.name,
            "sha256": sha256(raw),
            "posix_cksum": checksum,
            "size_bytes": raw_size,
            "size_hex": f"0x{raw_size:08x}",
            "zimage_size_bytes": len(zimage),
            "zimage_sha256": sha256(zimage),
            "dtb_size_bytes": len(dtb),
            "dtb_sha256": sha256(dtb),
            "xz_offset": f"0x{xz_offset:x}",
            "xz_stream_size_bytes": xz_size,
            "decompressed_image_size_bytes": image_size,
        },
        "ram_contract": {
            "redboot_load_base": "0x01000000",
            "candidate_end_exclusive": f"0x{raw_end:08x}",
            "conservative_window_end_exclusive": "0x01400000",
            "redboot_available_end_exclusive": "0x01ff3000",
            "decompressed_image_base": "0x00008000",
            "decompressed_image_guard_bytes": IMAGE_GUARD,
            "decompressed_image_guard_end_exclusive": f"0x{image_guard_end:08x}",
        },
        "config_assertions": {
            "required_builtins": list(REQUIRED_BUILTINS),
            "baseline_untrimmed": list(BASELINE_UNTRIMMED),
            "optimize_for_size": False,
        },
    }
    (args.out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (args.out_dir / "sha256.txt").write_text(
        f"{manifest['artifact']['sha256']}  {output.name}\n", encoding="utf-8"
    )
    (args.out_dir / "posix-cksum.txt").write_text(
        f"{checksum} {raw_size} {output.name}\n", encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
,
        text,
        re.MULTILINE,
    )
    if not match:
        raise ValueError(f"No LINUX_COMPILER in {path}")
    return match.group(1)


def posix_cksum(path: Path) -> tuple[int, int]:
    fields = subprocess.check_output(["cksum", str(path)], text=True).split()
    return int(fields[0]), int(fields[1])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zimage", type=Path, required=True)
    parser.add_argument("--dtb", type=Path, required=True)
    parser.add_argument("--kernel-config", type=Path, required=True)
    parser.add_argument("--compiler-header", type=Path, required=True)
    parser.add_argument("--kernel-release", type=Path, required=True)
    parser.add_argument("--source-lock", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--kernel-version", required=True)
    parser.add_argument("--gcc-version", required=True)
    parser.add_argument("--openwrt-commit", required=True)
    args = parser.parse_args()

    config = read_kconfig(args.kernel_config)
    require_builtins(config, REQUIRED_BUILTINS)
    require_builtins(config, BASELINE_UNTRIMMED)
    if config.get("CONFIG_KERNEL_XZ") != "y":
        raise ValueError("Baseline kernel is not configured for XZ compression")
    if config.get("CONFIG_CC_OPTIMIZE_FOR_SIZE") == "y":
        raise ValueError("Phase 1 must not enable the later -Os experiment")

    compatible = fdt_string(args.dtb, "/", "compatible")
    model = fdt_string(args.dtb, "/", "model")
    bootargs = fdt_string(args.dtb, "/chosen", "bootargs")
    if "linksys,nslu2" not in compatible:
        raise ValueError(f"Unexpected DT compatible: {compatible!r}")
    if "NSLU2" not in model:
        raise ValueError(f"Unexpected DT model: {model!r}")
    for token in ("console=ttyS0,115200n8", "root=/dev/sda1", "rootwait"):
        if token not in bootargs:
            raise ValueError(f"DT bootargs omit {token!r}: {bootargs!r}")

    zimage = args.zimage.read_bytes()
    dtb = args.dtb.read_bytes()
    if not dtb.startswith(FDT_MAGIC):
        raise ValueError("NSLU2 DTB has no FDT magic")
    dtb_size = struct.unpack_from(">I", dtb, 4)[0]
    if dtb_size != len(dtb):
        raise ValueError(f"DTB totalsize {dtb_size} != file size {len(dtb)}")

    xz_offset, xz_size, image_size = find_xz_image(zimage)
    raw = zimage + dtb
    raw_size = len(raw)
    raw_end = KERNEL_BASE + raw_size
    image_guard_end = IMAGE_BASE + image_size + IMAGE_GUARD
    if raw_size >= KERNEL_WINDOW_END - KERNEL_BASE:
        raise ValueError("Raw kernel reaches the conservative 4 MiB load-window limit")
    if raw_end > REDBOOT_FREE_END:
        raise ValueError("Raw kernel exceeds the OEM RedBoot available RAM")
    if image_guard_end >= KERNEL_BASE:
        raise ValueError("Decompressed Image plus 2 MiB guard overlaps zImage load")
    if raw[-len(dtb):] != dtb:
        raise AssertionError("Appended DTB verification failed")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    output = args.out_dir / f"nslu2-openwrt-{args.kernel_version}-raw-kernel.bin"
    output.write_bytes(raw)
    checksum, checksum_size = posix_cksum(output)
    if checksum_size != raw_size:
        raise AssertionError("POSIX checksum length mismatch")

    compiler = compiler_from_header(args.compiler_header)
    built_release = args.kernel_release.read_text(encoding="utf-8").strip()
    if args.gcc_version not in compiler:
        raise ValueError(
            f"Built compiler does not contain pinned GCC {args.gcc_version}: {compiler}"
        )
    if built_release != args.kernel_version:
        raise ValueError(
            f"Built kernel release {built_release!r} != pinned {args.kernel_version!r}"
        )

    manifest = {
        "schema": 1,
        "warning": "RAM/TFTP candidate only; never flash this raw image",
        "hardware_status": "CI-built; physical NSLU2 boot not yet validated",
        "source": {
            "openwrt_commit": args.openwrt_commit,
            "kernel_version": args.kernel_version,
            "source_lock_sha256": sha256(args.source_lock.read_bytes()),
            "compiler": compiler,
            "built_kernel_release": built_release,
        },
        "target": {
            "openwrt_target": "ixp4xx",
            "openwrt_subtarget": "generic",
            "openwrt_device": "linksys_nslu2",
            "dt_model": model,
            "dt_compatible": compatible,
            "bootargs": bootargs,
        },
        "artifact": {
            "filename": output.name,
            "sha256": sha256(raw),
            "posix_cksum": checksum,
            "size_bytes": raw_size,
            "size_hex": f"0x{raw_size:08x}",
            "zimage_size_bytes": len(zimage),
            "zimage_sha256": sha256(zimage),
            "dtb_size_bytes": len(dtb),
            "dtb_sha256": sha256(dtb),
            "xz_offset": f"0x{xz_offset:x}",
            "xz_stream_size_bytes": xz_size,
            "decompressed_image_size_bytes": image_size,
        },
        "ram_contract": {
            "redboot_load_base": "0x01000000",
            "candidate_end_exclusive": f"0x{raw_end:08x}",
            "conservative_window_end_exclusive": "0x01400000",
            "redboot_available_end_exclusive": "0x01ff3000",
            "decompressed_image_base": "0x00008000",
            "decompressed_image_guard_bytes": IMAGE_GUARD,
            "decompressed_image_guard_end_exclusive": f"0x{image_guard_end:08x}",
        },
        "config_assertions": {
            "required_builtins": list(REQUIRED_BUILTINS),
            "baseline_untrimmed": list(BASELINE_UNTRIMMED),
            "optimize_for_size": False,
        },
    }
    (args.out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (args.out_dir / "sha256.txt").write_text(
        f"{manifest['artifact']['sha256']}  {output.name}\n", encoding="utf-8"
    )
    (args.out_dir / "posix-cksum.txt").write_text(
        f"{checksum} {raw_size} {output.name}\n", encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
,
        text,
        re.MULTILINE,
    )
    if not match:
        raise ValueError(f"No LINUX_COMPILER in {path}")
    return match.group(1)


def posix_cksum(path: Path) -> tuple[int, int]:
    fields = subprocess.check_output(["cksum", str(path)], text=True).split()
    return int(fields[0]), int(fields[1])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zimage", type=Path, required=True)
    parser.add_argument("--dtb", type=Path, required=True)
    parser.add_argument("--kernel-config", type=Path, required=True)
    parser.add_argument("--compiler-header", type=Path, required=True)
    parser.add_argument("--kernel-release", type=Path, required=True)
    parser.add_argument("--source-lock", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--kernel-version", required=True)
    parser.add_argument("--gcc-version", required=True)
    parser.add_argument("--openwrt-commit", required=True)
    args = parser.parse_args()

    config = read_kconfig(args.kernel_config)
    require_builtins(config, REQUIRED_BUILTINS)
    require_builtins(config, BASELINE_UNTRIMMED)
    if config.get("CONFIG_KERNEL_XZ") != "y":
        raise ValueError("Baseline kernel is not configured for XZ compression")
    if config.get("CONFIG_CC_OPTIMIZE_FOR_SIZE") == "y":
        raise ValueError("Phase 1 must not enable the later -Os experiment")

    compatible = fdt_string(args.dtb, "/", "compatible")
    model = fdt_string(args.dtb, "/", "model")
    bootargs = fdt_string(args.dtb, "/chosen", "bootargs")
    if "linksys,nslu2" not in compatible:
        raise ValueError(f"Unexpected DT compatible: {compatible!r}")
    if "NSLU2" not in model:
        raise ValueError(f"Unexpected DT model: {model!r}")
    for token in ("console=ttyS0,115200n8", "root=/dev/sda1", "rootwait"):
        if token not in bootargs:
            raise ValueError(f"DT bootargs omit {token!r}: {bootargs!r}")

    zimage = args.zimage.read_bytes()
    dtb = args.dtb.read_bytes()
    if not dtb.startswith(FDT_MAGIC):
        raise ValueError("NSLU2 DTB has no FDT magic")
    dtb_size = struct.unpack_from(">I", dtb, 4)[0]
    if dtb_size != len(dtb):
        raise ValueError(f"DTB totalsize {dtb_size} != file size {len(dtb)}")

    xz_offset, xz_size, image_size = find_xz_image(zimage)
    raw = zimage + dtb
    raw_size = len(raw)
    raw_end = KERNEL_BASE + raw_size
    image_guard_end = IMAGE_BASE + image_size + IMAGE_GUARD
    if raw_size >= KERNEL_WINDOW_END - KERNEL_BASE:
        raise ValueError("Raw kernel reaches the conservative 4 MiB load-window limit")
    if raw_end > REDBOOT_FREE_END:
        raise ValueError("Raw kernel exceeds the OEM RedBoot available RAM")
    if image_guard_end >= KERNEL_BASE:
        raise ValueError("Decompressed Image plus 2 MiB guard overlaps zImage load")
    if raw[-len(dtb):] != dtb:
        raise AssertionError("Appended DTB verification failed")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    output = args.out_dir / f"nslu2-openwrt-{args.kernel_version}-raw-kernel.bin"
    output.write_bytes(raw)
    checksum, checksum_size = posix_cksum(output)
    if checksum_size != raw_size:
        raise AssertionError("POSIX checksum length mismatch")

    compiler = compiler_from_header(args.compiler_header)
    built_release = args.kernel_release.read_text(encoding="utf-8").strip()
    if args.gcc_version not in compiler:
        raise ValueError(
            f"Built compiler does not contain pinned GCC {args.gcc_version}: {compiler}"
        )
    if built_release != args.kernel_version:
        raise ValueError(
            f"Built kernel release {built_release!r} != pinned {args.kernel_version!r}"
        )

    manifest = {
        "schema": 1,
        "warning": "RAM/TFTP candidate only; never flash this raw image",
        "hardware_status": "CI-built; physical NSLU2 boot not yet validated",
        "source": {
            "openwrt_commit": args.openwrt_commit,
            "kernel_version": args.kernel_version,
            "source_lock_sha256": sha256(args.source_lock.read_bytes()),
            "compiler": compiler,
            "built_kernel_release": built_release,
        },
        "target": {
            "openwrt_target": "ixp4xx",
            "openwrt_subtarget": "generic",
            "openwrt_device": "linksys_nslu2",
            "dt_model": model,
            "dt_compatible": compatible,
            "bootargs": bootargs,
        },
        "artifact": {
            "filename": output.name,
            "sha256": sha256(raw),
            "posix_cksum": checksum,
            "size_bytes": raw_size,
            "size_hex": f"0x{raw_size:08x}",
            "zimage_size_bytes": len(zimage),
            "zimage_sha256": sha256(zimage),
            "dtb_size_bytes": len(dtb),
            "dtb_sha256": sha256(dtb),
            "xz_offset": f"0x{xz_offset:x}",
            "xz_stream_size_bytes": xz_size,
            "decompressed_image_size_bytes": image_size,
        },
        "ram_contract": {
            "redboot_load_base": "0x01000000",
            "candidate_end_exclusive": f"0x{raw_end:08x}",
            "conservative_window_end_exclusive": "0x01400000",
            "redboot_available_end_exclusive": "0x01ff3000",
            "decompressed_image_base": "0x00008000",
            "decompressed_image_guard_bytes": IMAGE_GUARD,
            "decompressed_image_guard_end_exclusive": f"0x{image_guard_end:08x}",
        },
        "config_assertions": {
            "required_builtins": list(REQUIRED_BUILTINS),
            "baseline_untrimmed": list(BASELINE_UNTRIMMED),
            "optimize_for_size": False,
        },
    }
    (args.out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (args.out_dir / "sha256.txt").write_text(
        f"{manifest['artifact']['sha256']}  {output.name}\n", encoding="utf-8"
    )
    (args.out_dir / "posix-cksum.txt").write_text(
        f"{checksum} {raw_size} {output.name}\n", encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
