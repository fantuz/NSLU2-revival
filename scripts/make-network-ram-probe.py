#!/usr/bin/env python3
"""Build a factory-MAC-first, no-USB NSLU2 RAM network probe from verified inputs.

The output is deliberately not a flash image.  It is a raw zImage with a
patched appended DTB plus a separate uncompressed newc initramfs.  The build
checks conservative address bounds before producing either boot candidate.
"""

import argparse
import hashlib
import io
import lzma
import os
from pathlib import Path
import stat
import struct
import subprocess
import tarfile
import tempfile


KERNEL_SHA256 = "a4dde8bab2dec277bdc8717b0576f7a9a033d079dd7f7443117a18a805e5e0d9"
KERNEL_SIZE = 3_141_155
KERNEL_BASE = 0x01000000
INITRAMFS_BASE = 0x01D00000
REDBOOT_FREE_END = 0x01FF3000
XZ_MAGIC = b"\xfd7zXZ\x00"
FDT_MAGIC = b"\xd0\x0d\xfe\xed"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pad4(stream):
    stream.write(b"\0" * (-stream.tell() % 4))


def write_newc_entry(stream, inode, name, mode, uid, gid, mtime, data,
                     rdevmajor=0, rdevminor=0):
    name_bytes = name.encode("utf-8") + b"\0"
    fields = (inode, mode, uid, gid, 1, mtime, len(data), 0, 0,
              rdevmajor, rdevminor, len(name_bytes), 0)
    header = b"070701" + b"".join(f"{value:08x}".encode("ascii") for value in fields)
    assert len(header) == 110
    stream.write(header)
    stream.write(name_bytes)
    pad4(stream)
    stream.write(data)
    pad4(stream)


def make_initramfs(archive_path):
    entries = {}
    with tarfile.open(archive_path, "r:gz") as archive:
        for item in archive:
            name = item.name.removeprefix("./").rstrip("/")
            if not name or name == ".":
                continue
            if item.isdir():
                mode, data = stat.S_IFDIR | item.mode, b""
                major = minor = 0
            elif item.isfile() or item.islnk():
                source = archive.extractfile(item)
                if source is None:
                    raise ValueError(f"Cannot read {item.name}")
                mode, data = stat.S_IFREG | item.mode, source.read()
                major = minor = 0
            elif item.issym():
                mode, data = stat.S_IFLNK | item.mode, item.linkname.encode("utf-8")
                major = minor = 0
            elif item.ischr():
                mode, data = stat.S_IFCHR | item.mode, b""
                major, minor = item.devmajor, item.devminor
            else:
                raise ValueError(f"Unsupported tar member {item.name}: {item.type!r}")
            entries[name] = (mode, item.uid, item.gid, 0, data, major, minor)

    if "sbin/init" not in entries or not stat.S_ISREG(entries["sbin/init"][0]):
        raise ValueError("The mini rootfs has no regular /sbin/init")
    if "bin/sh" not in entries or not stat.S_ISLNK(entries["bin/sh"][0]):
        raise ValueError("The mini rootfs has no BusyBox /bin/sh symlink")
    if "dev/console" not in entries or not stat.S_ISCHR(entries["dev/console"][0]):
        raise ValueError("The mini rootfs has no /dev/console device")
    if entries["dev/console"][5:] != (5, 1):
        raise ValueError("Wrong /dev/console major/minor")
    for path in ("lib/firmware/NPE-B", "etc/udhcpc.script", "sbin/ram-login",
                 "sbin/read-factory-mac", "sbin/wait-crng"):
        if path not in entries or not stat.S_ISREG(entries[path][0]) or not entries[path][4]:
            raise ValueError(f"Network rootfs missing nonempty regular {path}")
    for path in ("sbin/init", "etc/udhcpc.script", "sbin/ram-login",
                 "sbin/read-factory-mac", "sbin/wait-crng"):
        if not entries[path][0] & stat.S_IXUSR:
            raise ValueError(f"Network rootfs helper is not executable: {path}")
    if "dev/ptmx" not in entries or not stat.S_ISLNK(entries["dev/ptmx"][0]):
        raise ValueError("Network rootfs missing /dev/ptmx symlink")
    if entries["dev/ptmx"][4] != b"pts/ptmx":
        raise ValueError("Wrong /dev/ptmx symlink target")
    if "dev/pts" not in entries or not stat.S_ISDIR(entries["dev/pts"][0]):
        raise ValueError("Network rootfs missing /dev/pts")
    entries["init"] = entries["sbin/init"]

    stream = io.BytesIO()
    for inode, (name, values) in enumerate(sorted(entries.items()), start=1):
        write_newc_entry(stream, inode, name, *values)
    write_newc_entry(stream, len(entries) + 1, "TRAILER!!!", 0, 0, 0, 0, b"")
    result = stream.getvalue()
    if len(result) >= 0x00100000:
        raise ValueError("Initramfs exceeds 1 MiB reserved RAM window")
    return result


def find_appended_dtb(raw):
    candidates = []
    start = 0
    while True:
        pos = raw.find(FDT_MAGIC, start)
        if pos < 0:
            break
        if pos + 8 <= len(raw):
            total = struct.unpack_from(">I", raw, pos + 4)[0]
            if 64 <= total <= 131072 and pos + total == len(raw):
                candidates.append((pos, total))
        start = pos + 1
    if len(candidates) != 1:
        raise ValueError(f"Expected one appended DTB ending at EOF; found {candidates}")
    return candidates[0]


def measure_decompressed_kernel(raw):
    candidates = []
    start = 0
    while True:
        pos = raw.find(XZ_MAGIC, start)
        if pos < 0:
            break
        try:
            dec = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
            image = dec.decompress(raw[pos:])
            if dec.eof and len(image) > 1_000_000:
                candidates.append((pos, len(image), len(raw) - len(dec.unused_data)))
        except lzma.LZMAError:
            pass
        start = pos + 1
    if len(candidates) != 1:
        raise ValueError(f"Expected one XZ-compressed kernel image; found {candidates}")
    return candidates[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel", type=Path, required=True)
    parser.add_argument("--mini-rootfs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    raw = args.kernel.read_bytes()
    rootfs = args.mini_rootfs.read_bytes()
    if len(raw) != KERNEL_SIZE or digest(raw) != KERNEL_SHA256:
        raise ValueError("Kernel does not match the published extracted 2025 image")
    if not rootfs:
        raise ValueError("Network rootfs archive is empty")

    cpio = make_initramfs(args.mini_rootfs)
    initramfs_end = INITRAMFS_BASE + len(cpio)
    if not (INITRAMFS_BASE >= KERNEL_BASE + 0x00400000 and
            initramfs_end < INITRAMFS_BASE + 0x00100000 and
            initramfs_end < REDBOOT_FREE_END):
        raise ValueError("RAM load windows overlap or exceed RedBoot free RAM")

    dtb_offset, dtb_size = find_appended_dtb(raw)
    xz_offset, uncompressed_size, xz_end = measure_decompressed_kernel(raw[:dtb_offset])
    # On this zero-based 32 MiB board AUTO_ZRELADDR uses 0x00008000.
    # Leave 2 MiB beyond the measured Image for bss/early boot use, and keep
    # that bound strictly below the zImage loaded at 0x01000000.
    if 0x00008000 + uncompressed_size + 0x00200000 >= KERNEL_BASE:
        raise ValueError("Decompressed kernel plus 2 MiB guard overlaps zImage load")

    args.out.mkdir(parents=True, exist_ok=True)
    cpio_path = args.out / "nslu2-network-initramfs.cpio"
    kernel_path = args.out / "nslu2-network-kernel.bin"
    cpio_path.write_bytes(cpio)

    with tempfile.TemporaryDirectory() as tmp:
        dtb_path = Path(tmp) / "nslu2.dtb"
        dtb_path.write_bytes(raw[dtb_offset:])
        for property_name, value in (("linux,initrd-start", INITRAMFS_BASE),
                                     ("linux,initrd-end", initramfs_end)):
            subprocess.run(["fdtput", "-t", "x", str(dtb_path), "/chosen",
                            property_name, f"0x{value:08x}"], check=True)
            observed = subprocess.check_output(["fdtget", "-t", "x", str(dtb_path),
                                                "/chosen", property_name], text=True).strip()
            if int(observed, 16) != value:
                raise ValueError(f"DTB property {property_name} verification failed")
        patched = raw[:dtb_offset] + dtb_path.read_bytes()
    patched_dtb_offset, _ = find_appended_dtb(patched)
    if patched_dtb_offset != dtb_offset or len(patched) >= 0x00400000:
        raise ValueError("Patched kernel exceeded the 4 MiB load window")
    kernel_path.write_bytes(patched)

    manifest = "\n".join([
        "RAM-only experimental NSLU2 initramfs probe; never flash these files.",
        "Serial markers: NSLU2_NET_INIT, NSLU2_NET_FACTORY_MAC_APPLIED, NSLU2_NET_DHCP_OK or NSLU2_NET_STATIC_FALLBACK, NSLU2_NET_CRNG_READY, NSLU2_NET_LISTENING",
        f"Source kernel: {args.kernel} ({len(raw)} bytes, sha256 {digest(raw)})",
        f"Source network rootfs built in this CI job: {args.mini_rootfs} (sha256 {digest(rootfs)})",
        f"XZ stream: offset {xz_offset:#x}, end {xz_end:#x}, decompressed Image {uncompressed_size} bytes",
        f"Appended DTB: offset {dtb_offset:#x}, size {dtb_size} bytes",
        f"CPIO load: {INITRAMFS_BASE:#010x}-{initramfs_end - 1:#010x} ({len(cpio)} bytes)",
        f"Kernel load: {KERNEL_BASE:#010x}-{KERNEL_BASE + len(patched) - 1:#010x} ({len(patched)} bytes)",
        f"{cpio_path.name}: sha256 {digest(cpio)}",
        f"{kernel_path.name}: sha256 {digest(patched)}",
        "Load CPIO first, kernel last; use exec 0x01000000 after checksum verification. This rebuilt network image requires a hardware trial.",
    ]) + "\n"
    (args.out / "manifest.txt").write_text(manifest)
    print(manifest, end="")


if __name__ == "__main__":
    main()

