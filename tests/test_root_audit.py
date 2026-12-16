# SPDX-License-Identifier: GPL-2.0-only
"""Run with NSLU2_ROOTFS set to the published .tar.gz for integration tests."""

import io
import os
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import nslu2_root_audit as root


def link(name, target):
    item = tarfile.TarInfo(name)
    item.type = tarfile.SYMTYPE
    item.linkname = target
    return item


class ArchiveSafety(unittest.TestCase):
    def test_only_pinned_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "invalid.tar.gz"
            archive.write_bytes(b"not a tar")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                root.audit(archive)

    def test_bad_paths(self):
        for paths in (["/bin"], ["./a/../b"], ["bin", "./bin"],
                      [link("dir", "x"), "dir/tool"]):
            with self.subTest(paths=paths), self.assertRaises(ValueError):
                root.index_archive([tarfile.TarInfo(p) if isinstance(p, str) else p
                                    for p in paths])

    def test_guest_links(self):
        for target in ("../escape", "a", "b", "missing", "/missing", ""):
            with self.subTest(target=target), self.assertRaises(ValueError):
                root.resolve({"/a": link("a", target), "/b": link("b", "a")}, "/a", {})
        entries = {"/a": link("a", "/b"), "/b": tarfile.TarInfo("b")}
        self.assertEqual(root.resolve(entries, "/a", {}), "/b")

    def test_truncated_elf(self):
        for size in (0, 51, 52):
            with self.assertRaises(ValueError):
                root.elf_deps(b"\0" * size)


@unittest.skipUnless(os.environ.get("NSLU2_ROOTFS"), "NSLU2_ROOTFS not set")
class PublishedArchive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = Path(os.environ["NSLU2_ROOTFS"])
        cls.manifest = root.audit(cls.path)

    def test_manifest(self):
        manifest = self.manifest
        self.assertEqual(manifest["directories"], ["/dev", "/proc", "/sys", "/tmp"])
        self.assertEqual(manifest["links"][root.LOADER], "libc.so")
        self.assertIn("/sbin/init", manifest["executables"])
        self.assertIn("/lib/libgcc_s.so.1", manifest["files"])
        self.assertIn("/usr/lib/libjson-c.so.5.4.0", manifest["files"])
        self.assertEqual(sum(p.endswith(".ko") for p in manifest["files"]), 48)
        self.assertTrue(set(root.BASE + root.SCRIPTS) <= set(manifest["files"]))
        self.assertTrue(all(len(t.encode()) < 60 for t in manifest["links"].values()))
        self.assertEqual(manifest["listings"]["/etc/dropbear"], [])
        self.assertEqual(manifest["listings"]["/tmp"], [])
        self.assertIn("/etc/config/dhcp", manifest["files"])
        self.assertIn("/etc/shadow", manifest["files"])
        self.assertIn("/etc/rc.d/S19dropbear", manifest["links"])
        self.assertIn("/etc/board.json", manifest["absent"])

    def test_critical_changes(self):
        # Tamper only after pin verification, exercising individual content gates.
        with tarfile.open(self.path) as archive:
            entries = root.index_archive(archive)
            extract = archive.extractfile
            for path, before, after, expected in (
                ("/sbin/init", b"ELF\x01\x02", b"ELF\x01\x01", "big-endian"),
                ("/sbin/init", root.LOADER.encode(), b"/bogus", "interpreter"),
                ("/sbin/init", b"libc.so\0", b"fake.so\0", "needs fake"),
                ("/etc/board.d/02_network", b"linksys,nslu2", b"linksys,other", "DHCP"),
                ("/lib/modules/6.12.33/evdev.ko", b"6.12.33", b"6.12.34", "vermagic"),
            ):
                with self.subTest(path=path, expected=expected):
                    item = entries[path]
                    data = extract(item).read().replace(before, after.ljust(len(before), b"!"))
                    def changed(member):
                        return io.BytesIO(data) if member is item else extract(member)
                    with patch.object(archive, "extractfile", changed):
                        with self.assertRaisesRegex(ValueError, expected):
                            root.inspect(archive)

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "manifest.json"
            dest.write_bytes(b"existing")
            with patch.object(sys, "argv", ["audit", str(self.path), "--manifest", str(dest)]):
                with self.assertRaises(SystemExit) as stopped:
                    root.main()
                self.assertEqual(stopped.exception.code, 1)
            self.assertEqual(dest.read_bytes(), b"existing")


if __name__ == "__main__":
    unittest.main()
