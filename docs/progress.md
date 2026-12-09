# Progress and evidence ledger

This is the project status as of **2026-12-09**. It distinguishes physical NSLU2 observations from offline builds and untested plans. Update the dated [test records](../tests/) first, then reconcile this ledger and the [roadmap](roadmap.md).

## Observed on the NSLU2

| Date | Result | Evidence and limit |
| --- | --- | --- |
| 2026-12-08 | OEM RedBoot 1.92 was caught at `192.168.0.1:9000`; it reports 32 MiB RAM and 8 MiB flash. | [First session](../tests/redboot-first-session-2026-12-08.md). Flash partition contents were not inspected or changed. |
| 2026-12-08 | TFTP loaded the published OpenWrt raw kernel into RAM; RedBoot POSIX checksum was `970996322 3141155`. | [Transfer record](../tests/tftp-ram-transfer-2026-12-08.md). This was a transfer check, not a boot. |
| 2026-12-09 | `exec 0x01000000` booted Linux 6.12.33 on the Linksys NSLU2 and executed a BusyBox `/init` in RAM. The kernel detected 32 MiB, and the spare 8 GB Cruzer Blade appeared as `sda: sda1` after the RAM shell started. | [RAM boot record](../tests/ram-boot-2026-12-09.md). USB detection does not prove the ext4 root mounted. The first shell looped and flooded serial output. |
| 2026-12-09 | A gated RAM probe reached `NSLU2_SERIAL_READY` and stayed quiet for about one minute with serial receive-only. A later TX-connected trial flooded with `/init: line 26: [: not found`; the missing `[` applet was found in the minimal BusyBox configuration. | [RAM boot follow-up](../tests/ram-boot-2026-12-09.md). The physical input/echo path was not established. |
| 2026-12-09 | Serial V2 reached `NSLU2_SERIAL_READY_V2`, but PuTTY recorded repeated blank received lines and no usable shell input. | [Network-probe build record](../tests/ram-network-build-2026-12-09.md) records the V2 observation. It is not a working bidirectional serial console. |
| 2026-12-09 | The DHCP-first network RAM probe booted Linux 6.12.33 and repeatedly printed `NSLU2_NET_HEARTBEAT: 192.168.0.77`. Host ping and TCP 2323 passed, but Telnet returned `telnetd: can't find free pty`. | [Network-probe record](../tests/ram-network-build-2026-12-09.md). RAM userspace, NPE/PHY, static fallback, ICMP, and the TCP listener are observed. The board exposed missing BusyBox devpts support; token-gated shell access remains unverified until the corrected artifact is booted. |
| 2026-12-09 | The PTY-corrected network probe mounted devpts, loaded NPE-B, linked at 100 Mb/s full duplex, obtained `192.168.2.106/24` from router DHCP, accepted the serial-only token, and opened a usable BusyBox shell. | [Hardware acceptance](../tests/network-probe-hardware-acceptance-2026-12-09.md). The token value is deliberately omitted. Linux still used random LAA `96:9b:b5:12:76:19` rather than RedBoot factory MAC `00:14:bf:62:ce:c2`, and the listener preceded CRNG initialization at about 251.7 seconds. This is a trusted-LAN functional pass, not fleet acceptance. |

## Built and checked offline

| Item | Evidence | Hardware status |
| --- | --- | --- |
| APEX second-stage loader and small ARMv5 big-endian probes | [Offline build record](../tests/offline-build-2026-12-08.md) | Compiled, not booted on this NSLU2. |
| Published OpenWrt and NetBSD candidates | [Sources](sources.md), [offline record](../tests/offline-build-2026-12-08.md) | OpenWrt Linux 6.12.33 was subsequently RAM-booted; NetBSD has not been booted here. |
| Spare-key OpenWrt ext4 root filesystem | [USB preparation record](../tests/usb-rootfs-prep-2026-12-08.md) | Archive verified and extracted on the Linux host; no successful NSLU2 USB-root mount is recorded. The original Debian media remains set aside. |
| Output-only RAM marker fallback | [CI run 48226900756](https://github.com/fantuz/NSLU2-revival/actions/runs/48226900756), [playbook](output-only-ram-marker.md) | Its distinct builder and artifact are integrated into `main`. It prints a unique marker and heartbeat without serial input. **No hardware trial is recorded.** |
| PTY-corrected DHCP-first RAM network probe | [CI run 48306006015](https://github.com/fantuz/NSLU2-revival/actions/runs/48306006015), [reconciled run 48307415375](https://github.com/fantuz/NSLU2-revival/actions/runs/48307415375), [hardware acceptance](../tests/network-probe-hardware-acceptance-2026-12-09.md), [playbook](ram-network-probe.md) | CI and hardware now prove devpts/PTMX, NPE-B, 100 Mb/s full-duplex link, router DHCP, the token gate, and an interactive shell. The accepted image still used a random MAC and created its token before CRNG initialization, so it is not the fleet candidate. |
| Factory-MAC and CRNG-gated RAM network probe | [CI run 48367229419](https://github.com/fantuz/NSLU2-revival/actions/runs/48367229419), [artifact 16313664231](https://github.com/fantuz/NSLU2-revival/actions/runs/48367229419/artifacts/16313664231), [build record](../tests/network-probe-factory-mac-crng-build-2026-12-09.md), [PR #26](https://github.com/fantuz/NSLU2-revival/pull/26) | Offline green: fake-NVMEM parser cases, fail-closed pre-DHCP ordering, CRNG wait/ready/fatal paths, packed-rootfs assertions, and PTY regression passed. Hardware must still prove the read-only factory address path and CRNG-gated listener before merge. |
| Tiny-appliance service profiles | [Design and qualification plan](service-profiles.md), [M6 issue #16](https://github.com/fantuz/NSLU2-revival/issues/16) | Design only. Recovery, DNS-filtering, and ChaosKey/time roles are not built or run. Each depends on a stable network/USB/kernel baseline and its own measured memory and soak gate. |

## Open questions and next evidence

1. **Fleet-safe network identity:** the baseline token opened a usable shell, but the accepted run used random MAC `96:9b:b5:12:76:19` and started its listener before CRNG initialization. Can the PR #26 candidate read `00:14:bf:62:ce:c2` through read-only NVMEM, apply and verify it before DHCP, wait for `NSLU2_NET_CRNG_READY`, then repeat the accepted login? Save both RedBoot checksums plus complete serial and host command logs, but never publish the token.
2. **USB root:** after network control works, can the expendable key's ext4 partition be mounted and used as root? The future minimal initramfs needs a `/dev/sda1` block node or device discovery; the current network probe does not mount USB.
3. **Serial input:** why does connecting adapter TX cause repeated blank input/output? The software error amplifier was fixed, but no electrical cause has been proved. A controlled raw-byte capture is a fallback diagnostic.
4. **Original media:** image the surviving old USB device before trying repairs. Do not use it for destructive experiments.
5. **Kernel size:** obtain a reproducible kernel source/config and measure changes against the 11,038,520-byte decompressed published Image and actual boot memory. The published binary's exact `.config` is not known.
6. **Service role:** after M2–M4, which single [tiny-appliance profile](service-profiles.md) passes the 8 MiB idle-memory, bounded-write, repeated-boot, and 24–72 hour soak gates on Unit A?

## Repository integration checkpoint

PRs [#1](https://github.com/fantuz/NSLU2-revival/pull/1), [#6](https://github.com/fantuz/NSLU2-revival/pull/6), [#7](https://github.com/fantuz/NSLU2-revival/pull/7), [#8](https://github.com/fantuz/NSLU2-revival/pull/8), and [#9](https://github.com/fantuz/NSLU2-revival/pull/9) were merged into `main` on 2026-12-09. The stacked path #1 → #7 → #9 was merged in dependency order. PR #8's older builder conflicted with serial V2; its marker builder was isolated as `scripts/make-marker-ram-probe.py`, preserving the V2 builder and its own reproducible output-only artifact. Compare the PR head ancestry and unique files after each merge as described in the [roadmap](roadmap.md).

PR [#26](https://github.com/fantuz/NSLU2-revival/pull/26) carries the next common RAM artifact: fail-closed factory-MAC restoration before DHCP plus CRNG-gated token/listener startup. Its offline build is green and review-clean, but it remains unmerged until the read-only hardware acceptance run succeeds.

No project procedure has written an experimental image to the NSLU2 flash. A successful CI build is never marked as a successful hardware boot in this ledger.
