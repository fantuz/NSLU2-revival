# Factory-MAC and CRNG-gated RAM network probe build — 2026-12-09

**Status:** offline build and validation passed; physical NSLU2 trial pending.

This is the next delta after the [first complete hardware acceptance](network-probe-hardware-acceptance-2026-12-09.md). That accepted baseline proved router DHCP, the PTY-backed token gate, and an interactive BusyBox shell, but Linux used a random locally administered MAC and the listener started before the kernel reported CRNG initialization. The boot-local token from that run is deliberately absent from this record.

## Candidate artifact

[GitHub Actions run 48367229419](https://github.com/fantuz/NSLU2-revival/actions/runs/48367229419) passed on PR branch `fix/factory-mac-network-probe`. [Artifact 16313664231](https://github.com/fantuz/NSLU2-revival/actions/runs/48367229419/artifacts/16313664231) is named `nslu2-dhcp-network-ram-probe`; its archive digest is `sha256:dd79784eb5811962199d334ac594683b954398e2f4cd03fa6c52c1bc016ade61`. It expires on 2027-03-09.

| Image | Size / RedBoot length | SHA-256 | POSIX `cksum` | Load address |
| --- | --- | --- | --- | --- |
| `nslu2-network-initramfs.cpio` | 313,472 / `0x0004c880` | `57f3d5c3419d9f74adb7951aec9a1574c84eb1cd6ebc0ba412d748369ead6319` | `1657142241 313472` | `0x01d00000` |
| `nslu2-network-kernel.bin` | 3,141,223 / `0x002fee67` | `e9a792eedee1024794e2bef4877e8fa72f55d163fc39a90c27085423724cc19c` | `4233282661 3141223` | `0x01000000` |

An independent artifact download reproduced both sizes and SHA-256 values and read the same `sha256.txt` and `posix-cksum.txt`.

## Factory identity path

The common initramfs contains `/sbin/read-factory-mac`. It:

1. locates the MTD partition whose sysfs `name` is exactly `RedBoot`;
2. reads exactly six bytes at RedBoot-relative offset `0x3ffb0` (decimal 262064) from the corresponding root-only, read-only NVMEM sysfs file;
3. converts the bytes to exactly 12 lowercase hex characters;
4. rejects short, malformed, all-zero, all-`ff`, and multicast values;
5. formats a colon-separated MAC; and
6. returns it to PID 1.

PID 1 keeps `eth0` down, applies that address, verifies `/sys/class/net/eth0/address`, and only then brings the interface up and starts DHCP. Missing or invalid NVMEM data, an assignment error, or a verification mismatch enters a serial `NSLU2_NET_FACTORY_MAC_FATAL` heartbeat loop. There is no fall-through to a random-MAC DHCP request.

The helper never opens `/dev/mtd*`; its only `dd` argument is `if=`, with no `of=` or flash-writing utility. The workflow inspects the packed helper and ordering, so this remains a RAM-only, no-flash-write experiment.

## Random-readiness gate

The common initramfs also contains `/sbin/wait-crng`. It accepts only a numeric `/proc/sys/kernel/random/entropy_avail` value. Values below 256 emit periodic `NSLU2_NET_CRNG_WAIT` markers. A value of 256 or greater emits `NSLU2_NET_CRNG_READY`. Only after that success does PID 1 read the random UUID, save the token in RAM, and start Telnet. A missing or non-numeric source emits `NSLU2_NET_CRNG_FATAL` and leaves token generation and the listener disabled.

The target helpers deliberately avoid shell arithmetic because the minimal BusyBox has `CONFIG_FEATURE_SH_MATH=n`. An earlier candidate run exposed that constraint on the first parser call. The final scripts use a fixed decimal byte offset, hexadecimal-nibble unicast validation, and normalized decimal patterns that classify exactly 0–255 as not ready. Packed-helper assertions reject any reintroduction of `$((...))`.

## CI evidence

The green job completed all of these checks:

- static ARM big-endian BusyBox with `dd`, `hexdump`, `sed`, and `CONFIG_FEATURE_IFCONFIG_HW=y`;
- fake regular NVMEM provider: valid factory MAC accepted;
- all-zero, all-`ff`, multicast, five-byte, and missing-RedBoot cases rejected with explicit markers;
- entropy 256 and 1024 accepted as ready;
- entropy 128 emitted wait markers and then accepted 256;
- non-numeric entropy rejected with `NSLU2_NET_CRNG_FATAL`;
- packed cpio contains both helpers, the NPE-B firmware, devpts layout, DHCP script, and login gate;
- packed source order proves factory address verification precedes the first `eth0` up and DHCP;
- packed source order proves CRNG readiness precedes UUID generation and `telnetd`;
- denied and accepted test tokens passed under QEMU;
- the native same-config BusyBox twin allocated a real PTY, accepted the test gate, and executed the shell marker.

The static target BusyBox is 279,708 bytes, the reproducible mini-rootfs archive is 163,629 bytes, and the uncompressed initramfs remains below its reserved 1 MiB RAM window.

## Hardware acceptance still required

PR #26 remains unmerged. On the next read-only RAM boot, record:

- both exact RedBoot checksum/length pairs;
- `NSLU2_NET_FACTORY_MAC_READ` and `NSLU2_NET_FACTORY_MAC_APPLIED`;
- equality between the applied Linux address and this unit's RedBoot factory MAC;
- absence of DHCP after any factory-MAC fatal marker;
- router DHCP only after the applied marker;
- zero or more CRNG wait markers followed by `NSLU2_NET_CRNG_READY`;
- token/listener markers only after CRNG readiness; and
- one accepted login and shell command without publishing the token value.

Telnet remains clear text and is restricted to a trusted diagnostic LAN. No experimental image may be written to NSLU2 flash during this acceptance run.
