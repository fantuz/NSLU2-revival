<!-- SPDX-License-Identifier: GPL-2.0-only -->
# Verify a transfer between the two NSLU2 USB ports

**Hardware status — planned, [#63](https://github.com/fantuz/NSLU2-revival/issues/63).**
Leave the 4 GB key disconnected during the [single-Cruzer backup](../docs/usb-host-preflight.md)
and every v7 campaign. Both tools deliberately refuse a second disk. Issue
[#46](https://github.com/fantuz/NSLU2-revival/issues/46) covers a separate
experiment with one key moved between ports.

## What CI can prove now

The [preflight workflow](../.github/workflows/check-usb-preflight.yml) tests
three distinct things.

| Test | Evidence |
| --- | --- |
| Existing Linux preflight | Both enumeration orders of two USB disks stop at the initial inventory, before any privileged operation. |
| [Synthetic USB inventory](test_dual_usb.py) | Reversing Linux disk names or discovery order preserves roles. Reject missing approval, wrong ports, hubs, aliases, duplicate identities, extra media, stale mappings and lost protection. |
| [Mounted ext4 fixture](dual_usb_mounts.sh) | On a GitHub-hosted Linux runner, mount two temporary images (32 and 64 MiB) in a private namespace. Copy as an unprivileged user into two new directories on the same destination. Check writes and discards on the source, positive writes on the destination, clean unmounts, a fresh read-only remount, both filesystems and the entire source image hash. |

The [copy fixture](dual_usb_fixture.py) takes exactly seven regular files from
the verified OpenWrt archive. Each set is **1,295,359 bytes**. Compare each
path with the [fixed SHA-256 list](nslu2-usb-copy-v1.sha256) before transfer,
during a 64 KiB streaming copy, and on reread. Reject missing mounts, incorrect
flags, aliases, existing output, short writes, insufficient space, failed sync
or unmount, and altered content. No copied program is executed.

Both CI copies share one pair of mounts. The port swap is simulated separately.
Fork PRs run the unprivileged tests only. The mount harness accepts no device
arguments and is reserved for hosted CI.

## Hardware prerequisites

1. Finish the single-Cruzer backup, clean ext4 check and detached verification.
   Keep the Debian stick away. Leave the existing Cruzer partition and files intact.
2. Inventory the 4 GB spare **alone** on the Linux host with automount disabled.
   Record its serial, parent, capacity, geometry and unique filesystem UUID
   privately. Confirm it is expendable. Use an independently prepared, clean
   ext4 first partition. Formatting requires a separate decision.
3. Qualify each connector with the single-key procedure on separate boots.
   A future two-disk RAM profile must support both device nodes, refuse any
   unexpected storage and require explicit approval for the scratch key.
   Keep the RAM recovery path available. Do not run these trials with v7.
4. First inventory both devices under read-only protection. Check each USB
   parent against its physical connector, partition ancestry and disk sequence.
   Reject hubs, duplicate identifiers, stale or mounted devices, and mismatched
   capacity or partition layout. Start a fresh boot for any writable trial.
   Never clear protection on either device to make a trial pass.

## Two cold boots after independent review of the new profile

| Trial | Nearest power | Nearest Ethernet | New destination directory |
| --- | --- | --- | --- |
| A | 8 GB Cruzer, read-only | 4 GB scratch | `scratch/transfer-a` |
| B | 4 GB scratch | 8 GB Cruzer, read-only | `scratch/transfer-b` |

For each boot, start with both ports empty. Confirm the RAM root, shell and
attestation, then connect both keys directly. Resolve roles by verified identity.
Keep the direction **Cruzer → scratch** even if Linux reverses disk names.
Check the Cruzer disk and partition sysfs `ro` flags are both 1 and record
block counters before mounting ext4 `ro,noload`. Check scratch permission,
free space and a distinct `rw,nodev,nosuid,noexec` ext4 mount. Recheck mount
IDs, device numbers, backing parents and read-only protection throughout.
Never fall back to copying onto the RAM root.

Transfer one set per boot. Verify the same seven hashes, sync, unmount both
filesystems and check counters. On failure stop the trial, preserve evidence
and resolve any active mounts before shutdown. Never remove a mounted key.
After clean power-off, independently check scratch under read-only protection
on Linux. Verify filesystem health and all completed sets, including A after B.
Swap ports only with the board off.

## Record one row per physical boot

| Trial | Identities, ports, speeds | Hashes and bytes | Source writes/discards Δ | Target writes Δ | Elapsed and lowest sampled MemAvailable | Errors and stalls | Unmount, shutdown, detached reread |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A | pending | pending | pending | pending | pending | pending | pending |
| B | pending | pending | pending | pending | pending | pending | pending |

Require zero source write and discard deltas, positive destination writes,
no disconnects, USB or ext4 errors, OOM kills or allocation stalls. Record
memory before, during and after each transfer. Retain identifiers and raw logs
privately. Publish only redacted outcomes. A pass covers file transfer only.
Writable OpenWrt root and flash installation remain separate decisions.
