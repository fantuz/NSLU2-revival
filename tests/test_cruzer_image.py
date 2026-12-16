# SPDX-License-Identifier: GPL-2.0-only
"""No root, devices or mounts. All media fixtures live in TemporaryDirectory."""

import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import usb_preflight as host
from cruzer_image import verify_backup

USB = {"uuid": str(uuid.UUID(int=12)), "label": "SCRATCH"}
MANIFEST = {"files": {"/init": "sample"}, "links": {}, "archive_sha256": "test"}
OFFSET = 512 * host.START
SB = OFFSET + 1024


def image_for(part):
    image = bytearray(OFFSET)
    image[510:512] = b"\x55\xaa"
    image[450] = 0x83
    struct.pack_into("<II", image, 454, host.START, len(part) // 512)
    return image + part


class BackupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)
        self.raw = image_for(bytes(4096 * 8))
        struct.pack_into("<I", self.raw, SB + 4, 8)
        struct.pack_into("<I", self.raw, SB + 0x18, 2)
        struct.pack_into("<HH", self.raw, SB + 0x38, 0xEF53, 1)
        struct.pack_into("<I", self.raw, SB + 0x60, 0x40)
        self.raw[SB + 0x68:SB + 0x78] = uuid.UUID(USB["uuid"]).bytes
        self.raw[SB + 0x78:SB + 0x88] = USB["label"].encode().ljust(16, b"\0")
        self.header = (
            "Filesystem volume name: SCRATCH\nFilesystem UUID: " + USB["uuid"] +
            "\nFilesystem state: clean\nFilesystem features: extents orphan_file\n"
            "Orphan file inode: 12\nBlock size: 4096\nBlock count: 8\n"
        ).encode()
        self.log = b"fixture exit 0\n"
        size = patch.object(host, "DISK_BYTES", len(self.raw))
        size.start()
        self.addCleanup(size.stop)

    def save(self, **changes):
        report = dict(schema=1, uuid=USB["uuid"], status="PASS", probe_sha256=host.PIN,
                      archive_sha256=MANIFEST["archive_sha256"], image_bytes=host.DISK_BYTES,
                      image_verified=True, image_sha256=hashlib.sha256(self.raw).hexdigest(),
                      filesystem="clean, e2fsck -fn exit 0", e2fsck_exit=0, unmounted=True,
                      disk_and_part_ro=True, write_counters_zero=True, files_verified=1,
                      links_verified=0, superblock_sha256=hashlib.sha256(self.header).hexdigest(),
                      e2fsck_sha256=hashlib.sha256(self.log).hexdigest())
        report.update(changes)
        (self.out / "report.json").write_text(json.dumps(report))
        (self.out / "superblock.txt").write_bytes(self.header)
        (self.out / "root-manifest.json").write_text(json.dumps(MANIFEST))
        (self.out / "e2fsck.txt").write_bytes(self.log)
        (self.out / "disk.img").write_bytes(self.raw)

    def check(self):
        verify_backup(self.out, USB, MANIFEST)

    def test_read_only(self):
        self.save()
        before = {p.name: p.read_bytes() for p in self.out.iterdir()}
        self.check()
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.out.iterdir()})

    def test_refuse_stale_or_incomplete_report(self):
        for key, value in (("status", "INCOMPLETE"), ("schema", True), ("unmounted", False),
                           ("image_verified", 1), ("archive_sha256", "old"), ("uuid", "other"),
                           ("probe_sha256", "other"), ("e2fsck_exit", 4), ("files_verified", 2),
                           ("disk_and_part_ro", False), ("write_counters_zero", False)):
            with self.subTest(key=key):
                self.save(**{key: value})
                with self.assertRaises(ValueError):
                    self.check()

    def test_inconsistent_files(self):
        for name, data in (("root-manifest.json", b"{}"), ("superblock.txt", b"replaced"),
                           ("e2fsck.txt", b""), ("disk.img", self.raw[:-1]),
                           ("disk.img", self.raw[:-1] + b"x"), ("report.json", b"invalid")):
            with self.subTest(name=name):
                self.save()
                (self.out / name).write_bytes(data)
                with self.assertRaises(ValueError):
                    self.check()
        self.header = self.header.replace(b"state: clean", b"state: clean with errors")
        self.save()
        with self.assertRaises(ValueError):
            self.check()

    def test_invalid_disk_even_with_matching_digest(self):
        for offset in (450, 454, 458, 462, 510, SB + 4, SB + 0x18, SB + 0x38, SB + 0x3A,
                       SB + 0x60, SB + 0x66, SB + 0x68, SB + 0x78, SB + 0xE8, SB + 0x150):
            with self.subTest(offset=offset):
                bit = 4 if offset == SB + 0x60 else 1
                self.raw[offset] ^= bit
                self.save()
                with self.assertRaises(ValueError):
                    self.check()
                self.raw[offset] ^= bit

    @unittest.skipUnless(sys.platform == "linux", "uses Linux symlinks")
    def test_reject_symlink_and_directory(self):
        self.save()
        path = self.out / "disk.img"
        real = path.rename(self.out / "ordinary")
        path.symlink_to(real)
        with self.assertRaises(ValueError):
            self.check()
        path.unlink()
        path.mkdir()
        with self.assertRaises(ValueError):
            self.check()

    @unittest.skipUnless(sys.platform == "linux" and shutil.which("mke2fs"), "uses e2fsprogs")
    def test_real_ext4_regular_file(self):
        part = self.out / "fixture.img"
        subprocess.run(["mke2fs", "-q", "-t", "ext4", "-L", USB["label"], "-U", USB["uuid"],
                        "-b", "4096", part, "32M"], env=host.ENV, check=True)
        self.header = host.command("dumpe2fs", "-h", part)
        self.log = host.command("e2fsck", "-fn", part)
        self.raw = image_for(part.read_bytes())
        with patch.object(host, "DISK_BYTES", len(self.raw)):
            self.save()
            self.check()


    @unittest.skipUnless(sys.platform == "linux" and shutil.which("mke2fs"), "uses e2fsprogs")
    def test_backup_to_offline_check(self):
        # Real dd, direct read, blkid, fsck, debugfs, and the actual report
        # writer. Only the device inventory and privileges are simulated.
        root = self.out / "source"
        root.mkdir()
        payload = b"fixture\n"
        (root / "init").write_bytes(payload)
        (root / "init").chmod(0o755)
        part = self.out / "partition.img"
        subprocess.run(["mke2fs", "-q", "-t", "ext4", "-d", root, "-L", USB["label"],
                        "-U", USB["uuid"], "-b", "4096", part, "32M"], env=host.ENV, check=True)
        disk = self.out / "whole.img"
        disk.write_bytes(image_for(part.read_bytes()))
        manifest = dict(MANIFEST, files={"/init": hashlib.sha256(payload).hexdigest()},
                        directories=[], executables=["/init"])
        original_command, popen = host.command, subprocess.Popen

        def unprivileged(*args, root=False, **kwargs):
            if args[0] in ("sudo", "blockdev"):
                return
            self.assertIn(args[0], ("dd", "blkid", "dumpe2fs", "e2fsck", "debugfs"))
            return original_command(*args, **kwargs)

        def launch(argv, **kwargs):
            if argv[0] == "sudo":
                self.assertEqual(argv[:4], ["sudo", "--", "dd", f"if={disk}"])
                argv = argv[2:]
            return popen(argv, **kwargs)

        with patch.object(host, "DISK_BYTES", disk.stat().st_size), \
                patch.object(host, "command", side_effect=unprivileged), \
                patch.object(host, "verify_same"), patch.object(host.os, "sync"), \
                patch.object(subprocess, "Popen", side_effect=launch):
            host.backup(self.out, USB, ((disk, part), "fixture", 1), manifest)
            saved, = self.out.glob("nslu2-private-*")
            # Remove the two source fixtures from the test before the offline pass.
            disk.unlink()
            part.unlink()
            verify_backup(saved, USB, manifest)


if __name__ == "__main__":
    unittest.main()
