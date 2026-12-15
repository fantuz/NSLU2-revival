<!-- SPDX-License-Identifier: GPL-2.0-only -->
# Check the OpenWrt spare on Linux

Use this procedure **after powering down Unit A**. Keep the original Debian
media detached. Work on a trusted Debian or Ubuntu host. Keep the NSLU2 off.
These checks prepare evidence for [#12](https://github.com/fantuz/NSLU2-revival/issues/12).
They never start OpenWrt, clear a read-only flag, mount a filesystem or repair it.
Do not repeat the original USB formatting instructions.

## 1. Prepare with the spare detached

Use a recent Linux host with Python 3, curl, sudo, GNU coreutils, util-linux,
e2fsprogs and a kernel exposing disk sequence numbers in sysfs. The download
example uses an authenticated GitHub CLI with read access to Actions. Run as
your regular user in the reviewed checkout containing both Python scripts.
Do not run Python as root. Use a private host filesystem supporting files
over 8 GB, outside the repository and any synced folder. Allow at least
9 GiB free for one run.

```sh
cd "$HOME/NSLU2-revival"
df -h "$HOME"
lsblk -o NAME,PATH,SIZE,TRAN,TYPE,FSTYPE,LABEL,PTTYPE,RO,MOUNTPOINTS
```

The original ZIP from the [v7 pin](../tests/combined-usb-power-control-hardware-plan.md)
binds the media identity to the reviewed build. A ZIP re-created from extracted
files will fail. If you already have the pinned files, set `ZIP` and `ROOTFS` to
their absolute paths instead of downloading them. Keep those variables in the
same shell for all steps.

```sh
umask 077
WORK=$(mktemp -d "$HOME/nslu2-inputs.XXXXXXXX")
ZIP="$WORK/v7.zip"
ROOTFS="$WORK/rootfs.tar.gz"
(
  set -eu
  test -d "$WORK"
  gh api repos/fantuz/NSLU2-revival/actions/artifacts/16818699037/zip > "$ZIP"
  curl -fsSL --retry 3 --proto '=https' \
    https://dflund.se/~triad/krad/linksys-nslu2/openwrt-ixp4xx-generic-linksys_nslu2-rootfs.tar.gz \
    -o "$ROOTFS"
)
```

Stop if retrieval fails or an artifact expires. Use the original verified
ZIP or review a replacement pin. Never substitute the latest build by name.

```sh
(
  set -eu
  echo "e6e505c3989338ed2e3baef20ffe1d01871710d886159cf219bdc4ad169859bb  $ZIP" | sha256sum -c -
  python3 scripts/nslu2_root_audit.py "$ROOTFS"
)
```

Expect a verified ZIP and **102 files, 6 links and 4 mount directories**.
The archive audit checks the 24 diagnostic files, boot programs, big-endian
ARM interpreter and recursive shared-library dependencies, 48 module version
strings for 6.12.33, built-in driver metadata, NPE-B, startup links and the
NSLU2 DHCP rule. No guest program runs. Runtime module loading, dynamic
plugins, the actual MAC, DHCP, management access and PID 1 still need a
separate hardware trial.

## 2. Inventory only

Disable desktop automount **before insertion** or use a host without an
automounter. If uncertain, leave the key detached. Attach only the approved
spare. Wait for discovery to finish. No command accepts a device name from
the operator.

```sh
udevadm settle
lsblk -o NAME,PATH,SIZE,TRAN,TYPE,FSTYPE,LABEL,PTTYPE,RO,MOUNTPOINTS
python3 scripts/usb_preflight.py --probe-zip "$ZIP" --rootfs "$ROOTFS"
```

Require `MATCH` and `Inventory only`. This step needs no sudo. It verifies
the ZIP, its source kernel record, USB serial, label, UUID, by-id links,
plain DOS partition table, 8,002,732,032-byte capacity, sector sizes and one
partition starting at sector 2048. It rejects active mounts, holders, writes
and ambiguous USB disks. If it stops, preserve the output privately. Do not
change the expected identity, force unmount a busy device or try another key.

## 3. Create and verify the private rollback copy

Review the two scripts before authorizing this step. Use the same terminal,
keep the bench idle and leave the device connected throughout both full reads.
Only proceed after the inventory matches. `--backup-dir` explicitly enables
host read-only flags, imaging and the filesystem checks.

```sh
python3 scripts/usb_preflight.py --probe-zip "$ZIP" --rootfs "$ROOTFS" \
  --backup-dir "$HOME"
```

The program prompts through sudo for selected host utilities. It sets the
whole disk and partition read-only, verifies both sysfs flags and checks
direct filesystem signatures. It writes a new 0600 image in a new private
directory on the host. It compares byte count and SHA-256 with a second
read of the disk, then checks `dumpe2fs -h`, `e2fsck -fn` and the selected
files, executable bits and links via read-only `debugfs`. It checks disk
sequence, identity, mount state, flags and counters again. The source is
never mounted. No loop device is required.

- **PASS** requires `HOST PREFLIGHT PASS` and `report.json` with status
  `PASS`. Keep that directory private. It includes `disk.img`, the private
  image digest and UUID, superblock and filesystem-check output, and the
  reference file manifest. The image covers the whole disk including the MBR.
- **STOP** means no handoff. An interrupted `disk.img.partial` is unverified.
  A verified `disk.img` survives a later filesystem failure. Keep it and
  the incomplete report. Never replay a journal or repair the spare in this
  procedure. Any recovery experiment belongs on a separate copy.
- After completion, confirm the disk and partition still have no mountpoints,
  then use normal safe removal. Read-only flags may disappear on reconnection.
  Share only the PASS or STOP line with identifiers and paths redacted.

This procedure records present media health. It cannot reconstruct a missing
pre-test hash. A pass leaves the [handoff](openwrt-switchroot-handoff.md)
and [network evidence](../tests/unit-a-v7-2026-12-15.md) gates open.

## Repeat the offline tests

With `ROOTFS` set as above, run on Linux with e2fsprogs installed.

```sh
export NSLU2_ROOTFS="$ROOTFS"
python3 -m unittest discover -s tests -p 'test_root_audit.py' -v
python3 -m unittest discover -s tests -p 'test_usb_preflight.py' -v
```

The tests use simulated device data and temporary ext4 image files only.
They need neither sudo nor a physical key.
