# Read-only USB inspection hardware trial — 2026-12-10

**Status:** hardware-rejected and retired. The trial proved the new block
nodes, USB identity tools, RAM network console, and an ext4 mount path, but it
did **not** satisfy the write-free inspection or clean-unmount gates.

## Candidate under test

- GitHub Actions run: `48443479259`
- Artifact: `16353412047`, `nslu2-usb-inspection-ram-probe`
- Expected media serial: `4C530599950804111501`
- Expected label: `NSLU2ROOT`
- Stale expected UUID in this candidate:
  `edac1aaf-a8e5-4acc-b228-b92c93e40923`

This artifact is retired for hardware use. Its CI result remains useful as
offline build evidence only.

## RedBoot transfer and handoff

The first CPIO TFTP request timed out:

```text
Can't load 'nslu2-usb-inspection-initramfs.cpio': operation timed out
```

The immediate retry and the matching kernel load succeeded with the expected
ranges:

```text
Raw file loaded 0x01d00000-0x01d51abf, assumed entry at 0x01d00000
Raw file loaded 0x01000000-0x012fee66, assumed entry at 0x01000000
```

The operator then issued `exec 0x01000000`, and Linux 6.12.33 reached the
token-gated network shell. The transcript contains no intervening RedBoot
`cksum` commands. The ranges match the published manifest, but the RAM bytes
were not independently checksummed by RedBoot in this run, so the complete
transfer gate is not evidenced.

## Confirmed hardware behavior

The RAM image retained the accepted network path and opened an authenticated
BusyBox shell. The boot-local token is deliberately omitted from this record.

Linux enumerated the intended Cruzer as:

```text
major minor  #blocks  name
   8        0    7815168 sda
   8        1    7814144 sda1

brw-------    1    8,   1 /dev/sda1
brw-------    1    8,   0 /dev/sda
```

This proves the static `8:0` and `8:1` block nodes are usable. `blkid` returned:

```text
/dev/sda1: LABEL="NSLU2ROOT" UUID="832aa223-f21c-49bc-aa9a-d960e51333be" TYPE="ext4"
```

The label and filesystem type matched, but the physical filesystem UUID is
`832aa223-f21c-49bc-aa9a-d960e51333be`, not the stale value encoded in the
candidate. The guarded helper therefore failed closed as designed:

```text
NSLU2_USB_ENUM_OK
NSLU2_USB_INSPECTION_FAILED: filesystem UUID mismatch
```

No helper-controlled mount occurred.

## Manual mount and invalidated safety gate

After the helper refused the device, the operator manually ran:

```text
mount -t ext4 -o ro,noload /dev/sda1 /mnt/usb
```

The filesystem became readable and `/proc/mounts` reported:

```text
/dev/sda1 /mnt/usb ext4 ro,relatime,norecovery 0 0
```

Directory listings from the OpenWrt root were readable. This is useful
functional evidence, but the manual action bypassed the exact-media guard and
the helper's cleanup path. It is not a Gate 1 pass.

More importantly, the kernel log contained:

```text
EXT4-fs (sda1): orphan cleanup on readonly fs
EXT4-fs (sda1): mounted filesystem 832aa223-f21c-49bc-aa9a-d960e51333be ro without journal.
```

`ro,noload` prevents journal replay; the
[kernel ext4 documentation](https://www.kernel.org/doc/html/next/admin-guide/ext4.html)
recommends it for that purpose. It does not by itself make the underlying
block device read-only. In
[`ext4_orphan_cleanup()`](https://github.com/torvalds/linux/blob/v6.12/fs/ext4/orphan.c),
the kernel skips orphan cleanup when the block device is read-only, but for a
normal read-only mount on a writable block device it temporarily clears
`SB_RDONLY`, processes orphan inodes, and restores the flag. The observed
message therefore means filesystem metadata may have been changed even though
the final mount was reported `ro,norecovery`.

The operator's post-check correctly failed because the filesystem was still
mounted:

```text
/dev/sda1 /mnt/usb ext4 ro,relatime,norecovery 0 0
NSLU2_USB_POSTCHECK_FAILED
```

The transcript ends with the Telnet connection closing while `/mnt/usb` was
still present in `/proc/mounts`. It contains neither `umount /mnt/usb` nor
`NSLU2_USB_UNMOUNT_OK`, so a clean unmount is not evidenced.

## Required follow-up

1. Retire run `48443479259` artifact `16353412047` from hardware use.
2. Update the expected UUID to the hardware-observed value
   `832aa223-f21c-49bc-aa9a-d960e51333be`.
3. Add BusyBox `blockdev` and, before any mount, set both `/dev/sda` and
   `/dev/sda1` read-only at the block layer.
4. Require `blockdev --getro` to return `1` for both devices and emit a
   distinct `NSLU2_USB_BLOCK_RO_OK` marker before mounting.
5. Provide no `--setrw` path; leave the media block-read-only until power-off.
6. Retain the sole mount command `mount -t ext4 -o ro,noload /dev/sda1
   /mnt/usb`, required-file checks, cleanup trap, unmount marker, and final
   `/proc/mounts` absence check.
7. On the retest, execute and record both RedBoot `cksum` commands before
   `exec`.

The next hardware attempt must stop if block-layer read-only verification
fails. A successful retest must show the new block-read-only marker before the
mount marker and a proved clean unmount afterward.

