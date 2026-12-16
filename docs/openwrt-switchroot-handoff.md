# Guarded RAM-to-USB OpenWrt handoff

**Status: reviewed design only. This handoff is not implemented, built, or
authorized for NSLU2 hardware.** Continue to use only the pinned read-only
artifact and the [combined USB and power-control validation](../tests/combined-usb-power-control-hardware-plan.md).

This document defines the minimum safe path from the proven RAM-only diagnostic
environment to the prepared OpenWrt ext4 root on `/dev/sda1`. It deliberately
keeps the accepted rescue image unchanged. The future writable handoff must be
a separate, clearly named RAM/TFTP artifact.

## Safety boundary and scope

The proposed artifact is `nslu2-usb-switchroot-ram-probe`. It is a guarded
transition tool, not a flash image and not a replacement for the read-only
rescue image.

The design permits one new write boundary: after an explicit authenticated
confirmation, it may mount the exact expendable OpenWrt root at `/newroot`
read-write and start its `/sbin/init`. It must never write NSLU2 flash, alter a
partition table, create or repair a filesystem, or accept an arbitrary block
device.

The original Debian USB media stays detached. Only the expendable Cruzer with
the exact identity in the verified inspection manifest is in scope.
The future handoff must pin that same identity independently.

| Property | Required value |
| --- | --- |
| USB serial | `expected_usb.serial` in the pinned manifest |
| Whole disk | `/dev/sda`, block device `8:0` |
| Partition | `/dev/sda1`, block device `8:1` |
| Filesystem | ext4 |
| Label | `NSLU2ROOT` |
| UUID | `expected_usb.uuid` in the pinned manifest |

No automatic USB mount or handoff is allowed. A normal boot of the proposed
artifact must remain in the RAM diagnostic environment.

## Required two-boot sequence

The read-only inspection and writable handoff must occur in different cold
boots:

1. Follow the [pinned combined plan](../tests/combined-usb-power-control-hardware-plan.md).
   Pass RAM attestation, then run `/sbin/nslu2-test campaign --confirm-readonly`.
2. Power off cleanly. Preserve the complete serial and network logs.
3. Perform the host preflight below and leave the USB filesystem unmounted.
4. Cold-boot the separate handoff artifact. Do not run its read-only disk suite.
5. Log into the token-gated RAM shell and explicitly request the handoff.
6. PID 1 revalidates the request and media, mounts the root read-write, and
   executes `switch_root`.

The separation avoids adding `blockdev --setrw` to either artifact. The
accepted inspection deliberately leaves both block devices read-only. A cold
power cycle and USB re-enumeration establish the fresh writable block state
needed for the separately authorized handoff.

## Offline build gates

The [archive audit](usb-host-preflight.md) checks the pinned rootfs and its
boot dependencies offline. The PID 1 transition and its tests remain design work.

### Pinned inputs and target archive

- Pin the existing Linux 6.12.33 raw-kernel size and SHA-256.
- Pin the published OpenWrt root archive SHA-256
  `f442b9d7e7f93c39aa7ad57812ce0f42f43d81f08742f3fd4820be4c5b0eda97`.
- Reject archive entries with absolute paths, `..` traversal, duplicate names,
  or unresolved links outside the extracted root.
- Resolve `/sbin/init` through all symlinks and require the final target to be
  executable inside the root.
- Require the mount targets that exist in the pristine archive: `/dev`,
  `/proc`, `/sys`, and `/tmp`. Do not require `/dev/pts` or `/run`; they are
  absent from this root. If an implementation truly needs another directory,
  it must document and create it only after the writable mount is explicitly
  authorized.

Reuse the diagnostics-v4 24-file manifest as the minimum handoff baseline, and
extend it when dependency analysis identifies additional boot-critical shared
libraries. The pinned chain already includes:

- `/sbin/init` and its resolved target;
- `/sbin/procd`, `/sbin/ubusd`, and `/bin/ubus`;
- `/bin/busybox`;
- `/lib/libc.so`; diagnostics v4 separately checks the exact
  `/lib/ld-musl-armeb.so.1 -> libc.so` symlink. Before a writable handoff is
  built, offline ELF analysis must extend the manifest to every `DT_NEEDED`
  dependency of the selected boot-critical executables;
- `/etc/preinit`, `/etc/inittab`, and `/etc/init.d/boot`;
- `/bin/config_generate` and `/etc/board.d/02_network`;
- `/sbin/netifd` and its DHCP protocol helper;
- `/lib/firmware/NPE-B`; and
- `/etc/openwrt_release`.

Every boot-critical ELF must be 32-bit, big-endian ARM with
`e_machine=0x0028`. Every ELF interpreter and `DT_NEEDED` dependency must
resolve within the USB root. If `/lib/modules` exists, its release and module
metadata must match Linux 6.12.33; otherwise the build must prove that the
required USB, SCSI disk, ext4, Ethernet, and firmware paths are built in.

The archived board script must continue to select DHCP on `eth0`. A missing
`/etc/config/network` is acceptable only when `config_generate` and the NSLU2
board rule are present and hash-pinned.

### Handoff initramfs policy

The future BusyBox profile must enable `switch_root` and the mount-move support
needed by the transition. `chroot` and `pivot_root` remain disabled.

Static validation must prove:

- PID 1 is the only process allowed to invoke `switch_root`;
- the default init path runs only passive RAM tests;
- there is exactly one writable mount target:
  `/dev/sda1` at `/newroot`;
- there is exactly one `switch_root` call;
- no `blockdev --setrw` path exists;
- no command mentions `/dev/mtd`, `flash_erase`, `nandwrite`, `mtd`,
  `fis write`, `fis erase`, `mkfs`, `fsck`, `fdisk`, or `sfdisk`;
- media identity is checked again by PID 1 immediately before the mount; and
- all failure paths before the final transition leave PID 1 alive.

The build must remain deterministic and retain the current checks for CPIO
contents, uncompressed initramfs format, appended-DTB `linux,initrd-start` and
`linux,initrd-end`, RedBoot load ranges, decompression overlap, SHA-256, and
POSIX checksums. The existing 786,432-byte initramfs budget and RedBoot memory
ceiling must not be relaxed merely to fit this profile.

A native BusyBox build may exercise the same PID-1 ordering in an isolated
mount and PID namespace. That is useful semantic coverage, but it does not
replace an ARM/NSLU2 hardware trial.

## Host preflight after the read-only run

Follow the [Linux host procedure](usb-host-preflight.md) with the NSLU2 off.
The Linux host must identify the key by its stable whole-disk `/dev/disk/by-id`
path, serial, capacity, MBR, and single partition. Automount must be disabled,
and neither the disk nor partition may be mounted.

Before authorizing a writable boot:

1. Set the selected whole disk and partition read-only on the host and verify
   both flags.
2. Save the existing Cruzer to private host storage and verify the whole-disk
   image against a full direct read. Preserve the original filesystem.
3. Run `e2fsck -fn` against the partition. Any non-clean result blocks the
   handoff; do not repair it as part of this procedure.
4. Inspect the ext4 superblock read-only and require a clean filesystem state.
5. Verify the expanded manifest through read-only `debugfs` with no mount.
6. Confirm no mount remains, sync the host, and remove the key safely.
7. With the key disconnected, require `OFFLINE COPY PASS` from the saved
   image and the new report. Keep the private copy through the first trials.

The host record must contain the disk-image hash, filesystem UUID, filesystem
check result, manifest result, and unmount evidence.

## Guarded request

The proposed authenticated-shell interface is:

```sh
/sbin/nslu2-handoff \
  --confirm-writable-root \
  --serial "${expected_serial:?verified manifest serial required}" \
  --uuid "${expected_uuid:?verified manifest UUID required}"
```

This command is intentionally verbose. The confirmation is valid for one boot
only and does not broaden the target beyond the exact disk above.

The request helper must:

1. require the RAM suite to have passed in this boot;
2. require an authenticated token-gated shell;
3. verify exactly one SCSI/USB disk and exactly one partition;
4. verify serial, major/minor numbers, label, UUID, and ext4 type;
5. verify neither device is mounted;
6. require successful reads of `/sys/class/block/sda/ro` and
   `/sys/class/block/sda1/ro` to return exactly `0` each in this separate
   writable-root boot. Refuse missing or malformed values. The
   [Unit A trial](../tests/unit-a-ram-usb-power-2026-12-15.md) showed that the v6
   BusyBox readback could report zero on protected media. Never clear
   protection to satisfy this check.
7. refuse if the read-only disk suite ran in this boot;
8. write a root-only, boot-local request containing the boot ID and identities;
   and
9. signal PID 1, then perform no mount itself.

PID 1 must repeat the complete media and request validation. This closes the
gap between a shell-side check and the actual mount.

## PID 1 transition

PID 1 performs the following ordered transition:

1. Revalidate the boot-local request and exact USB identity.
2. Recheck mount absence and both writable block flags.
3. Read a bounded sample and reject new USB, block, ext4, allocation, or OOM
   errors.
4. Mount only `/dev/sda1` as `ext4` with `rw,noatime` at `/newroot`. Journal
   replay or orphan cleanup at this point is an explicitly authorized USB
   write, not a read-only inspection.
5. Verify `/proc/mounts` names `/dev/sda1`, `/newroot`, `ext4`, and `rw`.
6. Recheck the expanded hashes, init resolution, ABI, loader dependencies,
   network-generation rule, and minimum free space from the mounted root.
7. Sync. Stop the RAM Telnet listener, its child sessions, the button listener,
   and any remaining diagnostic network process. Clear the temporary RAM IP
   configuration so OpenWrt netifd starts from a defined state.
8. Move `/proc`, `/sys`, and `/dev` to their corresponding directories beneath
   `/newroot`. `/dev` is moved last so serial output remains available for as
   long as possible.
9. With standard input, output, and error attached to `/dev/console`, execute:

   ```sh
   exec switch_root -c /dev/console /newroot /sbin/init
   ```

No child shell may attempt this operation. `switch_root` requires PID 1 and
also releases the old initramfs memory, which is important on a 32 MiB system.

Before the final commit point, any failure must restore any mount already
moved, unmount `/newroot`, sync, emit a failure marker, and return to the RAM
environment. The `NSLU2_HANDOFF_SWITCH_ROOT` marker is the point of no return:
stock BusyBox replaces PID 1 and cannot promise rollback if `switch_root` or
the target init fails. All reversible validation must therefore finish before
that marker. A post-marker failure is terminal for that boot and requires the
serial log plus a host-side filesystem inspection before retrying.

## Required transition markers

The implementation and first playbook should require these ordered markers:

```text
NSLU2_HANDOFF_REQUEST_ACCEPTED
NSLU2_HANDOFF_ID_OK
NSLU2_HANDOFF_BLOCK_RW_OK
NSLU2_HANDOFF_RW_MOUNTED
NSLU2_HANDOFF_ROOT_HASHES_OK
NSLU2_HANDOFF_INIT_CHAIN_OK
NSLU2_HANDOFF_RAM_SERVICES_STOPPED
NSLU2_HANDOFF_SWITCH_ROOT
```

Every failure marker must identify the last completed stage. Tokens and other
credentials must not be copied into a public result record.

## First hardware acceptance

Serial capture at 115200 8N1 with flow control `None` is mandatory. The
published archive has no provisioned SSH key. Plan an authenticated access
path and a tested shutdown route before starting. Use an isolated segment
with one test DHCP server. Confirm the target obtains a lease and does not
serve leases or router advertisements before connecting it to a shared LAN.
The presence of dnsmasq and odhcpd startup links alone does not establish
runtime behavior.

After `NSLU2_HANDOFF_SWITCH_ROOT`, require evidence that OpenWrt, rather than
the RAM diagnostic, owns the machine:

```sh
cat /proc/1/comm
cat /proc/cmdline
mount
cat /proc/meminfo
ubus call system board
ip address show dev eth0
ip route
cat /sys/class/net/eth0/address
logread
```

Acceptance requires:

- PID 1 is `procd`;
- `/` is `/dev/sda1`, ext4, and read-write;
- no USB, ext4, allocation, OOM, or killed-process error is present;
- netifd obtains a lease from the real LAN DHCP server;
- the expected MAC behavior is recorded;
- a serial or authenticated network management path works; and
- available memory is recorded after services settle.

For the first run, shut down from an authenticated OpenWrt shell with its
normal `poweroff` path. Do not rely on the RAM button daemon after
`switch_root`; it no longer owns PID 1. After power-off, attach the key to the
host and require another clean `e2fsck -fn` result.

Repeat one cold TFTP/handoff cycle before testing persistence, the target-side
power button, or application services. First boot may create configuration,
host keys, and other identity. From that point, treat this USB root as bound to
the tested physical NSLU2; do not clone it to another unit.

## Rollback and failure handling

This design never changes RedBoot or flash. Before persistent boot changes are
considered, power cycling returns to the existing RedBoot/flash path and the
RAM handoff artifact disappears.

On a pre-transition failure, leave the board in RAM, collect serial and
network logs, and use the tested RAM `poweroff` path. Do not retry with weaker
identity checks.

On a post-transition failure:

- preserve the serial log;
- use OpenWrt `poweroff` if any management path remains;
- otherwise stop and assess filesystem risk before removing power;
- inspect the USB filesystem on the host before another boot; and
- restore the saved whole-disk image when a pristine first-boot state is
  required.

Do not respond to a failed handoff by writing RedBoot, flash, a new partition
table, or an in-place filesystem repair.

## Hardware blockers before implementation can be promoted

The following remain unresolved and require evidence from hardware:

1. Complete the missing Gate A evidence. The [Unit A v7 record](../tests/unit-a-v7-2026-12-15.md)
   covers block protection, skipped orphan cleanup, hashes, clean unmount and
   physical power-off on the first connector.
2. BusyBox mount moves and `switch_root` must work on the NSLU2 kernel and
   initramfs root.
3. OpenWrt `procd` must complete first boot inside 32 MiB without OOM.
4. Writable ext4 journal handling and subsequent clean shutdown must be proved.
5. RAM networking must hand off cleanly to netifd and real DHCP.
6. Secure post-handoff access must be prepared before the RAM Telnet session
   is stopped.
7. Target-side graceful shutdown and the front Power button are separate from
   the proven RAM button daemon and must be validated independently.
8. Record `/proc/mtd` and every available `/sys/class/mtd/mtd*/flags` value.
   A tightly controlled proof run must invoke no flash tool. Promotion to a
   repeatable image should require read-only RedBoot partitions and no writable
   master MTD exposure.
9. The RAM stage can apply the factory MAC before handoff, but persistent
   direct boot still requires the separately reviewed factory-MAC profile.

Until these blockers are resolved and a built artifact is independently
reviewed, this document is not a hardware procedure. In particular, it does
not authorize creating a handoff artifact locally, running the guarded
command, or mounting the prepared USB root read-write on an NSLU2.
