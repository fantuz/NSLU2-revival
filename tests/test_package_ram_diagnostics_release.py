# SPDX-License-Identifier: GPL-2.0-only
from __future__ import annotations

import copy
import importlib.util
import json
import lzma
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts/package-ram-diagnostics-release.py"
)
SPEC = importlib.util.spec_from_file_location("release_packager", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
packager = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = packager
SPEC.loader.exec_module(packager)


class ReleasePackagerTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.probe = self.root / "probe"
        self.probe.mkdir()
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self._write_static_files()
        self._write_probe()

    def tearDown(self):
        packager.PINNED.clear()
        packager.PINNED.update(self.saved_pins)
        self.temp.cleanup()

    def _write_static_files(self):
        for archive_name, source_name in packager.STATIC_MEMBERS.items():
            path = self.repo / source_name
            path.parent.mkdir(parents=True, exist_ok=True)
            if source_name == "release/components.json":
                path.write_text(json.dumps({
                    "schema": 1,
                    "publication_status": "blocked",
                    "blockers": [{"id": "fixture"}],
                    "components": [{
                        "name": "fixture",
                        "publication": "blocked",
                    }],
                }))
            else:
                path.write_text(f"fixture for {archive_name}\n")

    def _write_probe(self):
        payload_data = {
            name: bytes((index % 251 for index in range(values["bytes"])))
            for name, values in packager.PINNED.items()
        }
        # Tests retain production pin sizes but substitute production hashes
        # temporarily so validation exercises every independent metadata path.
        self.saved_pins = copy.deepcopy(packager.PINNED)
        for name, data in payload_data.items():
            path = self.probe / name
            path.write_bytes(data)
            packager.PINNED[name] = {
                "bytes": len(data),
                "sha256": packager.sha256_bytes(data),
                "posix_cksum": packager.posix_cksum(data),
            }

        cpio_name = "nslu2-usb-inspection-initramfs.cpio"
        kernel_name = "nslu2-usb-inspection-kernel.bin"
        cpio = packager.PINNED[cpio_name]
        kernel = packager.PINNED[kernel_name]
        manifest = {
            "warning":
                "RAM/TFTP read-only inspection candidate; never flash",
            "kernel_image": {
                "file": kernel_name,
                "load": packager.KERNEL_BASE,
                "end": packager.KERNEL_BASE + kernel["bytes"],
                **kernel,
            },
            "initramfs": {
                "file": cpio_name,
                "load": packager.INITRAMFS_BASE,
                "end": packager.INITRAMFS_BASE + cpio["bytes"],
                **cpio,
            },
            "appended_dtb": {
                "bootargs": packager.RAM_ONLY_BOOTARGS,
                "linux_initrd_start": packager.INITRAMFS_BASE,
                "linux_initrd_end":
                    packager.INITRAMFS_BASE + cpio["bytes"],
            },
            "diagnostics": {"version": 6},
        }
        (self.probe / "manifest.json").write_text(json.dumps(manifest))
        (self.probe / "manifest.txt").write_text("fixture manifest\n")
        (self.probe / "sha256.txt").write_text(
            "".join(
                f"{packager.PINNED[name]['sha256']}  {name}\n"
                for name in (cpio_name, kernel_name)
            )
        )
        (self.probe / "posix-cksum.txt").write_text(
            "".join(
                f"{packager.PINNED[name]['posix_cksum']} "
                f"{packager.PINNED[name]['bytes']} {name}\n"
                for name in (cpio_name, kernel_name)
            )
        )
        (self.probe / "busybox-native-pty-test").write_bytes(b"exclude")
        (self.probe / "test-root.ext4").write_bytes(b"exclude")
        (self.probe / "accepted-token.log").write_text("exclude")

    def _build(self, name):
        out = self.root / name
        return packager.build_release(
            self.repo,
            self.probe,
            out,
            "snapshot-test",
            "a" * 40,
            "https://example.invalid/actions/runs/1",
        )

    def test_two_archives_are_identical_and_allowlisted(self):
        first = self._build("one")
        second = self._build("two")
        self.assertEqual(first.read_bytes(), second.read_bytes())

        with tarfile.open(first, mode="r:xz") as archive:
            names = {
                Path(member.name).name
                for member in archive.getmembers()
                if member.isfile()
            }
            full_names = {member.name for member in archive.getmembers()}
        expected = (
            set(packager.PROBE_MEMBERS)
            | set(packager.STATIC_MEMBERS)
            | {"BUILD-INFO.json", "RELEASE-MANIFEST.json"}
        )
        self.assertEqual(names, {Path(name).name for name in expected})
        self.assertFalse(any("busybox-native" in name for name in full_names))
        self.assertFalse(any("test-root.ext4" in name for name in full_names))
        self.assertFalse(any("token" in name for name in full_names))

    def test_checksum_drift_is_rejected(self):
        path = self.probe / "sha256.txt"
        text = path.read_text()
        path.write_text("0" * 64 + text[64:])
        with self.assertRaisesRegex(ValueError, "SHA-256 file mismatch"):
            packager.validate_probe(self.probe)

    def test_unsafe_bootargs_are_rejected(self):
        path = self.probe / "manifest.json"
        manifest = json.loads(path.read_text())
        manifest["appended_dtb"]["bootargs"] = (
            "console=ttyS0 root=/dev/sda1 rw"
        )
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "boot arguments"):
            packager.validate_probe(self.probe)

    def test_overlapping_ranges_are_rejected(self):
        manifest = json.loads((self.probe / "manifest.json").read_text())
        manifest["kernel_image"]["bytes"] = (
            packager.INITRAMFS_BASE - packager.KERNEL_BASE + 1
        )
        manifest["kernel_image"]["end"] = packager.INITRAMFS_BASE + 1
        with self.assertRaisesRegex(ValueError, "overlap"):
            packager.validate_load_ranges(manifest)

    def test_publishable_ledger_cannot_keep_blockers(self):
        ledger = {
            "publication_status": "publishable",
            "blockers": [{"id": "still-blocked"}],
            "components": [],
        }
        with self.assertRaisesRegex(ValueError, "still has blockers"):
            packager.validate_component_policy(ledger)


if __name__ == "__main__":
    unittest.main()
