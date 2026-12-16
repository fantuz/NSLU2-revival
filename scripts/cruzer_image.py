# SPDX-License-Identifier: GPL-2.0-only
"""Offline consistency checks for one private, completed Cruzer backup."""

import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import uuid

import usb_preflight as host
from usb_preflight import require


def _regular(path):
    # Reject links, devices and FIFOs before opening. On Linux also refuse a
    # last-moment symlink substitution and check the opened inode.
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode), "expected a regular evidence file")
    flags = getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    stream = open(path, "rb", opener=lambda p, f: os.open(p, f | flags))
    if not os.path.samestat(before, os.fstat(stream.fileno())):
        stream.close()
        raise ValueError("evidence file changed while opening")
    return stream


def _read(path):
    with _regular(path) as stream:
        data = stream.read(1024 * 1024 + 1)
    require(0 < len(data) <= 1024 * 1024, "empty or oversized evidence file")
    return data


def _inspect_image(image, usb, fields):
    before = os.fstat(image.fileno())
    require(before.st_size == host.DISK_BYTES, "wrong whole-disk image length")
    mbr = image.read(512)
    require(mbr[510:512] == b"\x55\xaa" and mbr[446] in (0, 128)
            and mbr[450] == 0x83 and mbr[462:510] == bytes(48),
            "expected one Linux partition in the MBR")
    start, sectors = struct.unpack_from("<II", mbr, 454)
    require(start == host.START and (start + sectors) * 512 == host.DISK_BYTES,
            "unexpected MBR partition bounds")
    image.seek(start * 512 + 1024)
    sb = image.read(1024)
    require(len(sb) == 1024 and struct.unpack_from("<HH", sb, 0x38) == (0xEF53, 1),
            "missing or unclean ext4 superblock")

    # Field offsets and masks from docs.kernel.org/filesystems/ext4/super.html.
    def u32(offset):
        return struct.unpack_from("<I", sb, offset)[0]

    require(u32(0x60) & 0x40 and not u32(0x60) & 0x0C,
            "expected ext4 extents with no journal recovery")
    require(not u32(0x64) & 0x10000 and u32(0xE8) == 0, "orphan recovery pending")
    require(u32(0x18) <= 2, "unsupported block size for this board")
    size = 1024 << u32(0x18)
    blocks = u32(0x04) | (u32(0x150) << 32)
    require(blocks * size == sectors * 512 and fields["Block count"] == str(blocks)
            and fields["Block size"] == str(size), "ext4 geometry mismatch")
    require(str(uuid.UUID(bytes=sb[0x68:0x78])) == fields["Filesystem UUID"] == usb["uuid"]
            and fields["Filesystem volume name"] == usb["label"]
            and sb[0x78:0x88] == usb["label"].encode().ljust(16, b"\0"),
            "ext4 identity mismatch")
    image.seek(0)
    digest = hashlib.sha256()
    for chunk in iter(lambda: image.read(4 * 1024 * 1024), b""):
        digest.update(chunk)
    after = os.fstat(image.fileno())
    require(before.st_mtime_ns == after.st_mtime_ns and image.tell() == after.st_size
            == before.st_size, "image changed during verification")
    return digest.hexdigest()


def verify_backup(directory: Path, usb: dict, manifest: dict) -> None:
    """Check a host backup with trusted identity() and audit() inputs.

    Reads regular files only. Reports are local integrity records and cannot
    authenticate an untrusted backup or prove the current physical key's state.
    """
    try:
        require(stat.S_ISDIR(directory.lstat().st_mode), "expected backup directory")
        report = json.loads(_read(directory / "report.json"))
        require(isinstance(report, dict) and report.get("status") == "PASS",
                "backup report incomplete")
        expected = dict(schema=1, uuid=usb["uuid"], probe_sha256=host.PIN,
                        archive_sha256=manifest["archive_sha256"],
                        image_verified=True, image_bytes=host.DISK_BYTES,
                        filesystem="clean, e2fsck -fn exit 0", e2fsck_exit=0,
                        unmounted=True, write_counters_zero=True, disk_and_part_ro=True,
                        files_verified=len(manifest["files"]), links_verified=len(manifest["links"]))
        for key, value in expected.items():
            require(type(report.get(key)) is type(value) and report[key] == value,
                    f"backup report mismatch for {key}")
        require(json.loads(_read(directory / "root-manifest.json")) == manifest,
                "saved root manifest differs from audited archive")
        header = _read(directory / "superblock.txt")
        log = _read(directory / "e2fsck.txt")
        require(hashlib.sha256(header).hexdigest() == report["superblock_sha256"]
                and hashlib.sha256(log).hexdigest() == report["e2fsck_sha256"]
                and log.strip(), "saved filesystem evidence mismatch")
        text = header.decode()
        host.clean_superblock(text)
        fields = {k: v.strip() for line in text.splitlines() if ":" in line
                  for k, v in [line.split(":", 1)]}
        with _regular(directory / "disk.img") as image:
            require(_inspect_image(image, usb, fields) == report["image_sha256"],
                    "image digest mismatch")
    except (KeyError, OSError, TypeError, UnicodeError, json.JSONDecodeError,
            RecursionError, struct.error):
        raise ValueError("missing, malformed or unreadable backup evidence") from None
