# SPDX-License-Identifier: GPL-2.0-only
"""CI fixture only. Copy known bytes between private, disposable loop mounts."""

import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tarfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from nslu2_root_audit import audit, require


SIZES = {
    "bin/busybox": 426001, "bin/ubus": 12300, "lib/libc.so": 565952,
    "sbin/init": 12492, "sbin/netifd": 194524, "sbin/procd": 83856,
    "etc/openwrt_release": 234,
}
TOTAL = sum(SIZES.values())
RUNS = ("transfer-a", "transfer-b")
CHUNK = 64 * 1024


def expected(archive):
    files = audit(archive)["files"]
    hashes = {name: files["/" + name] for name in SIZES}
    lines = [f"{digest}  {name}" for name, digest in hashes.items()]
    manifest = Path(__file__).with_name("nslu2-usb-copy-v1.sha256")
    require(manifest.read_text(encoding="ascii").splitlines() == lines,
            "copy manifest differs from the pinned root archive")
    return hashes


def stream(source, name, digest, output=None):
    sha = hashlib.sha256()
    size = 0
    while data := source.read(CHUNK):
        size += len(data)
        require(size <= SIZES[name], f"oversize file {name}")
        sha.update(data)
        if output is not None:
            require(output.write(data) == len(data), "short write")
    require(size == SIZES[name] and sha.hexdigest() == digest, f"bad content {name}")


def seed(archive, folder, hashes):
    require(not any(folder.iterdir()), "nonempty seed directory")
    with tarfile.open(archive, "r:gz") as tar:
        for name, digest in hashes.items():
            member = tar.getmember("./" + name)
            require(member.isfile() and member.size == SIZES[name], "unexpected member")
            path = folder / name
            path.parent.mkdir(exist_ok=True)
            with tar.extractfile(member) as source, path.open("xb") as target:
                stream(source, name, digest, target)


def directory(path, device):
    info = path.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_dev == device,
            "missing, linked or foreign directory")


def visit(folder, hashes, guard, output=None):
    """All seven paths have exactly one parent below the root."""
    device = folder.stat().st_dev
    directory(folder, device)
    for name, digest in hashes.items():
        guard()
        path = folder / name
        directory(path.parent, device)
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                and info.st_dev == device, "linked or foreign file")
        with open(path, "rb", opener=no_follow) as source:
            require(os.path.samestat(info, os.fstat(source.fileno())), "file replaced")
            if output is None:
                stream(source, name, digest)
                continue
            target = output / name
            target.parent.mkdir(exist_ok=True)
            directory(target.parent, output.stat().st_dev)
            with open(target, "xb", opener=no_follow) as out:
                stream(source, name, digest, out)
                out.flush()
                os.fsync(out.fileno())


def no_follow(path, flags):
    # The Windows unit tests use temporary directories. The mounted job is Linux only.
    return os.open(path, flags | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0),
                   0o600)


def verify(scratch, hashes, guard):
    guard()
    device = scratch.stat().st_dev
    directory(scratch, device)
    require({p.name for p in scratch.iterdir()} == set(RUNS), "unexpected runs")
    for run in RUNS:
        folder = scratch / run
        directory(folder, device)
        visit(folder, hashes, guard)
        wanted = set(SIZES) | {name.split("/")[0] for name in SIZES}
        require({p.relative_to(folder).as_posix() for p in folder.rglob("*")} == wanted,
                "unexpected output tree")
    guard()


def transfer(source, dest, hashes, guard):
    guard()
    scratch = dest / "scratch"
    directory(scratch, dest.stat().st_dev)
    require(not any(scratch.iterdir()), "scratch already in use")
    require(shutil.disk_usage(scratch).free >= len(RUNS) * TOTAL + 1024 * 1024,
            "insufficient free space")
    visit(source, hashes, guard)
    for run in RUNS:
        guard()
        folder = scratch / run
        folder.mkdir(mode=0o700)
        visit(source, hashes, guard, folder)
        visit(folder, hashes, guard)
    verify(scratch, hashes, guard)


def mount_record(lines, path, dev, readonly):
    """Match the whole filesystem, including its superblock and live mount flags."""
    rows = [line.split() for line in lines]
    matches = [row for row in rows if row[4] == str(path)]
    require(len(matches) == 1, "missing or stacked mount")
    row, = matches
    require(row[2] == dev and row[3] == "/" and re.fullmatch(r"7:\d+", dev),
            "unexpected mount device or root")
    require(sum(r[2] == dev for r in rows) == 1
            and not any(r[4].startswith(str(path) + "/") for r in rows),
            "alias or nested mount")
    fs, node, options = row[row.index("-") + 1:]
    require(fs == "ext4" and node == "/dev/loop" + dev.split(":")[1],
            "expected an ext4 loop mount")
    flags = set(row[5].split(","))
    superflags = set(options.split(","))
    mode = "ro" if readonly else "rw"
    require({"nodev", "nosuid", "noexec", mode} <= flags and mode in superflags,
            "missing protection or wrong mount mode")
    if readonly:
        require(superflags.intersection({"noload", "norecovery"}), "journal replay allowed")
    return row[0], dev


def mount_guard(source, dest):
    def snapshot():
        lines = Path("/proc/self/mountinfo").read_text().splitlines()
        records = []
        for path, readonly in ((source, True), (dest, source is None)):
            if path is None:
                continue
            require(path.resolve(strict=True) == path, "aliased mountpoint")
            number = path.stat().st_dev
            dev = f"{os.major(number)}:{os.minor(number)}"
            records.append(mount_record(lines, path, dev, readonly))
        require(len(set(dev for _, dev in records)) == len(records), "same device")
        return records

    initial = snapshot()

    def check():
        require(snapshot() == initial, "mount changed during transfer")

    return check


def main(args):
    require(sys.platform == "linux" and os.geteuid() != 0
            and os.getenv("GITHUB_ACTIONS") == "true"
            and os.getenv("RUNNER_ENVIRONMENT") == "github-hosted", "hosted CI only")
    task, *paths = args
    labels = {"seed": ["seed"], "copy": ["source", "dest"], "check": ["dest"]}
    base = Path(paths[0]).parent
    require(re.fullmatch(r"/tmp/nslu2-copy\.[a-zA-Z0-9]{8}", str(base))
            and paths == [str(base / name) for name in labels[task]]
            and all(Path(p).resolve(strict=True) == Path(p) for p in paths),
            "only private fixture paths are accepted")
    archive = Path(os.environ["NSLU2_ROOTFS"])
    hashes = expected(archive)
    if task == "seed":
        seed(archive, base / "seed", hashes)
    elif task == "copy":
        source, dest = map(Path, paths)
        transfer(source, dest, hashes, mount_guard(source, dest))
    else:
        dest = base / "dest"
        verify(dest / "scratch", hashes, mount_guard(None, dest))
    print(f"fixture {task} passed ({len(hashes)} files, {TOTAL} bytes per set)")


if __name__ == "__main__":
    main(sys.argv[1:])
