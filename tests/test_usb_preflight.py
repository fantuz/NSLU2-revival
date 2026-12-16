# SPDX-License-Identifier: GPL-2.0-only
import copy
import hashlib
import io
import json
import os
import tarfile
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import usb_preflight as host


USB = dict(serial="fixture", label="scratch", uuid="example", type="ext4")
PART = dict(name="sdq1", type="part", size=host.DISK_BYTES - host.START * 512,
            fstype="ext4", label=USB["label"], uuid=USB["uuid"], mountpoints=[None])
DISK = dict(name="sdq", type="disk", tran="usb", serial=USB["serial"], fstype=None,
            size=host.DISK_BYTES, pttype="dos", children=[PART], mountpoints=[None])
CLEAN = "Filesystem state: clean\nFilesystem features: extents orphan_file\nOrphan file inode: 12\n"


class Preflight(unittest.TestCase):
    def test_verified_artifact_only(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "probe.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("usb-inspection-probe/manifest.json", json.dumps(
                    {"expected_usb": USB, "diagnostics": {"version": 7}}))
            with self.assertRaises(ValueError):
                host.identity(path)
            with path.open("ab") as f:
                f.truncate(5_146_665)
            with self.assertRaisesRegex(ValueError, "digest"):
                host.identity(path)

    def test_pinned_manifest_layout(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "probe.zip"
            source = {"bytes": 3_141_155, "sha256":
                      "a4dde8bab2dec277bdc8717b0576f7a9a033d079dd7f7443117a18a805e5e0d9"}
            for version in (7, 6):
                record = dict(diagnostics={"version": version}, expected_usb=USB,
                              source_kernel=source)
                with zipfile.ZipFile(path, "w") as z:
                    z.writestr("usb-inspection-probe/manifest.json", json.dumps(record))
                    z.writestr("padding", b"")
                padding = 5_146_665 - path.stat().st_size
                with zipfile.ZipFile(path, "w") as z:
                    z.writestr("usb-inspection-probe/manifest.json", json.dumps(record))
                    z.writestr("padding", bytes(padding))
                with patch.object(host, "PIN", hashlib.sha256(path.read_bytes()).hexdigest()):
                    if version == 7:
                        self.assertEqual(host.identity(path), USB)
                    else:
                        with self.assertRaisesRegex(ValueError, "version"):
                            host.identity(path)

    def test_locate_only_approved_digest(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            old, new = base / "old", base / "new"
            old.write_bytes(b"wrong")
            new.write_bytes(b"right")
            digest = hashlib.sha256(b"right").hexdigest()
            self.assertEqual(host.locate(None, [old, new], digest, "flag"), new)
            with self.assertRaises(ValueError):
                host.locate(None, [old], digest, "flag")
            with self.assertRaises(ValueError):
                host.locate(base / "missing", [new], digest, "flag")

    def test_offline_modes_never_probe_usb_or_run_sudo(self):
        manifest = {"files": {}, "links": {}}
        with patch.object(host, "inputs", return_value=(USB, manifest)), \
                patch.object(host, "inspect") as probe, patch.object(host, "command") as run, \
                patch.object(host.os, "umask"), patch("cruzer_image.verify_backup") as check:
            for argv in (["--check-inputs"], ["--verify-backup", "saved"]):
                with patch.object(sys, "argv", ["usb_preflight.py", *argv]):
                    host.main()
            probe.assert_not_called()
            run.assert_not_called()
            check.assert_called_once_with(Path("saved"), USB, manifest)
            with patch.object(sys, "argv", ["preflight", "--check-inputs", "--backup-dir", "."]):
                with self.assertRaises(SystemExit):
                    host.main()

    def test_direct_read_checked(self):
        with patch.object(host, "DISK_BYTES", 3), patch("subprocess.Popen") as popen:
            proc = popen.return_value.__enter__.return_value
            for payload, status in [(b"ab", 0), (b"abc", 1), (b"abcd", 0), (b"abc", 0)]:
                proc.stdout = io.BytesIO(payload)
                proc.wait.return_value = status
                if payload == b"abc" and status == 0:
                    self.assertEqual(host.direct_digest("disk"), hashlib.sha256(payload).hexdigest())
                else:
                    with self.assertRaisesRegex(ValueError, "direct read failed"):
                        host.direct_digest("disk")
            args = popen.call_args.args[0]
            self.assertIn("if=disk", args)
            self.assertIn("iflag=direct,count_bytes,fullblock", args)
            self.assertFalse(any(a.startswith("of=") for a in args))

    def test_empty_listing_is_not_proof_of_absence(self):
        for invalid in (b"", b"garbage", b"/2/040755/0/0/.//\n"):
            with self.assertRaises(ValueError):
                host.directory_names(invalid)

    def test_two_usb_disks_refused_before_protection_or_backup(self):
        other = dict(DISK, name="sdr", serial="different", size=4_000_000_000)
        for disks in ([DISK, other], [other, DISK]):
            with patch.object(host, "command", return_value=json.dumps(
                    {"blockdevices": disks})) as command:
                with self.assertRaisesRegex(ValueError, "only the approved USB disk"):
                    host.inspect(USB)
                command.assert_called_once()
                self.assertEqual(command.call_args.args[0], "lsblk")
                self.assertFalse(command.call_args.kwargs.get("root"))

    def test_disk_and_partition(self):
        self.assertEqual(host.layout([DISK], USB), (DISK, PART))
        for change in ({"tran": "ata"}, {"pttype": "gpt"}, {"fstype": "iso9660"},
                       {"serial": "unexpected"}, {"size": 512}, {"mountpoints": ["/"]},
                       {"children": []}, {"children": [PART, PART]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                host.layout([{**DISK, **change}], USB)
        for change in ({"name": "sdq2"}, {"label": "other"}, {"fstype": "vfat"},
                       {"size": 1}, {"uuid": "other"}, {"mountpoints": ["[SWAP]"]},
                       {"children": [{"name": "dm-0"}]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                host.layout([{**DISK, "children": [{**PART, **change}]}], USB)
        with self.assertRaises(ValueError):
            host.layout([DISK, copy.deepcopy(DISK)], USB)

    @unittest.skipUnless(sys.platform == "linux", "needs Linux symlinks")
    def test_by_id_and_both_sysfs_flags(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            sysfs = base / "sys"
            by_id = base / "links"
            by_id.mkdir()
            disk = copy.deepcopy(DISK)
            for row, dev, link in [(disk, "8:16", "usb-spare"),
                                   (disk["children"][0], "8:17", "usb-spare-part1")]:
                row["maj:min"] = dev
                fixture = base / row["name"]
                fixture.touch()
                (by_id / link).symlink_to(fixture)
                node = sysfs / row["name"]
                (node / "holders").mkdir(parents=True)
                (node / "stat").write_text("0 " * 17)
                (node / "ro").write_text("1")
                (node / "dev").write_text(dev)
            (sysfs / "sdq1/start").write_text(str(host.START))
            (sysfs / "sdq/queue").mkdir()
            for kind in ("physical", "logical"):
                (sysfs / f"sdq/queue/{kind}_block_size").write_text("512")
            (sysfs / "sdq/removable").write_text("1")
            (sysfs / "sdq/diskseq").write_text("3")
            with patch.multiple(host, SYS=sysfs, DEV=base, BY_ID=by_id), \
                    patch.object(Path, "is_block_device", return_value=True), \
                    patch.object(host, "command", return_value=json.dumps({"blockdevices": [disk]})):
                original = host.inspect(USB)
                host.verify_same(original, USB)
                for name in ("sdq", "sdq1"):
                    (sysfs / name / "ro").write_text("0")
                    with self.assertRaisesRegex(ValueError, "read-only flag"):
                        host.verify_same(original, USB)
                    (sysfs / name / "ro").write_text("1")
                (by_id / "usb-duplicate").symlink_to(base / "sdq")
                with self.assertRaisesRegex(ValueError, "ambiguous"):
                    host.inspect(USB)

    def test_activity_and_removal(self):
        fields = [1, 0, 8, 1] + [0] * 13
        host.check_io(" ".join(map(str, fields)))
        for n in (4, 6, 8, 11, 13, 15):
            changed = fields[:]
            changed[n] = 1
            with self.subTest(n=n), self.assertRaises(ValueError):
                host.check_io(" ".join(map(str, changed)))
        with self.assertRaises(ValueError):
            host.check_io("0 0")
        with patch.object(host, "inspect", return_value=(("d", "p"), "sdq", 8)):
            with self.assertRaises(ValueError):
                host.verify_same((("d", "p"), "sdq", 7), USB)

    def test_clean_ext4(self):
        host.clean_superblock(CLEAN)
        for text in (CLEAN.replace("clean", "clean with errors"),
                     CLEAN.replace("extents", "needs_recovery"),
                     CLEAN.replace("extents", "orphan_present"),
                     CLEAN + "First orphan inode: 999\n"):
            with self.assertRaises(ValueError):
                host.clean_superblock(text)

    def test_backup_length_and_reread(self):
        with tempfile.TemporaryDirectory() as d, patch.object(host, "DISK_BYTES", 3):
            image = Path(d) / "fixture"
            image.write_bytes(b"abc")
            digest = hashlib.sha256(b"abc").hexdigest()
            self.assertEqual(host.verify_image(image, digest), digest)
            with self.assertRaises(ValueError):
                host.verify_image(image, "0" * 64)
            image.write_bytes(b"ab")
            with self.assertRaises(ValueError):
                host.verify_image(image, digest)

    def test_failed_protection_blocks_copy(self):
        original = (("d", "p"), "sdq", 7)
        with tempfile.TemporaryDirectory() as folder, patch.object(host, "DISK_BYTES", 3), \
                patch.object(host, "command") as run, \
                patch.object(host, "verify_same", side_effect=[None, None, ValueError("RO")]):
            with self.assertRaisesRegex(ValueError, "RO"):
                host.backup(Path(folder), USB, original, {"archive_sha256": "test"})
            self.assertEqual([c.args for c in run.call_args_list],
                             [("sudo", "-v"), ("blockdev", "--setro", "d"),
                              ("blockdev", "--setro", "p")])

    def test_dirty_fs_retains_verified_backup(self):
        original = (("d", "p"), "sdq", 7)
        def fake(*args, output=None, **kwargs):
            if args[0] == "dd":
                self.assertFalse(any(str(a).startswith("of=") for a in args))
                output.write(b"abc")
            if args[0] == "dumpe2fs":
                return CLEAN.encode()
            if args[0] == "e2fsck":
                self.assertEqual(args, ("e2fsck", "-fn", "p"))
                raise ValueError("fsck failed")
        with tempfile.TemporaryDirectory() as d, patch.object(host, "DISK_BYTES", 3), \
                patch.object(host, "command", side_effect=fake), \
                patch.object(host, "direct_digest", return_value=hashlib.sha256(b"abc").hexdigest()), \
                patch.object(host, "verify_same"), patch.object(host, "verify_tree") as tree, \
                patch.object(host, "probe", side_effect=[{"PTTYPE": "dos"},
                             {"TYPE": "ext4", "LABEL": USB["label"], "UUID": USB["uuid"]}]):
            with self.assertRaisesRegex(ValueError, "fsck failed"):
                host.backup(Path(d), USB, original, {"archive_sha256": "test"})
            out, = Path(d).iterdir()
            self.assertEqual((out / "disk.img").read_bytes(), b"abc")
            report = json.loads((out / "report.json").read_text())
            self.assertTrue(report["image_verified"])
            self.assertEqual(report["status"], "INCOMPLETE")
            tree.assert_not_called()

    @unittest.skipUnless(sys.platform == "linux" and shutil.which("mke2fs"),
                         "needs Linux e2fsprogs")
    def test_real_ext4_image_without_mount_or_root(self):
        # Exercise actual debugfs output, including a symlink and embedded NULs.
        with tempfile.TemporaryDirectory() as d:
            tree = Path(d) / "files"
            tree.mkdir()
            (tree / "dev").mkdir()
            payload = b"hello\0test\n"
            (tree / "init").write_bytes(payload)
            (tree / "init").chmod(0o755)
            (tree / "link").symlink_to("init")
            image = Path(d) / "image"
            subprocess.run(["mke2fs", "-q", "-t", "ext4", "-d", tree, image, "16M"],
                           check=True, env=host.ENV)
            run = host.command
            root = {"files": {"/init": hashlib.sha256(payload).hexdigest()},
                    "links": {"/link": "init"}, "directories": ["/dev"], "executables": ["/init"]}
            run("e2fsck", "-fn", image)
            host.clean_superblock(run("dumpe2fs", "-h", image).decode())
            with patch.object(host, "command",
                              side_effect=lambda *args, root: run(*args)):
                host.verify_tree(image, root)
                for field, key in (("files", "/init"), ("links", "/link")):
                    wrong = copy.deepcopy(root)
                    wrong[field][key] = "wrong"
                    with self.assertRaises(ValueError):
                        host.verify_tree(image, wrong)


    @unittest.skipUnless(sys.platform == "linux" and os.getenv("NSLU2_ROOTFS"),
                         "needs Linux and the pinned archive")
    def test_real_manifest_on_disposable_ext4_file(self):
        archive = Path(os.environ["NSLU2_ROOTFS"])
        manifest = host.audit(archive)
        with tempfile.TemporaryDirectory() as d:
            tree = Path(d) / "root"
            for path in manifest["directories"] + list(manifest["listings"]):
                (tree / path[1:]).mkdir(parents=True, exist_ok=True)
            with tarfile.open(archive) as tar:
                for path in manifest["files"]:
                    dest = tree / path[1:]
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(tar.extractfile("." + path).read())
                    dest.chmod(tar.getmember("." + path).mode & 0o777)
            for path, target in manifest["links"].items():
                dest = tree / path[1:]
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.symlink_to(target)
            image = Path(d) / "fixture.img"
            subprocess.run(["mke2fs", "-q", "-t", "ext4", "-d", tree, image, "32M"],
                           check=True, env=host.ENV)
            run = host.command
            with patch.object(host, "command", side_effect=lambda *a, root: run(*a)):
                host.verify_tree(image, manifest)
                # Only disposable fixtures are modified. The mounted-key path
                # never opens debugfs in write mode.
                for key in ("/tmp/sysupgrade.tar", "/etc/config/network",
                            "/etc/dropbear/authorized_keys", "/etc/board.json",
                            "/sysupgrade.tgz", "/etc/rc.d/S90unexpected"):
                    with self.subTest(path=key):
                        changed = Path(d) / "changed.img"
                        shutil.copyfile(image, changed)
                        run("debugfs", "-w", "-R", "mkdir " + key, changed)
                        with self.assertRaisesRegex(ValueError, "first-boot"):
                            host.verify_tree(changed, manifest)


if __name__ == "__main__":
    unittest.main()
