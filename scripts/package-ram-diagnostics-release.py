#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Validate and package the frozen NSLU2 diagnostics-v7 release candidate."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import lzma
import re
import tarfile
from pathlib import Path
from typing import Any

FAMILY = "nslu2-ram-diagnostics-v7"
RAM_ONLY_BOOTARGS = "console=ttyS0,115200n8 root=/dev/ram ro rdinit=/init"
KERNEL_BASE = 0x01000000
INITRAMFS_BASE = 0x01D00000
REDBOOT_FREE_END = 0x01FF3000

PINNED = {
    "nslu2-usb-inspection-initramfs.cpio": {
        "bytes": 755596,
        "sha256": "25a483527e9ce5a34522a339ed6490f6cd9da99fb9fd53d61d1cbf11cc7c6e3f",
        "posix_cksum": 1247531511,
    },
    "nslu2-usb-inspection-kernel.bin": {
        "bytes": 3141227,
        "sha256": "0f77f169b4c7e331e4071b7c5f79b95bef1680a074d4459965fb32c172dfe467",
        "posix_cksum": 1754742716,
    },
}

PROBE_MEMBERS = {
    "nslu2-usb-inspection-initramfs.cpio":
        "nslu2-usb-inspection-initramfs.cpio",
    "nslu2-usb-inspection-kernel.bin":
        "nslu2-usb-inspection-kernel.bin",
    "manifest.json": "manifest.json",
    "manifest.txt": "manifest.txt",
    "SHA256SUMS": "sha256.txt",
    "POSIX-CKSUMS": "posix-cksum.txt",
}

STATIC_MEMBERS = {
    "README-FIRST.md": "release/README-FIRST.md",
    "LICENSE": "LICENSE",
    "LICENSES/GPL-2.0-only.txt": "LICENSES/GPL-2.0-only.txt",
    "LICENSES/MIT-musl.txt": "LICENSES/MIT-musl.txt",
    "LICENSES/LicenseRef-LICENSE.ixp4xx.txt":
        "LICENSES/LicenseRef-LICENSE.ixp4xx.txt",
    "SOURCE-PROVENANCE.md": "SOURCE-PROVENANCE.md",
    "THIRD-PARTY-NOTICES.md": "THIRD-PARTY-NOTICES.md",
    "RELEASE-CHECKLIST.md": "RELEASE-CHECKLIST.md",
    "components.json": "release/components.json",
}

EXPECTED_COMPONENT_NAMES = {
    "NSLU2-revival original material",
    "Linux kernel",
    "BusyBox",
    "musl",
    "GCC runtime",
    "Intel IXP4xx NPE-B firmware",
}
REQUIRED_COMPONENT_FIELDS = {
    "name",
    "version",
    "license",
    "origin",
    "binary_included",
    "source_status",
    "publication",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def _crc_table() -> tuple[int, ...]:
    table = []
    polynomial = 0x04C11DB7
    for value in range(256):
        crc = value << 24
        for _ in range(8):
            if crc & 0x80000000:
                crc = ((crc << 1) ^ polynomial) & 0xFFFFFFFF
            else:
                crc = (crc << 1) & 0xFFFFFFFF
        table.append(crc)
    return tuple(table)


CRC_TABLE = _crc_table()


def posix_cksum(data: bytes) -> int:
    crc = 0
    for value in data:
        crc = ((crc << 8) & 0xFFFFFFFF) ^ CRC_TABLE[
            ((crc >> 24) ^ value) & 0xFF
        ]
    length = len(data)
    while length:
        value = length & 0xFF
        crc = ((crc << 8) & 0xFFFFFFFF) ^ CRC_TABLE[
            ((crc >> 24) ^ value) & 0xFF
        ]
        length >>= 8
    return (~crc) & 0xFFFFFFFF


def read_regular(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"required regular file is missing: {path}")
    return path.read_bytes()


def load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(read_regular(path))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"invalid JSON: {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"JSON root must be an object: {path}")
    return value


def parse_sha256(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in read_regular(path).decode("utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9._-]+)", line)
        if not match or match.group(2) in values:
            raise ValueError(f"invalid SHA-256 line: {line!r}")
        values[match.group(2)] = match.group(1)
    return values


def parse_posix(path: Path) -> dict[str, tuple[int, int]]:
    values: dict[str, tuple[int, int]] = {}
    for line in read_regular(path).decode("utf-8").splitlines():
        match = re.fullmatch(
            r"([0-9]+) ([0-9]+) ([A-Za-z0-9._-]+)", line
        )
        if not match or match.group(3) in values:
            raise ValueError(f"invalid POSIX checksum line: {line!r}")
        values[match.group(3)] = (int(match.group(1)), int(match.group(2)))
    return values


def validate_load_ranges(manifest: dict[str, Any]) -> None:
    kernel = manifest["kernel_image"]
    initramfs = manifest["initramfs"]
    if kernel["load"] != KERNEL_BASE or initramfs["load"] != INITRAMFS_BASE:
        raise ValueError("unexpected RAM load address")
    for name, item in (("kernel", kernel), ("initramfs", initramfs)):
        if item["bytes"] <= 0 or item["end"] != item["load"] + item["bytes"]:
            raise ValueError(f"invalid {name} range")
        if item["end"] > REDBOOT_FREE_END:
            raise ValueError(f"{name} exceeds RedBoot free RAM")
    if not (
        kernel["end"] <= initramfs["load"]
        or initramfs["end"] <= kernel["load"]
    ):
        raise ValueError("kernel and initramfs RAM ranges overlap")
    dtb = manifest["appended_dtb"]
    if (
        dtb["linux_initrd_start"] != initramfs["load"]
        or dtb["linux_initrd_end"] != initramfs["end"]
    ):
        raise ValueError("DTB initramfs range does not match manifest")


def validate_probe(probe_dir: Path) -> dict[str, Any]:
    manifest = load_json(probe_dir / "manifest.json")
    warning = str(manifest.get("warning", "")).lower()
    if "ram/tftp" not in warning or "never flash" not in warning:
        raise ValueError("manifest lacks the RAM/TFTP never-flash warning")
    if manifest.get("diagnostics", {}).get("version") != 7:
        raise ValueError("release family requires diagnostics version 7")
    if manifest.get("appended_dtb", {}).get("bootargs") != RAM_ONLY_BOOTARGS:
        raise ValueError("unsafe or unexpected boot arguments")

    validate_load_ranges(manifest)
    sha_lines = parse_sha256(probe_dir / "sha256.txt")
    posix_lines = parse_posix(probe_dir / "posix-cksum.txt")
    if set(sha_lines) != set(PINNED) or set(posix_lines) != set(PINNED):
        raise ValueError("checksum files must contain exactly the two payloads")

    manifest_items = {
        manifest["initramfs"]["file"]: manifest["initramfs"],
        manifest["kernel_image"]["file"]: manifest["kernel_image"],
    }
    if set(manifest_items) != set(PINNED):
        raise ValueError("manifest names do not identify the frozen pair")

    result: dict[str, Any] = {}
    for name, expected in PINNED.items():
        payload = read_regular(probe_dir / name)
        observed = {
            "bytes": len(payload),
            "sha256": sha256_bytes(payload),
            "posix_cksum": posix_cksum(payload),
        }
        if observed != expected:
            raise ValueError(
                f"{name} differs from the frozen diagnostics-v7 pin"
            )
        if sha_lines[name] != observed["sha256"]:
            raise ValueError(f"{name} SHA-256 file mismatch")
        if posix_lines[name] != (
            observed["posix_cksum"], observed["bytes"]
        ):
            raise ValueError(f"{name} POSIX checksum file mismatch")
        item = manifest_items[name]
        for field in ("bytes", "sha256", "posix_cksum"):
            if item[field] != observed[field]:
                raise ValueError(f"{name} manifest {field} mismatch")
        result[name] = observed
    return {"manifest": manifest, "payloads": result}


def validate_component_policy(components: dict[str, Any]) -> None:
    if components.get("release_family") != FAMILY:
        raise ValueError("component ledger does not match release family")
    status = components.get("publication_status")
    blockers = components.get("blockers")
    entries = components.get("components")
    if status not in {"blocked", "publishable"}:
        raise ValueError("invalid component publication status")
    if not isinstance(blockers, list) or not isinstance(entries, list):
        raise ValueError("component ledger is incomplete")
    if not entries:
        raise ValueError("component inventory is empty")
    states = []
    names = []
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise ValueError(f"component {index} is not an object")
        missing = REQUIRED_COMPONENT_FIELDS - set(entry)
        if missing:
            raise ValueError(
                f"component {index} is missing required fields: "
                f"{sorted(missing)}"
            )
        for field in (
            "name", "version", "license", "origin", "source_status"
        ):
            if not isinstance(entry[field], str) or not entry[field].strip():
                raise ValueError(
                    f"component {index} has invalid {field}: "
                    f"{entry[field]!r}"
                )
        state = entry["publication"]
        if state not in {"ready", "blocked"}:
            raise ValueError(
                f"component {index} has unknown publication state: {state!r}"
            )
        names.append(entry["name"])
        states.append(state)
    if len(names) != len(set(names)):
        raise ValueError("component inventory contains duplicate names")
    missing_names = EXPECTED_COMPONENT_NAMES - set(names)
    if missing_names:
        raise ValueError(
            f"component inventory is missing expected entries: "
            f"{sorted(missing_names)}"
        )
    if status == "publishable" and (
        blockers or any(state != "ready" for state in states)
    ):
        raise ValueError("publishable ledger still has blockers")
    if status == "blocked" and not (
        blockers or any(state == "blocked" for state in states)
    ):
        raise ValueError("blocked ledger does not explain the block")


def canonical_json(value: Any) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def release_members(
    repo_root: Path,
    probe_dir: Path,
    version: str,
    source_commit: str,
    workflow_run_url: str,
) -> tuple[dict[str, bytes], dict[str, Any]]:
    validation = validate_probe(probe_dir)
    components = load_json(repo_root / "release/components.json")
    validate_component_policy(components)

    members: dict[str, bytes] = {}
    for archive_name, source_name in PROBE_MEMBERS.items():
        members[archive_name] = read_regular(probe_dir / source_name)
    for archive_name, source_name in STATIC_MEMBERS.items():
        members[archive_name] = read_regular(repo_root / source_name)

    build_info = {
        "schema": 1,
        "release_family": FAMILY,
        "version": version,
        "repository": "https://github.com/fantuz/NSLU2-revival",
        "source_commit": source_commit,
        "first_known_identical_payload_commit":
            "ed2ae553ca8483974503e1c6301ade3a82a29c2d",
        "workflow_run_url": workflow_run_url,
        "classification": "RAM/TFTP only; never flash",
        "publication_status": components["publication_status"],
        "determinism": {
            "archive_member_order": "bytewise path sort",
            "tar_format": "GNU",
            "mtime": 0,
            "uid_gid": 0,
            "compression": "XZ CRC64 preset 9",
        },
    }
    members["BUILD-INFO.json"] = canonical_json(build_info)

    listed = {
        name: {"bytes": len(data), "sha256": sha256_bytes(data)}
        for name, data in sorted(members.items())
    }
    release_manifest = {
        "schema": 1,
        "release_family": FAMILY,
        "version": version,
        "source_commit": source_commit,
        "workflow_run_url": workflow_run_url,
        "classification": "RAM/TFTP only; never flash",
        "publication_status": components["publication_status"],
        "publication_blockers": components["blockers"],
        "bootargs": RAM_ONLY_BOOTARGS,
        "payloads": validation["payloads"],
        "members": listed,
    }
    members["RELEASE-MANIFEST.json"] = canonical_json(release_manifest)
    return members, release_manifest


def deterministic_tar_xz(prefix: str, members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(
        fileobj=buffer, mode="w", format=tarfile.GNU_FORMAT
    ) as archive:
        for name in sorted(members):
            if name.startswith("/") or ".." in Path(name).parts:
                raise ValueError(f"unsafe archive member: {name}")
            data = members[name]
            info = tarfile.TarInfo(f"{prefix}/{name}")
            info.size = len(data)
            info.mode = 0o644
            info.mtime = 0
            info.uid = 0
            info.gid = 0
            info.uname = ""
            info.gname = ""
            archive.addfile(info, io.BytesIO(data))
    return lzma.compress(
        buffer.getvalue(),
        format=lzma.FORMAT_XZ,
        check=lzma.CHECK_CRC64,
        preset=9,
    )


def build_release(
    repo_root: Path,
    probe_dir: Path,
    out_dir: Path,
    version: str,
    source_commit: str,
    workflow_run_url: str,
) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", version):
        raise ValueError("unsafe release version")
    if not re.fullmatch(r"[0-9a-f]{40}", source_commit):
        raise ValueError("source commit must be a full lowercase Git SHA")
    members, manifest = release_members(
        repo_root, probe_dir, version, source_commit, workflow_run_url
    )
    prefix = f"{FAMILY}-{version}"
    archive_bytes = deterministic_tar_xz(prefix, members)
    out_dir.mkdir(parents=True, exist_ok=True)
    archive_path = out_dir / f"{prefix}.tar.xz"
    archive_path.write_bytes(archive_bytes)
    archive_sha = sha256_bytes(archive_bytes)
    (out_dir / f"{archive_path.name}.sha256").write_text(
        f"{archive_sha}  {archive_path.name}\n"
    )
    (out_dir / "RELEASE-MANIFEST.json").write_bytes(
        canonical_json(manifest)
    )
    return archive_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--probe-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path)
    parser.add_argument("--version", default="snapshot")
    parser.add_argument("--source-commit", default="0" * 40)
    parser.add_argument("--workflow-run-url", default="")
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()

    validation = validate_probe(args.probe_dir)
    components = load_json(args.repo_root / "release/components.json")
    validate_component_policy(components)
    if args.check_only:
        print(json.dumps({
            "diagnostics_version":
                validation["manifest"]["diagnostics"]["version"],
            "publication_status": components["publication_status"],
            "payloads": validation["payloads"],
        }, indent=2, sort_keys=True))
        return
    if args.out_dir is None:
        parser.error("--out-dir is required unless --check-only is used")
    archive = build_release(
        args.repo_root,
        args.probe_dir,
        args.out_dir,
        args.version,
        args.source_commit,
        args.workflow_run_url,
    )
    print(archive)


if __name__ == "__main__":
    main()
