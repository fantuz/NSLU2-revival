# Factory-MAC and CRNG-gated RAM network probe build — 2026-12-09

**Status:** factory-MAC restoration and DHCP passed on physical hardware. The first CRNG reader failed closed and its artifact is rejected. The corrected reader and expanded test matrix are green offline; one final hardware retest remains before merge.

This is the next delta after the [first complete network-shell acceptance](network-probe-hardware-acceptance-2026-12-09.md). The accepted baseline proved router DHCP, the PTY-backed token gate, and an interactive BusyBox shell, but Linux used a random locally administered MAC and the listener started before the kernel reported CRNG initialization. The boot-local token is deliberately absent from every repository record.

## Superseded artifact

The first candidate from run 48367229419, artifact 16313664231, was booted on hardware and is **rejected and superseded**. Do not download or boot it. Its old image checksums are intentionally omitted so they cannot be mistaken for the current candidate.

That trial proved the read-only factory path: Linux read and applied `00:14:bf:62:ce:c2`, linked at 100 Mb/s full duplex, presented the same address through sysfs, and obtained `192.168.2.177/24` from router `192.168.2.1`. It then printed `NSLU2_NET_CRNG_FATAL`; the fail-closed loop kept the token and listener disabled. The kernel later reported `random: crng init done` at 250.106 seconds. See the [sanitized hardware record](network-probe-factory-mac-crng-hardware-2026-12-09.md).

## Corrected candidate

[GitHub Actions run 48377739197](https://github.com/fantuz/NSLU2-revival/actions/runs/48377739197) passed on PR branch `fix/factory-mac-network-probe`. [Artifact 16320423392](https://github.com/fantuz/NSLU2-revival/actions/runs/48377739197/artifacts/16320423392) is named `nslu2-dhcp-network-ram-probe`. The 4,344,128-byte archive digest is `sha256:85ab8c74a9cb4edc4d6b81c170c243b7ddaef85dfac911c8c0ce366dc7c3518e` and it expires on 2027-03-09.

| Image | Size / RedBoot length | SHA-256 | POSIX `cksum` | Load address |
| --- | --- | --- | --- | --- |
| `nslu2-network-initramfs.cpio` | 313,696 / `0x0004c960` | `4fedda98638cf83fe274295aae4edc6c981a15fa68dd2317df045129f61c80cb` | `1400091319 313696` | `0x01d00000` |
| `nslu2-network-kernel.bin` | 3,141,223 / `0x002fee67` | `d68bc87f154933f539aca3986a509b374a7d52607204b3694b903b8d36c3c067` | `512989760 3141223` | `0x01000000` |

An independent download reproduced the archive digest, both sizes, both SHA-256 values, and the artifact's POSIX checksum manifest.

## Factory identity path

The common initramfs contains `/sbin/read-factory-mac`. It:

1. locates the MTD partition whose sysfs `name` is exactly `RedBoot`;
2. reads exactly six bytes at RedBoot-relative offset `0x3ffb0` (decimal 262064) from the corresponding root-only, read-only NVMEM sysfs file;
3. converts the bytes to exactly 12 lowercase hex characters;
4. rejects short, malformed, all-zero, all-`ff`, and multicast values;
5. formats a colon-separated MAC; and
6. returns it to PID 1.

PID 1 keeps `eth0` down, applies that address, verifies `/sys/class/net/eth0/address`, and only then brings the interface up and starts DHCP. Missing or invalid NVMEM data, an assignment error, or a verification mismatch enters a serial `NSLU2_NET_FACTORY_MAC_FATAL` heartbeat loop. There is no fall-through to random-MAC DHCP.

The helper never opens `/dev/mtd*`; its only `dd` argument is `if=`, with no `of=` or flash-writing utility. The workflow inspects the packed helper and ordering, so this remains a RAM-only, no-flash-write experiment.

## CRNG reader root cause and correction

The rejected helper used BusyBox ash `read` on `/proc/sys/kernel/random/entropy_avail`. BusyBox ash performs one-byte reads. Linux serves this integer through numeric `proc_dointvec`, which returns EOF at a nonzero file position. Only the first digit reached the builtin; `read` returned failure and `|| entropy=` erased the assigned byte. This explains the immediate false fatal even though the kernel initialized its CRNG later.

The corrected helper performs a bulk offset-zero read:

```sh
entropy="$(cat "$entropy_file" 2>/dev/null)" || entropy=
```

It still validates decimal input, emits periodic wait markers below 256, emits `NSLU2_NET_CRNG_READY` at 256 or above, and fails closed for invalid sources. Only after readiness does PID 1 read a random UUID, save the boot-local token in RAM, and start Telnet.

## CI evidence

The green job completed all of these checks:

- native same-config BusyBox ash reads the real runner `/proc/sys/kernel/random/entropy_avail` without a false fatal;
- fake regular NVMEM: valid factory MAC accepted;
- all-zero, all-`ff`, multicast, five-byte, and missing-RedBoot values rejected;
- newline-free entropy 256 accepted, covering EOF-after-data;
- exact 256 and above-threshold 1024 accepted;
- 128 waits and then accepts 256;
- nonnumeric, empty, and absent entropy sources fail closed;
- packed source proves factory verification precedes first `eth0` up and DHCP;
- packed source proves CRNG readiness precedes UUID generation and `telnetd`;
- packed source contains no MTD write path or target-shell arithmetic;
- denied and accepted test tokens pass;
- the native same-config BusyBox twin allocates a real PTY and executes the shell marker.

The target BusyBox and common initramfs retain the prior devpts/PTMX, NPE-B, DHCP, fallback, heartbeat, and token-gate fixes.

## Hardware acceptance still required

PR #26 remains unmerged. The corrected artifact must now prove:

- both exact RedBoot checksum/length pairs from the table;
- the already-observed factory read/applied markers before DHCP;
- one or more wait markers until approximately the observed 250-second initialization point;
- `NSLU2_NET_CRNG_READY` with no fatal marker;
- token and listener markers only after readiness; and
- one accepted login and usable shell without publishing the token.

Telnet remains clear text and is restricted to a trusted diagnostic LAN. No experimental image may be written to NSLU2 flash during this acceptance run.
