<!-- SPDX-License-Identifier: GPL-2.0-only -->
# Preserve the single Cruzer before the first OpenWrt USB boot

**Scope** · Unit A, the existing 8 GB SanDisk Cruzer Blade, and the pinned
[v7 diagnostic](../tests/combined-usb-power-control-hardware-plan.md). The
[read-only board test](../tests/unit-a-v7-2026-12-15.md) passed on the port
nearest the power jack. Use the same partition and filesystem throughout.
Keep the original Debian media and all other USB storage detached. No second
key is needed. Leave the NSLU2 powered off for this procedure.
The [two-key transfer plan](../tests/dual-usb-copy-plan.md) is a separate
experiment after backup verification.

The goal is to save the current disk on the Linux host, verify it with the
Cruzer disconnected and identify any first-boot state already on the key.
**Do not format, re-extract the rootfs, repair ext4 or change UUIDs.** A good
backup preserves the current state, including any problems. It does not
reconstruct a pre-test hash or prove that the board can boot from USB.

| Stage | Cruzer | Operator checkpoint |
| --- | --- | --- |
| 1 · Inputs | Detached | `INPUTS PASS` |
| 2 · Inventory | Connected to Linux, unmounted | `MATCH` and `Inventory only` |
| 3 · Backup and inspection | Remains on Linux, protected read-only | `BACKUP VERIFIED` then `HOST PREFLIGHT PASS` |
| 4 · Recheck saved copy | Safely removed | `OFFLINE COPY PASS` |
| 5 · Further hardware work | Remains detached | Separate USB-free RAM session and review |

Stop at any error or missing checkpoint. Keep the private directory, logs,
UUID, serial, hashes of private images and authentication data off GitHub.

## 1. Prepare inputs with no USB attached

Use a regular account on a recent Debian or Ubuntu host with Python 3, sudo,
GNU coreutils, util-linux, udev, e2fsprogs and Linux disk sequence numbers
in sysfs. Use the reviewed checkout with all three scripts together.
Plan for **9 GiB free** on a local, private filesystem supporting a single
8,002,732,032-byte file, outside Git and any synced directory. The example
uses your home directory. Do not run Python as root.

```sh
cd "$HOME/NSLU2-revival"
df -h "$HOME"
lsblk -o NAME,PATH,SIZE,TRAN,TYPE,FSTYPE,LABEL,PTTYPE,RO,MOUNTPOINTS
python3 scripts/usb_preflight.py --check-inputs
```

This mode uses local files only, requires no sudo and does not inspect the
USB bus. The helper searches the previous TFTP trial directories
`~/nslu2-v7-49415778599.*/probe.zip`, matching downloads in `~/Downloads`,
and the published root archive in `out/mini-os/openwrt-2025/rootfs.tar.gz`
or `~/Downloads`. It selects by SHA-256. Use the original ZIP from
[run 49415778599, artifact 16818699037](https://github.com/fantuz/NSLU2-revival/actions/runs/49415778599/artifacts/16818699037).
A repacked ZIP or a different run has a different digest.

**If inputs are missing**, use an authenticated GitHub CLI with Actions read
access and curl. If the original files are elsewhere, set `ZIP` and `ROOTFS`
to those absolute paths and skip the download. Keep this terminal open.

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

Stop if retrieval fails. If the artifact expires, use the verified original
ZIP or review a replacement pin. With explicit paths, use this check and
include both path options on every command below.

```sh
(
  set -eu
  echo "e6e505c3989338ed2e3baef20ffe1d01871710d886159cf219bdc4ad169859bb  $ZIP" | sha256sum -c -
  python3 scripts/usb_preflight.py --probe-zip "$ZIP" --rootfs "$ROOTFS" --check-inputs
)
```

Expect **132 files, 30 links and four mount directories** for the pinned
archive. The audit checks the original 24 files, big-endian ARM interpreter
and recursive shared libraries, 48 kernel module version strings for 6.12.33,
built-in driver metadata, NPE-B, startup scripts and the NSLU2 DHCP rule.
It also records the contents of six startup directories. No guest code runs.

## 2. Inventory the unmounted Cruzer

Disable desktop automount **before insertion** or use a host without an
automounter. If uncertain, keep the key detached. Attach only the tested
Cruzer to Linux. Wait for discovery. Never guess a device name.

```sh
udevadm settle
lsblk -o NAME,PATH,SIZE,TRAN,TYPE,FSTYPE,LABEL,PTTYPE,RO,MOUNTPOINTS
python3 scripts/usb_preflight.py
```

No arguments means inventory only. Expect `MATCH` and `Inventory only`.
Both mountpoint columns must be empty for the key. The helper matches the
v7 serial, label and UUID, one stable USB by-id pair, removable disk,
plain DOS partition table, capacity, 512-byte sectors and one ext4 partition
starting at sector 2048. It rejects additional USB disks, active mounts,
holders, writes and ambiguous identity. A changed device name since the last
session is fine. A mismatch requires investigation. Never edit the expected
identity to get past the check or forcibly detach a busy disk.

## 3. Save the whole disk and verify the filesystem

Review the scripts first. Run once after inventory passes, leaving all
connections unchanged. The explicit backup option is the only mode that
uses sudo. It sets both **host block devices read-only**, verifies both flags
in sysfs and probes signatures before copying. There is no mount, write to
the key, repair or command to clear read-only protection.

```sh
python3 scripts/usb_preflight.py --backup-dir "$HOME"
```

The program creates a new private directory and a mode 0600 file. It reads
the entire disk including the MBR, syncs the copy and compares its SHA-256
with a second, full-length direct disk read. The second pass uses GNU dd
with `iflag=direct` to bypass the Linux data cache. If direct I/O fails, stop.
This comparison cannot certify the health or remaining life of the flash.

After `BACKUP VERIFIED`, the host inspects the superblock, runs
`e2fsck -fn` on the unmounted partition, then uses read-only `debugfs` to
check the manifest, executable bits and link targets. It compares directory
contents for configuration, Dropbear, init links, UCI defaults, preinit
scripts and temporary files. It rejects generated board or network settings,
unexpected startup files, SSH keys and restore archives. This comparison covers
selected boot files. Unrelated files are outside its scope.

- **STOP** leaves the report incomplete. An interrupted `disk.img.partial`
  is unverified. A verified `disk.img` survives a later filesystem failure.
  Keep both evidence and media intact. Investigate on a private copy.
- **HOST PREFLIGHT PASS** requires no mount, zero recorded writes on disk
  and partition, both read-only flags, unchanged identity and a clean ext4
  result. Save the exact private directory printed for this run. It holds
  `disk.img`, `superblock.txt`, `e2fsck.txt`, `root-manifest.json` and
  `report.json`.

Recheck `lsblk` and confirm both mountpoints remain empty and both RO flags
are 1. Use normal safe removal. Protection may disappear on reconnection.

## 4. Verify the saved copy with the key disconnected

Use the printed `--verify-backup` path from this run. This check opens
regular files only. It needs no sudo, mount or loop device.

```sh
read -r -p 'Paste the private run directory without quotes > ' saved
python3 scripts/usb_preflight.py --verify-backup "${saved:?missing backup directory}"
```

Require `OFFLINE COPY PASS`. The helper rehashes the image and compares
the partition table and ext4 superblock in the saved bytes against the
approved layout, UUID, label and host evidence. It checks that the report is
complete and the manifest and inspection logs still match. Older reports
without the new schema lack these checks. Preserve any old copy and use a
new run for this gate.

A local report assumes trusted storage. It cannot authenticate a replaced
image and report, prove a restore, or describe subsequent changes to a key.
No restore command is provided. Keep the private copy off the test key.

## 5. Record the result and hold the writable boot

Use the [single-Cruzer result sheet](../tests/single-cruzer-result-template.md).
Only share the stage outcomes and any redacted failure. Keep the board off
until ready for the [USB-free v7 session](../tests/combined-usb-power-control-hardware-plan.md).
Capture the missing transfer evidence and login outcomes with the USB-free
reboot check. There is no need to repeat the disk campaign in that boot.

The [guarded OpenWrt handoff](openwrt-switchroot-handoff.md) remains a
separate review. The archive configures a DHCP client, but includes startup
links for dnsmasq, odhcpd, firewall and Dropbear. An enabled link does not
prove a live DHCP server. The baseline has no provisioned SSH key. Before
a writable boot, prepare authenticated access, an isolated test network
and a way to shut down OpenWrt itself. Keep the home LAN separate until
runtime behavior is confirmed. An offline pass does not authorize a boot.

## Repeat the offline tests

From the checkout with `ROOTFS` pointing to the published archive, run on
Linux with e2fsprogs installed. The tests use ordinary temporary files, fake
device data and disposable ext4 filesystems. No sudo or physical key is needed.

```sh
export NSLU2_ROOTFS="$ROOTFS"
python3 -m unittest discover -s tests -p 'test_root_audit.py' -v
python3 -m unittest discover -s tests -p 'test_usb_preflight.py' -v
python3 -m unittest discover -s tests -p 'test_cruzer_image.py' -v
python3 -m unittest discover -s tests -p 'test_dual_usb.py' -v
```
