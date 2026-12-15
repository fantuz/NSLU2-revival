#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Read-only Linux host preflight for the single v7 spare. No mount or repair."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

from nslu2_root_audit import audit


PIN = "e6e505c3989338ed2e3baef20ffe1d01871710d886159cf219bdc4ad169859bb"
DISK_BYTES = 15_630_336 * 512
START = 2048
SYS = Path("/sys/class/block")
BY_ID = Path("/dev/disk/by-id")
ENV = dict(os.environ, LC_ALL="C", PATH="/usr/sbin:/usr/bin:/sbin:/bin")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def identity(artifact):
    require(artifact.stat().st_size == 5_146_665, "unexpected artifact size")
    data = artifact.read_bytes()
    require(hashlib.sha256(data).hexdigest() == PIN, "unexpected v7 artifact digest")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        manifest = json.loads(z.read("usb-inspection-probe/manifest.json"))
    require(manifest["diagnostics"]["version"] == 7, "wrong diagnostic version")
    source = manifest["source_kernel"]
    require(source["bytes"] == 3_141_155 and source["sha256"] ==
            "a4dde8bab2dec277bdc8717b0576f7a9a033d079dd7f7443117a18a805e5e0d9",
            "wrong raw kernel in the build record")
    usb = manifest["expected_usb"]
    require(usb["type"] == "ext4" and all(usb[k] for k in ("serial", "label", "uuid")),
            "incomplete media identity")
    return usb


def command(*args, root=False, output=subprocess.PIPE):
    argv = (["sudo", "--"] if root else []) + [str(a) for a in args]
    quiet = args[0] == "debugfs"
    result = subprocess.run(argv, stdout=output, env=ENV, check=False,
                            stderr=subprocess.PIPE if quiet else None)
    if quiet:
        require(all(line.startswith(b"debugfs ") for line in result.stderr.splitlines()),
                f"debugfs error reading {args[2]}")
    require(result.returncode == 0, f"{args[0]} exited {result.returncode}")
    return result.stdout


def layout(rows, usb):
    disks = [d for d in rows if d["type"] == "disk" and d["tran"] == "usb"]
    require(len(disks) == 1, "attach only the approved USB disk")
    disk = disks[0]
    require(disk["serial"] == usb["serial"] and disk["size"] == DISK_BYTES,
            "disk identity or capacity mismatch")
    require(disk["pttype"] == "dos" and not disk["fstype"], "expected plain MBR")
    require(len(disk.get("children", [])) == 1, "expected just one partition")
    part = disk["children"][0]
    require(part["type"] == "part" and not part.get("children")
            and part["name"] == disk["name"] + "1"
            and part["size"] == DISK_BYTES - START * 512, "partition map mismatch")
    require(part["fstype"] == "ext4" and part["label"] == usb["label"]
            and part["uuid"] == usb["uuid"], "unexpected filesystem identity")
    for device in (disk, part):
        require(not any(device["mountpoints"]), "mounted or in use as swap")
    return disk, part


def check_io(line):
    stats = [int(n) for n in line.split()]
    require(len(stats) >= 17 and not any(stats[4:9] + stats[11:17]),
            "writes, discards, flushes or outstanding I/O detected")


def inspect(usb, protected=False):
    fields = "NAME,MAJ:MIN,TYPE,TRAN,SERIAL,SIZE,PTTYPE,FSTYPE,LABEL,UUID,MOUNTPOINTS"
    rows = json.loads(command("lsblk", "-Jb", "--tree", "-o", fields))["blockdevices"]
    disk, part = layout(rows, usb)
    name = disk["name"]
    require(re.fullmatch(r"sd[a-z]+", name), "unexpected USB disk name")
    syspath = SYS / name
    require(int((SYS / part["name"] / "start").read_text()) == START, "partition offset")
    for key in ("logical_block_size", "physical_block_size"):
        require(int((syspath / "queue" / key).read_text()) == 512, "sector size mismatch")
    require(int((syspath / "removable").read_text()) == 1, "expected removable disk")
    links = [p for p in BY_ID.glob("usb-*") if p.resolve() == Path("/dev") / name]
    require(len(links) == 1, "missing or ambiguous USB by-id link")
    paths = (links[0], links[0].with_name(links[0].name + "-part1"))
    for row, path in zip((disk, part), paths):
        base = SYS / row["name"]
        require(path.resolve(strict=True) == Path("/dev") / row["name"]
                and path.is_block_device() and (base / "dev").read_text().strip() == row["maj:min"],
                "by-id mapping mismatch")
        require(not any((base / "holders").iterdir()), "active block holder")
        check_io((base / "stat").read_text())
        if protected:
            require((base / "ro").read_text().strip() == "1", "read-only flag missing")
    return paths, name, int((syspath / "diskseq").read_text())


def verify_same(previous, usb, protected=True):
    require(previous == inspect(usb, protected), "USB changed during inspection")


def probe(path):
    data = command("blkid", "-p", "-o", "export", path, root=True)
    return dict(line.split("=", 1) for line in data.decode().splitlines() if "=" in line)


def verify_image(path, expected):
    require(path.stat().st_size == DISK_BYTES, "short or oversized backup")
    sha = hashlib.sha256()
    with path.open("rb") as image:
        for chunk in iter(lambda: image.read(4 * 1024 * 1024), b""):
            sha.update(chunk)
    require(sha.hexdigest() == expected, "backup did not match second whole-disk read")
    return sha.hexdigest()


def clean_superblock(header):
    fields = dict(line.split(":", 1) for line in header.splitlines() if ":" in line)
    require(fields["Filesystem state"].strip() == "clean", "unclean ext4 state")
    features = set(fields["Filesystem features"].split())
    require(not features.intersection({"needs_recovery", "orphan_present"}),
            "journal or orphan recovery needed")
    for key, value in fields.items():
        if "orphan" in key.lower() and key.lower() != "orphan file inode":
            require(value.strip() == "0", "unresolved orphan metadata")


def verify_tree(target, manifest):
    # debugfs defaults to read-only. Never supply -w or execute guest code.
    def read(action, path):
        require(re.fullmatch(r"/[a-zA-Z0-9_./+-]+", path) and ".." not in Path(path).parts,
                "unsafe debugfs argument")
        return command("debugfs", "-R", f"{action} {path}", target, root=True)

    def mode(path, kind):
        stat = read("stat", path).decode()
        match = re.search(r"Type:\s+(\S+)\s+Mode:\s+([0-7]+)", stat)
        require(match and match[1] == kind, f"unexpected type for {path}")
        return int(match[2], 8), stat

    for path in manifest["directories"]:
        mode(path, "directory")
    for path, dest in manifest["links"].items():
        _, stat = mode(path, "symlink")
        require(f'Fast link dest: "{dest}"' in stat.splitlines(), f"wrong link {path}")
    for path, digest in manifest["files"].items():
        bits, _ = mode(path, "regular")
        if path in manifest["executables"]:
            require(bits & 0o111, f"missing execute bit on {path}")
        require(hashlib.sha256(read("cat", path)).hexdigest() == digest,
                f"file digest mismatch for {path}")


def backup(parent, usb, original, manifest):
    parent = parent.resolve(strict=True)
    require(parent.is_dir() and not any((p / ".git").exists() for p in (parent, *parent.parents)),
            "choose private host storage outside any repository")
    require(shutil.disk_usage(parent).free >= DISK_BYTES + 256 * 1024 * 1024,
            "insufficient host space for a complete image plus 256 MiB")
    out = Path(tempfile.mkdtemp(prefix="nslu2-private-", dir=parent))
    print(f"Private evidence directory: {out}", flush=True)
    paths = original[0]
    disk, part = paths
    record = {"status": "INCOMPLETE", "uuid": usb["uuid"], "image_verified": False}

    def save():
        with (out / "report.json").open("w") as report:
            json.dump(record, report, indent=2, sort_keys=True)
            report.write("\n")
            report.flush()
            os.fsync(report.fileno())

    save()
    command("sudo", "-v")
    for path in paths:
        verify_same(original, usb, protected=False)
        command("blockdev", "--setro", path, root=True)
    verify_same(original, usb)
    whole, fs = probe(disk), probe(part)
    require(whole["PTTYPE"] == "dos" and "TYPE" not in whole, "conflicting disk signatures")
    require((fs["TYPE"], fs["LABEL"], fs["UUID"]) == ("ext4", usb["label"], usb["uuid"]),
            "direct filesystem probe failed")
    temp = out / "disk.img.partial"
    print("Read-only flags verified. Copying the whole disk to private host storage.", flush=True)
    with temp.open("xb") as output:
        command("dd", f"if={disk}", "bs=4M", f"count={DISK_BYTES}",
                "iflag=count_bytes,fullblock", "status=progress", root=True, output=output)
        output.flush()
        os.fsync(output.fileno())
    verify_same(original, usb)
    print("Comparing the image against a second disk read.", flush=True)
    digest = command("sha256sum", disk, root=True).decode().split()[0]
    record["image_sha256"] = verify_image(temp, digest)
    verify_same(original, usb)
    temp.rename(out / "disk.img")
    record.update(image_verified=True, image_bytes=DISK_BYTES)
    save()
    print("BACKUP VERIFIED. Checking ext4 without mounting or repairing.", flush=True)
    header = command("dumpe2fs", "-h", part, root=True).decode()
    (out / "superblock.txt").write_text(header)
    with (out / "e2fsck.txt").open("xb") as log:
        command("e2fsck", "-fn", part, root=True, output=log)
    clean_superblock(header)
    record["filesystem"] = "clean, e2fsck -fn exit 0"
    save()
    verify_same(original, usb)
    verify_tree(part, manifest)
    verify_same(original, usb)
    (out / "root-manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
    record.update(status="PASS", unmounted=True, write_counters_zero=True, disk_and_part_ro=True,
                  files_verified=len(manifest["files"]), links_verified=len(manifest["links"]))
    save()
    os.sync()
    print(f"HOST PREFLIGHT PASS: {record['files_verified']} files, no mount, zero writes.")
    print("Leave the key read-only and the NSLU2 off. No writable handoff is authorized.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe-zip", type=Path, required=True, help="original pinned v7 ZIP")
    parser.add_argument("--rootfs", type=Path, required=True, help="pinned OpenWrt rootfs.tar.gz")
    parser.add_argument("--backup-dir", type=Path, help="opt in to set host RO flags and back up")
    args = parser.parse_args()
    require(sys.platform == "linux" and os.geteuid() != 0, "run as a regular Linux user")
    os.umask(0o077)
    usb = identity(args.probe_zip)
    manifest = audit(args.rootfs)
    original = inspect(usb)
    print("MATCH: v7 spare, one unmounted ext4 partition, no recorded writes.")
    if args.backup_dir is None:
        print("Inventory only. No backup, flag change or filesystem check performed.")
        return
    backup(args.backup_dir, usb, original, manifest)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as exc:
        sys.exit(f"STOP: {exc}. No boot or repair. Keep any backup and logs private.")
