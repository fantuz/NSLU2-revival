# SPDX-License-Identifier: GPL-2.0-only
"""Model two future USB roles and exercise today's CI-only copy fixture."""

from dataclasses import dataclass, replace
import errno
import io
import os
from pathlib import Path, PurePosixPath
import shutil
import tempfile
import unittest
from unittest.mock import Mock, patch

import dual_usb_fixture as fixture
from dual_usb_fixture import require


@dataclass(frozen=True)
class Medium:
    serial: str
    uuid: str
    capacity: int
    port: str
    disk: str
    part: str
    sequence: int
    partitions: int = 1
    mounted: bool = False
    protected: tuple = (True, True)


# Invented identities, capacities and physical port names. No device operations.
SOURCE = Medium("fixture-source", "fs-a", 8_000_000_000, "power", "sda", "sda1", 1)
TARGET = Medium("fixture-target", "fs-b", 4_000_000_000, "ethernet", "sdb", "sdb1", 2,
                protected=(False, False))


def roles(disks, trial, *, approved=False, previous=None):
    """Executable acceptance criteria for #63, independent of Linux disk order."""
    require(approved and trial in ("a", "b") and len(disks) == 2, "unexpected inventory")
    by_serial = {d.serial: d for d in disks}
    require(set(by_serial) == {SOURCE.serial, TARGET.serial}, "ambiguous identity")
    pair = by_serial[SOURCE.serial], by_serial[TARGET.serial]
    require(len({d.disk for d in pair} | {d.part for d in pair}) == 4, "aliased devices")
    for actual, expected in zip(pair, (SOURCE, TARGET)):
        require((actual.uuid, actual.capacity) == (expected.uuid, expected.capacity),
                "filesystem or disk changed")
        require(actual.port == (expected.port if trial == "a" else
                                (TARGET if expected is SOURCE else SOURCE).port),
                "wrong direct port")
        require(actual.part == actual.disk + "1" and actual.partitions == 1
                and not actual.mounted, "unexpected layout")
        require(actual.protected == expected.protected, "wrong disk or partition protection")
    require(previous is None or previous == pair, "stale mapping")
    return pair


class Inventory(unittest.TestCase):
    def test_roles_follow_identity_across_both_ports_and_enumeration_orders(self):
        for trial, ports in (("a", ("power", "ethernet")), ("b", ("ethernet", "power"))):
            for first, second in (("sda", "sdb"), ("sdb", "sda")):
                src = replace(SOURCE, port=ports[0], disk=first, part=first + "1")
                dst = replace(TARGET, port=ports[1], disk=second, part=second + "1")
                for disks in ((src, dst), (dst, src)):
                    self.assertEqual(roles(disks, trial, approved=True), (src, dst))

    def test_reject_ambiguous_media_and_missing_approval(self):
        with self.assertRaises(ValueError):
            roles((SOURCE, TARGET), "a")
        for disks in ((SOURCE,), (SOURCE, TARGET, TARGET),
                      (replace(SOURCE, serial=TARGET.serial), replace(TARGET, serial=SOURCE.serial))):
            with self.assertRaises(ValueError):
                roles(disks, "a", approved=True)
        for change in (dict(serial=SOURCE.serial), dict(uuid=SOURCE.uuid), dict(capacity=1),
                       dict(port="ethernet/hub"), dict(port="power"), dict(disk="sda", part="sda1"),
                       dict(part="sda1"), dict(partitions=2), dict(mounted=True),
                       dict(protected=(False, True))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                roles((SOURCE, replace(TARGET, **change)), "a", approved=True)

    def test_reject_lost_protection_and_replug(self):
        pair = roles((SOURCE, TARGET), "a", approved=True)
        for protected in ((False, True), (True, False), (False, False)):
            with self.assertRaises(ValueError):
                roles((replace(SOURCE, protected=protected), TARGET), "a", approved=True)
        with self.assertRaisesRegex(ValueError, "stale"):
            roles((SOURCE, replace(TARGET, sequence=3)), "a", approved=True, previous=pair)


class Mounts(unittest.TestCase):
    src = "101 1 7:3 / /src ro,nodev,nosuid,noexec - ext4 /dev/loop3 ro,norecovery"
    dst = "102 1 7:4 / /dst rw,nodev,nosuid,noexec - ext4 /dev/loop4 rw"

    def test_whole_loop_mounts(self):
        self.assertEqual(fixture.mount_record([self.src, self.dst], PurePosixPath("/src"), "7:3", True),
                         ("101", "7:3"))
        self.assertEqual(fixture.mount_record([self.dst], PurePosixPath("/dst"), "7:4", False),
                         ("102", "7:4"))

    def test_reject_fallback_aliases_and_missing_protections(self):
        alias = self.src.replace("/src", "/alias")
        nested = self.dst.replace("/dst", "/src/bin")
        for lines in ([], [self.src, self.src], [self.src, alias], [self.src, nested],
                      [self.src.replace(" / ", " /bind ")], [self.src.replace("7:3", "7:5")],
                      [self.src.replace("ext4", "tmpfs")], [self.src.replace("loop3", "loop4")],
                      [self.src.replace("ro,", "rw,")], [self.src.replace(",norecovery", "")]):
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                fixture.mount_record(lines, PurePosixPath("/src"), "7:3", True)
        for flag in ("nodev", "noexec", "nosuid", "rw"):
            with self.assertRaises(ValueError):
                fixture.mount_record([self.dst.replace(flag, "")], PurePosixPath("/dst"), "7:4", False)


@unittest.skipUnless(os.getenv("NSLU2_ROOTFS"), "provide the pinned root archive")
class Copy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = Path(os.environ["NSLU2_ROOTFS"])
        cls.hashes = fixture.expected(cls.archive)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src, self.dest = Path(tmp.name) / "src", Path(tmp.name) / "dest"
        self.scratch = self.dest / "scratch"
        self.scratch.mkdir(parents=True)
        self.src.mkdir()
        fixture.seed(self.archive, self.src, self.hashes)

    def copy(self, guard=lambda: None):
        fixture.transfer(self.src, self.dest, self.hashes, guard)

    def test_repeat_and_reread_then_detect_one_byte_change(self):
        self.assertEqual((len(self.hashes), fixture.TOTAL), (7, 1_295_359))
        self.copy()
        with self.assertRaisesRegex(ValueError, "already in use"):
            self.copy()
        file = self.scratch / "transfer-b/lib/libc.so"
        with file.open("r+b") as out:
            out.write(b"\0")
        with self.assertRaisesRegex(ValueError, "bad content"):
            fixture.verify(self.scratch, self.hashes, lambda: None)

    def test_wrong_source_rejected_before_first_write(self):
        (self.src / "sbin/procd").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "bad content"):
            self.copy()
        self.assertFalse(any(self.scratch.iterdir()))

    def test_exclusive_output_and_no_aliases(self):
        prior = self.scratch / "transfer-a"
        prior.write_bytes(b"retain")
        with self.assertRaisesRegex(ValueError, "already in use"):
            self.copy()
        self.assertEqual(prior.read_bytes(), b"retain")
        prior.unlink()
        os.link(self.src / "bin/ubus", self.src / "alias")
        with self.assertRaisesRegex(ValueError, "linked"):
            self.copy()

    @unittest.skipIf(os.name == "nt", "Linux symlink checks")
    def test_symlinks(self):
        self.scratch.rmdir()
        self.scratch.symlink_to(self.src)
        with self.assertRaisesRegex(ValueError, "linked"):
            self.copy()
        self.scratch.unlink()
        self.scratch.mkdir()
        (self.src / "sbin").rename(self.src / "moved")
        (self.src / "sbin").symlink_to("moved")
        with self.assertRaisesRegex(ValueError, "linked"):
            self.copy()

    def test_low_space_and_short_writes(self):
        usage = shutil.disk_usage(self.dest)
        with patch.object(shutil, "disk_usage", return_value=usage._replace(free=1)):
            with self.assertRaisesRegex(ValueError, "space"):
                self.copy()
        self.assertFalse(any(self.scratch.iterdir()))
        with patch.object(fixture.os, "fsync", side_effect=OSError(errno.ENOSPC, "full")):
            with self.assertRaises(OSError) as exc:
                self.copy()
            self.assertEqual(exc.exception.errno, errno.ENOSPC)
        self.assertFalse((self.scratch / "transfer-b").exists())
        out = Mock()
        out.write.return_value = 0
        with self.assertRaisesRegex(ValueError, "short write"):
            fixture.stream(io.BytesIO(b"x"), "bin/ubus", "", out)

    def test_recheck_before_each_file(self):
        def missing_mount():
            if (self.scratch / "transfer-a/bin/busybox").exists():
                raise ValueError("mount vanished")

        with self.assertRaisesRegex(ValueError, "vanished"):
            self.copy(missing_mount)
        self.assertFalse((self.scratch / "transfer-a/bin/ubus").exists())
