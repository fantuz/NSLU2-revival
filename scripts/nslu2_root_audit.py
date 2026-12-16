#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Inspect the pinned NSLU2 archive as data. No extraction or target execution."""

import argparse
import hashlib
import io
import json
import re
import struct
import tarfile
from pathlib import Path, PurePosixPath

ROOT_SHA256 = "f442b9d7e7f93c39aa7ad57812ce0f42f43d81f08742f3fd4820be4c5b0eda97"
LOADER = "/lib/ld-musl-armeb.so.1"
MODULE_DIR = "/lib/modules/6.12.33"
MOUNTS = ["/dev", "/proc", "/sys", "/tmp"]
# The 24 diagnostics files plus the startup scripts and tools they depend on.
PROGRAMS = """
/bin/busybox /bin/ubus /sbin/init /sbin/procd /sbin/ubusd /sbin/netifd
/sbin/uci /sbin/kmodloader /sbin/mount_root /bin/sh /sbin/udhcpc
""".split()
SCRIPTS = """
/etc/preinit /etc/init.d/boot /etc/init.d/network /bin/config_generate
/bin/board_detect /etc/rc.common
""".split()
BASE = """
/etc/inittab /lib/functions.sh /lib/functions/preinit.sh /lib/functions/system.sh
/lib/functions/uci-defaults.sh /lib/preinit/99_10_run_init /lib/netifd/proto/dhcp.sh
/lib/netifd/dhcp.script /etc/apk/arch /lib/apk/db/installed /lib/firmware/NPE-B
/etc/openwrt_release /lib/modules/6.12.33/modules.builtin /lib/libc.so /etc/board.d/02_network
""".split()
START_LINKS = {
    LOADER: "libc.so",
    "/etc/rc.d/S10boot": "../init.d/boot",
    "/etc/rc.d/S20network": "../init.d/network",
}
# Directory contents that can enable services, override defaults or carry
# credentials into first boot. Pin names and file/link contents from the tar.
FIRST_BOOT_DIRS = ("/etc/config", "/etc/dropbear", "/etc/rc.d",
                   "/etc/uci-defaults", "/lib/preinit", "/tmp")
ABSENT = ("/sysupgrade.tgz", "/tmp/sysupgrade.tar", "/etc/board.json",
          "/etc/config/network", "/etc/config/system")
RUNTIME_LINKS = {
    "/etc/TZ": "/tmp/TZ",
    "/etc/localtime": "/tmp/localtime",
    "/etc/mtab": "/proc/mounts",
    "/etc/ppp/resolv.conf": "/tmp/resolv.conf.ppp",
    "/etc/resolv.conf": "/tmp/resolv.conf",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def index_archive(tar):
    entries = {}
    for member in tar:
        path = PurePosixPath(member.name)
        require(not path.is_absolute() and ".." not in path.parts, f"unsafe path {path}")
        name = str(PurePosixPath("/") / path)
        require(name not in entries, f"duplicate path {name}")
        require(name != "/" or member.isdir(), "bad root entry")
        require(member.isfile() or member.isdir() or member.issym(), f"special file {name}")
        entries[name] = member

    # The pinned archive stores every directory explicitly. Forbid writing
    # through a symlink parent, including one introduced later in the tar.
    for name in entries:
        parent = str(PurePosixPath(name).parent)
        require(parent == "/" or (parent in entries and entries[parent].isdir()),
                f"invalid parent of {name}")
    return entries


def resolve(entries, name, links):
    """Follow links inside the guest namespace. No host filesystem lookups."""
    seen = set()
    while name in entries and entries[name].issym():
        require(name not in seen, f"link cycle at {name}")
        seen.add(name)
        target = entries[name].linkname
        require(target, f"empty link {name}")
        links[name] = target
        parts = [] if target.startswith("/") else name.split("/")[1:-1]
        for item in target.split("/"):
            if parts:
                directory = "/" + "/".join(parts)
                require(directory in entries and entries[directory].isdir(),
                        f"invalid intermediate directory {directory}")
            if item == "..":
                require(parts, f"link escapes root at {name}")
                parts.pop()
            elif item not in ("", "."):
                parts.append(item)
        name = "/" + "/".join(parts)
    require(name in entries, f"missing {name}")
    return name


def arm_header(data):
    require(len(data) >= 52 and data[:7] == b"\x7fELF\x01\x02\x01"
            and data[18:20] == b"\x00\x28", "expected big-endian ELF32 ARM")


def elf_deps(data):
    """Read PT_DYNAMIC from a stripped ELF32 image without sections or ldd."""
    arm_header(data)
    offset, = struct.unpack_from(">I", data, 28)
    stride, count = struct.unpack_from(">HH", data, 42)
    require(stride == 32 and offset + count * stride <= len(data), "bad program table")
    loads, needed, tags = [], [], {}
    interpreter = None
    for pos in range(offset, offset + count * stride, stride):
        kind, start, addr, _, size = struct.unpack_from(">5I", data, pos)
        require(start + size <= len(data), "truncated segment")
        if kind == 1:  # PT_LOAD
            loads.append((addr, start, size))
        elif kind == 3:  # PT_INTERP
            require(data[start:start + size] == LOADER.encode() + b"\0", "wrong interpreter")
            interpreter = LOADER
        elif kind == 2:  # PT_DYNAMIC
            require(size % 8 == 0, "unaligned dynamic table")
            for tag, value in struct.iter_unpack(">II", data[start:start + size]):
                if tag == 0:
                    break
                if tag == 1:  # DT_NEEDED
                    needed.append(value)
                require(tag not in (15, 29), "unexpected RPATH/RUNPATH")
                tags[tag] = value
            else:
                raise ValueError("unterminated dynamic table")
    if not needed:
        return interpreter, []
    require(5 in tags and 10 in tags, "missing DT_STRTAB/DT_STRSZ")
    for addr, start, size in loads:
        delta = tags[5] - addr
        if 0 <= delta and delta + tags[10] <= size:
            strings = data[start + delta:start + delta + tags[10]]
            break
    else:
        raise ValueError("unmapped DT_STRTAB")
    names = []
    for index in needed:
        name, sep, _ = strings[index:].partition(b"\0")
        require(sep and re.fullmatch(rb"[\w+.-]+\.so(?:\.[\w.-]+)?", name), "bad DT_NEEDED")
        names.append(name.decode("ascii"))
    return interpreter, names


def inspect(tar):
    entries = index_archive(tar)
    for path in MOUNTS:
        require(path in entries and entries[path].isdir(), f"missing directory {path}")
    for path, member in entries.items():
        if member.issym() and member.linkname != RUNTIME_LINKS.get(path):
            resolve(entries, path, {})
    for path, target in START_LINKS.items():
        require(path in entries and entries[path].issym() and entries[path].linkname == target,
                f"wrong symlink {path}")

    files, links, executables = {}, {}, set()

    def read(path, executable=False):
        real = resolve(entries, path, links)
        member = entries[real]
        require(member.isfile() and member.size, f"missing regular file {real}")
        if executable:
            require(member.mode & 0o111, f"not executable {real}")
            executables.add(real)
        data = tar.extractfile(member).read()
        files[real] = hashlib.sha256(data).hexdigest()
        return data

    for path in BASE:
        read(path)
    for path in SCRIPTS + list(START_LINKS):
        read(path, executable=True)
    for path in ABSENT:
        require(path not in entries, f"unexpected first-boot state at {path}")
    read("/etc/shadow")
    listings = {}
    for directory in FIRST_BOOT_DIRS:
        require(directory in entries and entries[directory].isdir(),
                f"missing startup directory {directory}")
        names = sorted(p.rsplit("/", 1)[1] for p in entries if p.rsplit("/", 1)[0] == directory)
        if directory in ("/etc/dropbear", "/tmp"):
            require(not names, f"expected empty {directory}")
        listings[directory] = names
        for name in names:
            read(f"{directory}/{name}", executable=directory == "/etc/rc.d")

    for path in entries:
        if path.startswith("/lib/modules/"):
            require(path == MODULE_DIR or path.startswith(MODULE_DIR + "/"), f"wrong kernel {path}")
            if path.endswith(".ko"):
                data = read(path)
                arm_header(data)
                require(b"vermagic=6.12.33 mod_unload ARMv5 p2v8 \0" in data,
                        f"wrong vermagic {path}")
    builtins = read(MODULE_DIR + "/modules.builtin").decode().splitlines()
    for driver in ("sd_mod", "scsi_mod", "ext4", "usb-storage", "ehci-pci",
                   "ixp4xx_eth", "ixp4xx-npe", "ixp4xx-qmgr"):
        require(driver + ".ko" in builtins, f"missing built-in driver {driver}")
    require(read("/etc/apk/arch").strip() == b"armeb_xscale", "wrong architecture")
    require(len(read("/lib/firmware/NPE-B")) == 15664, "wrong firmware size")
    board = read("/etc/board.d/02_network").replace(b"\\\n", b"")
    require(re.search(rb'\|linksys,nslu2\|[^);]+\)\s*ucidef_set_interface_lan "eth0" "dhcp"\s*;;',
                      board), "missing NSLU2 DHCP rule")

    pending = list(PROGRAMS) + [LOADER]
    visited = set()
    while pending:
        path = pending.pop()
        real = resolve(entries, path, links)
        if real in visited:
            continue
        visited.add(real)
        interpreter, libraries = elf_deps(read(path, path in PROGRAMS))
        if path in PROGRAMS:
            require(interpreter == LOADER, f"missing interpreter {path}")
        for soname in libraries:
            for directory in ("/lib/", "/usr/local/lib/", "/usr/lib/"):
                if directory + soname in entries:
                    pending.append(directory + soname)
                    break
            else:
                raise ValueError(f"{path} needs {soname}")
    return dict(files=files, links=links, directories=MOUNTS,
                executables=sorted(executables), archive_sha256=ROOT_SHA256,
                listings=listings, absent=list(ABSENT))


def audit(archive):
    archive = Path(archive)
    require(archive.is_file() and archive.stat().st_size <= 16 * 1024 * 1024,
            "expected a regular archive no larger than 16 MiB")
    compressed = archive.read_bytes()
    require(hashlib.sha256(compressed).hexdigest() == ROOT_SHA256, "archive SHA-256 mismatch")
    with tarfile.open(fileobj=io.BytesIO(compressed), mode="r:gz") as tar:
        return inspect(tar)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    try:
        manifest = audit(args.archive)
        if args.manifest:
            with args.manifest.open("x", encoding="utf-8") as out:
                json.dump(manifest, out, indent=2, sort_keys=True)
                out.write("\n")
    except (OSError, ValueError, tarfile.TarError) as exc:
        parser.exit(1, f"Archive check failed: {exc}\n")
    print(f"Archive verified: {len(manifest['files'])} files, {len(manifest['links'])} links, "
          f"{len(manifest['directories'])} mount directories")


if __name__ == "__main__":
    main()
