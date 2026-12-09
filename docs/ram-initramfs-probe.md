# NSLU2 serial-v2 RAM probe

**Status (2026-12-09):** The earlier gated probe booted Linux 6.12.33 and printed `NSLU2_SERIAL_READY`, then stayed quiet with receive-only serial. When adapter TX was connected, every received line triggered `/init: line 26: [: not found`: the minimal BusyBox had no `[` applet. Changing PuTTY flow control to **None** stopped that flood. The [hardware record](../tests/ram-boot-2026-12-09.md) preserves the observations. This v2 probe replaces `[` with the ash `case` keyword, omits the memory dump, and gives the image and serial marker distinct names. Its [CI build](https://github.com/fantuz/NSLU2-revival/actions/runs/48220279557) passed; **v2 still needs a board trial**.

These are **RAM-only test files, never flash images**. Keep the original Debian key aside and leave both USB ports empty for the first v2 trial. The cpio provides `/init`; the patched appended device tree passes its RAM range to the OpenWrt Linux 6.12 kernel. The [builder](../scripts/make-ram-probe.py) checks load windows below RedBoot's free-RAM ceiling.

The [static BusyBox rootfs build](https://github.com/fantuz/NSLU2-revival/actions/runs/48219954020) supplies `/bin/sh`, `sleep`, and `setsid`. V2's `/init` prints `NSLU2_SERIAL_READY_V2: waiting for serial command` once. It reads `/dev/ttyS0` and opens an interactive shell only for the exact lowercase line `shell`. Other complete lines are silently ignored with a one-second pause; closed input sleeps for 30 seconds. The ready banner does not contain the trigger word.

## Download and verify

The [artifact](https://github.com/fantuz/NSLU2-revival/actions/runs/48220279557/artifacts/16245211637) contains these two boot files, `init.txt`, a manifest, cpio listing, and POSIX checksums.

| File | RAM load and size | SHA-256 | POSIX `cksum` |
| --- | --- | --- | --- |
| `nslu2-serial-v2-initramfs.cpio` | `0x01d00000–0x01d2df5f`, 188,256 bytes (`0x0002df60`) | `15d8240453961bf40fadcba4e7ac49702d992311f7d7c2a10e21fccc67e0f7ca` | `1836557800 188256` |
| `nslu2-serial-v2-kernel.bin` | `0x01000000–0x012fee66`, 3,141,223 bytes (`0x002fee67`) | `1f714c2c40d8c1b9d9a5c6a6862a5aca6a41e4d2fed68da99ffd69b880042344` | `2445685284 3141223` |

On the Linux TFTP host, from the repository clone:

```sh
mkdir -p out/serial-v2
gh run download 48220279557 -R fantuz/NSLU2-revival \
  -n nslu2-serial-v2-ram-probe -D out/serial-v2
cd out/serial-v2
printf '%s  %s\n' 15d8240453961bf40fadcba4e7ac49702d992311f7d7c2a10e21fccc67e0f7ca nslu2-serial-v2-initramfs.cpio | sha256sum -c -
printf '%s  %s\n' 1f714c2c40d8c1b9d9a5c6a6862a5aca6a41e4d2fed68da99ffd69b880042344 nslu2-serial-v2-kernel.bin | sha256sum -c -
cksum nslu2-serial-v2-initramfs.cpio nslu2-serial-v2-kernel.bin
cat init.txt
sudo install -m 0644 nslu2-serial-v2-initramfs.cpio /srv/tftp/nslu2-serial-v2-initramfs.cpio
sudo install -m 0644 nslu2-serial-v2-kernel.bin /srv/tftp/nslu2-serial-v2-kernel.bin
```

Both SHA-256 checks must say `OK`; POSIX checksums must match the table. Keep the known-working TFTP service on `192.168.0.2:69`. The filenames distinguish this revision from the earlier `mini-initramfs.cpio` and output-only marker files.

## RedBoot and serial capture

Power off before adjusting UART leads. The [NSLU2 J2 pinout](https://www.rigacci.org/wiki/doku.php/doc/appunti/hardware/nslu2#serial_port_pinout) is pin 2 = board RX (adapter TX), pin 3 = board TX (adapter RX), pin 4 = ground, and pin 1 = 3.3 V (leave unconnected). Use a 3.3 V TTL adapter with adapter VCC disconnected. In PuTTY set **115200, 8N1, Flow control = None** and enable **Session → Logging → All session output** with a new filename. [PuTTY serial settings](https://the.earth.li/~sgtatham/putty/0.81/htmldoc/Chapter4.html)

Use the locally saved delayed-catch helper from [PR #6](https://github.com/fantuz/NSLU2-revival/pull/6). Run it interactively through `tee` from the Linux repo root, before powering on:

```sh
cd ~/NSLU2-revival
mkdir -p out/diagnostics
(set -o pipefail; python3 -u scripts/catch-redboot-delayed.py --timeout 90 --expect-source 192.168.0.2 --console 2>&1 | tee "out/diagnostics/redboot-serial-v2-$(date +%Y%m%d-%H%M%S).log")
```

At `console>`, load the cpio first and the kernel last:

```text
load -r -b 0x01d00000 -h 192.168.0.2 nslu2-serial-v2-initramfs.cpio
cksum -b 0x01d00000 -l 0x0002df60
load -r -b 0x01000000 -h 192.168.0.2 nslu2-serial-v2-kernel.bin
cksum -b 0x01000000 -l 0x002fee67
```

Proceed only if RedBoot prints `1836557800 188256` and `2445685284 3141223`. Then run:

```text
exec 0x01000000
```

Expect Linux 6.12 boot lines followed by `NSLU2_SERIAL_READY_V2: waiting for serial command`. There should be no automatic prompt or memory dump. With adapter TX attached and PuTTY flow control **None**, type `shell` and Enter once; if no response, try a fresh `shell` followed by Ctrl+J. A single `NSLU2#` prompt would establish bidirectional serial. Run `uname -a` as a read-only shell check; `exit` should return to the waiting marker without a prompt flood.

If input does not work, keep the serial log. A powered-off adapter loopback test can isolate the PC transmit path: with the adapter detached from J2, connect adapter TX to adapter RX, set PuTTY local echo Off and flow control None, and type a few characters. Received characters should appear once. Remove the loopback and verify that adapter TX idles near +3.3 V relative to ground before reconnecting it to board J2 pin 2. Do not connect 5 V, RS-232 levels, or adapter VCC to J2.
