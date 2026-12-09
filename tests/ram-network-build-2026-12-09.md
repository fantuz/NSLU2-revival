# NSLU2 DHCP RAM network probe build — 2026-12-09

## Result

The [GitHub Actions build](https://github.com/fantuz/NSLU2-revival/actions/runs/48225503966) completed successfully on branch `feat/ram-network-console`. Its [artifact](https://github.com/fantuz/NSLU2-revival/actions/runs/48225503966/artifacts/16247816986) contains two **RAM-only** TFTP images plus manifests and inspection output. A subsequent board run booted this pair and reached a repeated static-fallback heartbeat; full network-shell acceptance is still pending.

| Image | Size / RedBoot length | SHA-256 | POSIX `cksum` | Load address |
| --- | --- | --- | --- | --- |
| `nslu2-network-initramfs.cpio` | 261,068 / `0x0003fbcc` | `1d5eddd39779e5e16694a01eda5ee12a09b335733923ea4496dc62defb2b34e0` | `3481271075 261068` | `0x01d00000` |
| `nslu2-network-kernel.bin` | 3,141,223 / `0x002fee67` | `b81433100c801c16eeadd20cdb866ef766bcedea8f2a1832fb11f7bd0067d3a7` | `2765161845 3141223` | `0x01000000` |

The CI job verified the published OpenWrt rootfs SHA-256 `f442b9d7e7f93c39aa7ad57812ce0f42f43d81f08742f3fd4820be4c5b0eda97`, the raw kernel SHA-256 `a4dde8bab2dec277bdc8717b0576f7a9a033d079dd7f7443117a18a805e5e0d9`, and the extracted NPE-B firmware SHA-256 `124022441a9e0189dcfb507044c571f5eb9d7bc5bdb42390468513f30fb396fb`. The cpio's NPE-B was compared byte-for-byte to the source archive. CI confirmed the static ARM big-endian BusyBox binary and its `ifconfig`, `route`, `udhcpc`, `telnetd`, `timeout`, and shell applets through QEMU. The original build validated a static `/dev/ptmx` character device (5:2), but the subsequent hardware Telnet trial proved that check insufficient: BusyBox had `CONFIG_FEATURE_DEVPTS` disabled and returned `telnetd: can't find free pty`. A QEMU chroot check exercised the actual ARM big-endian login script: the prompt appeared, an incorrect token was denied, and the correct token reached the accepted marker.

The static BusyBox was 234,652 bytes and its compressed rootfs archive 137,068 bytes. The uncompressed cpio was 261,068 bytes, within its reserved 1 MiB RAM window. The builder's DHCP attempt has a 20-second `timeout`; a missing lease selects `192.168.0.77/24`. The Telnet listener uses a boot-local random token printed on the receive-only serial console. The login prompt uses the included `echo` applet; an earlier build's unavailable `printf` call was corrected before this artifact. The serial diagnostic now labels eth0 MAC, carrier, and operstate and prints dmesg on DHCP fallback. On the NSLU2, the kernel reached Linux 6.12.33 and the PuTTY log later captured repeated `NSLU2_NET_HEARTBEAT: 192.168.0.77` lines. That establishes a live RAM userspace and the selected static fallback. From the Linux host, three pings returned at about 0.5 ms, `nc` connected to TCP 2323, and `ip neigh` showed the NSLU2 entry; a later `STALE` state is normal neighbor-cache aging. The serial capture omitted the one-shot token and listener lines between early kernel boot and the heartbeat. A direct Telnet attempt then reached the listener but returned `telnetd: can't find free pty`, proving the PTY defect before authentication.

## Hardened follow-up build

[CI run 48231094105](https://github.com/fantuz/NSLU2-revival/actions/runs/48231094105) passed after changing the serial heartbeat to repeat the boot-local token and current Telnet process state. Its [artifact 16250406259](https://github.com/fantuz/NSLU2-revival/actions/runs/48231094105/artifacts/16250406259) remains RAM-only and keeps the same token gate; no credential is added to a network response.

| Image | Size / RedBoot length | SHA-256 | POSIX `cksum` | Load address |
| --- | --- | --- | --- | --- |
| `nslu2-network-initramfs.cpio` | 261,956 / `0x0003ff44` | `97e1edf65ebb995514011f104d2c0ec97038c18d64824cda096e17d70a5fd0f4` | `527311030 261956` | `0x01d00000` |
| `nslu2-network-kernel.bin` | 3,141,223 / `0x002fee67` | `63d76dbb0bb4248e031c51a96ab412390ddd14c28794181d2e26a11c37f47bfc` | `1445068274 3141223` | `0x01000000` |

CI rebuilt the static big-endian BusyBox, exercised rejected and accepted tokens under QEMU, checked the exact recovery heartbeat source line in the packed cpio, revalidated NPE-B, and enforced the existing RAM bounds. This artifact is **superseded**: it repeated the token but still lacked BusyBox devpts PTY support.

## PTY-corrected follow-up build

[CI run 48306006015](https://github.com/fantuz/NSLU2-revival/actions/runs/48306006015) passed after enabling BusyBox `CONFIG_FEATURE_DEVPTS=y`, replacing the static `/dev/ptmx` node with `/dev/ptmx -> pts/ptmx`, and mounting devpts with `gid=5,mode=620,ptmxmode=0666`. Its [artifact 16285740900](https://github.com/fantuz/NSLU2-revival/actions/runs/48306006015/artifacts/16285740900) is the only network-probe artifact approved for the next hardware trial.

| Image | Size / RedBoot length | SHA-256 | POSIX `cksum` | Load address |
| --- | --- | --- | --- | --- |
| `nslu2-network-initramfs.cpio` | 262,308 / `0x000400a4` | `27c04278465cf14fc32db7a9b22d17c24b293a7012abca0458c44073c3f7d4ab` | `1694371532 262308` | `0x01d00000` |
| `nslu2-network-kernel.bin` | 3,141,223 / `0x002fee67` | `0677e95938da5fd81681df5b820b6ab2a9527e3989cd803725a690d4d2c636b8` | `3324092657 3141223` | `0x01000000` |

The CI test first ran the actual ARM big-endian applets and login script under QEMU. Because qemu-user crashes in BusyBox telnetd's multi-process fork/exec path, CI then built a native BusyBox twin from the same BusyBox 1.37.0 source and exact configuration. Against the packed rootfs layout and a real devpts mount it opened TCP Telnet, allocated a Unix98 PTY, rejected/accepted the boot token, and executed `echo NSLU2_NET_PTY_LOGIN_OK` through the interactive shell. This is an offline proof; one board login is still required.

## PTY-corrected hardware DHCP boot

The PTY-corrected RAM pair was subsequently booted on the same NSLU2. [Reconciled CI run 48307415375](https://github.com/fantuz/NSLU2-revival/actions/runs/48307415375) and [artifact 16286231679](https://github.com/fantuz/NSLU2-revival/actions/runs/48307415375/artifacts/16286231679) reproduced the documented image sizes, SHA-256 values, and POSIX checksums. The serial log then established all of the following on hardware:

- the corrected devpts mount succeeded with `gid=5,mode=620,ptmxmode=0666`, `/dev/pts/ptmx` was character device 5:2, and `/dev/ptmx` resolved to `pts/ptmx`;
- NPE-B loaded firmware functionality `0x2`, revision `0x2:1`;
- `eth0` linked at 100 Mb/s, full duplex, with carrier `1` and operstate `up`;
- router DHCP selected and leased `192.168.2.106/24` from `192.168.2.1` for 28,800 seconds;
- the probe reported `NSLU2_NET_LISTENING: 192.168.2.106:2323`.

The serial stream also emitted the boot-local token marker. Its value is intentionally not copied into this public record. No accepted token login or interactive board-shell command has been captured yet, so token-gated login remains pending.

### MAC-address discrepancy

This physical unit previously reported RedBoot MAC `00:14:bf:62:ce:c2`. In the successful Linux DHCP boot, `eth0` instead reported `96:9b:b5:12:76:19`, a locally administered unicast address. The log therefore does not support assuming that the RedBoot MAC is the Linux DHCP-client MAC. Whether the Linux address is stable across boots, and why it differs, are unresolved; this record makes no fix claim.

## Prior serial-v2 observation

The previous serial-v2 trial reached `NSLU2_SERIAL_READY_V2`, then the PuTTY log showed repeated blank lines. The user could not obtain a shell through serial input. This result motivates the output-only serial channel in the network probe; it does not establish an electrical cause. No shell or network success is claimed for that trial.

## Pending hardware checks

The remaining network-path acceptance check is a token-gated login to the corrected listener at the current DHCP address, followed by one captured shell command and `NSLU2_NET_LOGIN_ACCEPTED`. Keep the boot-local token out of commits, issues, and public logs. Retain ping and TCP 2323 as regression checks, preserve the complete serial and host transcripts, and record the Linux MAC on a later boot so its stability can be assessed separately. No flash operation is part of this test.
