# Experimental RAM-only serial-shell probe

**Status (2026-12-09):** The first probe booted Linux 6.12.33 on an NSLU2 using `exec 0x01000000`. BusyBox reached userspace before the spare USB key enumerated. Its old `/init` then flooded the serial console with repeated `NSLU2#` prompts. The [hardware record](../tests/ram-boot-2026-12-09.md) separates those observations from the still unverified USB-root and network behavior. This revised probe makes the serial shell opt-in. Its [CI build](https://github.com/fantuz/NSLU2-revival/actions/runs/48215009950) passed. A later RAM boot printed `NSLU2_SERIAL_READY` and remained running with no further serial output for about one minute, confirming `/init` ran without the former prompt flood. Interactive shell, USB-root mounting, and network behavior remain unverified.

These files are **RAM-only test inputs, never flash images**. The original USB key and flash firmware are left alone. For an isolated RAM-only trial, power off and detach both USB keys.

The [new rootfs build](https://github.com/fantuz/NSLU2-revival/actions/runs/48214715862) contains static big-endian BusyBox 1.37.0 with `setsid`. Its `/init` prints `NSLU2_SERIAL_READY` once and waits on `/dev/ttyS0` for the exact command `shell`. A missing or closed serial input no longer restarts a shell. The interactive shell, when requested, gets `/dev/ttyS0` as its controlling tty instead of `/dev/console`, following [BusyBox's init and job-control guidance](https://busybox.net/FAQ.html#job_control). With board TX and ground connected to a receive-only adapter, **the ready line is expected but no `NSLU2#` prompt is expected**.

The cpio is uncompressed because the published OpenWrt kernel enables initrd support but lacks `CONFIG_RD_*` decompressors. The patched appended device tree provides `linux,initrd-start` and `linux,initrd-end`. RedBoot's ATAG `exec -r/-s` route is not used. The kernel tries `/init` before mounting the `root=/dev/sda1` device from its command line; seeing this shell before USB enumeration supports that the cpio was used. [Linux v6.12 init sequence](https://kernel.googlesource.com/pub/scm/linux/kernel/git/stable/linux/+/refs/tags/v6.12/init/main.c)

## Measured files and load windows

The [artifact](https://github.com/fantuz/NSLU2-revival/actions/runs/48215009950/artifacts/16242985844) contains the two boot files plus a manifest, cpio listing, and POSIX checksums.

| File | RAM load and size | SHA-256 | POSIX `cksum` |
| --- | --- | --- | --- |
| `mini-initramfs.cpio` | `0x01d00000–0x01d2dd27`, 187,688 bytes (`0x0002dd28`) | `fadf78c42074f244ae79f081ee6b15b0e8b1515f0962fbd5f89f55108bc6a284` | `3017747530 187688` |
| `openwrt-ram-init-kernel.bin` | `0x01000000–0x012fee66`, 3,141,223 bytes (`0x002fee67`) | `980e167c1b7a788843d115ed54a21d431d46a8ebb884706303873ba049aca364` | `2779903045 3141223` |

The decompressed kernel Image is 11,038,520 bytes. Its measured placement plus a 2 MiB guard stays below the compressed kernel loaded at `0x01000000`; the cpio stays below RedBoot's reported free-RAM ceiling `0x01ff3000`. The [builder](../scripts/make-ram-probe.py) enforces these bounds. The previous probe's checksums `389757106` and `3039644732` are **not** valid for these revised files.

## Download and check on the Linux TFTP host

From the repository clone:

```sh
mkdir -p out/ram-serial-probe
gh run download 48215009950 -R fantuz/NSLU2-revival \
  -n nslu2-experimental-ram-initramfs-probe -D out/ram-serial-probe
cd out/ram-serial-probe
printf '%s  %s\n' fadf78c42074f244ae79f081ee6b15b0e8b1515f0962fbd5f89f55108bc6a284 mini-initramfs.cpio | sha256sum -c -
printf '%s  %s\n' 980e167c1b7a788843d115ed54a21d431d46a8ebb884706303873ba049aca364 openwrt-ram-init-kernel.bin | sha256sum -c -
cksum mini-initramfs.cpio openwrt-ram-init-kernel.bin
sudo install -m 0644 mini-initramfs.cpio /srv/tftp/mini-initramfs.cpio
sudo install -m 0644 openwrt-ram-init-kernel.bin /srv/tftp/openwrt-ram-init-kernel.bin
```

Both SHA-256 checks must report `OK`, and `cksum` must match the table. Keep the known-working TFTP service on host `192.168.0.2:69`. The probe itself makes no DHCP request.

## RedBoot RAM trial

Power off the NSLU2 before removing the spare USB key. Keep the original Debian key aside. Use the delayed-catch helper from [PR #6](https://github.com/fantuz/NSLU2-revival/pull/6) if saved locally as `scripts/catch-redboot-delayed.py`:

```sh
python3 scripts/catch-redboot-delayed.py --timeout 90 --expect-source 192.168.0.2 --console
```

Start it before power-on. At `console>`, load the **cpio first** and **kernel last**:

```text
load -r -b 0x01d00000 -h 192.168.0.2 mini-initramfs.cpio
cksum -b 0x01d00000 -l 0x0002dd28
load -r -b 0x01000000 -h 192.168.0.2 openwrt-ram-init-kernel.bin
cksum -b 0x01000000 -l 0x002fee67
```

The checksums must read `3017747530 187688` and `2779903045 3141223`, respectively. If both match, use the entry point that succeeded on hardware:

```text
exec 0x01000000
```

Watch serial at 115200 8N1. Linux 6.12 boot lines should lead to a single `NSLU2_SERIAL_READY` line. The probe does not start SSH or network service. A quiet serial console after that line is expected while adapter TX remains disconnected.

For an interactive shell in a later trial, power off before adding **adapter TX → NSLU2 J2 pin 2**. Keep **NSLU2 J2 pin 3 → adapter RX** and **J2 pin 4 → adapter GND**, with adapter VCC disconnected. Reboot the same RAM probe; after the ready line, type `shell` and Enter in the serial terminal. A shell prompt should appear once. If it exits, `/init` returns to waiting for `shell` rather than spawning prompts repeatedly.

## Serial input check

The ready line proves board TX → adapter RX is working; it does not test the other direction. This init waits for the exact lowercase `shell` line before printing a prompt. PuTTY local echo may be off, so typed letters might not appear until the NSLU2 receives them. First try `shell` followed by Enter. If that gives no prompt, send a fresh `shell` followed by **Ctrl+J** (line feed), which avoids a possible carriage-return translation problem.

In PuTTY **Connection → Serial**, use 115200 baud, 8 data bits, no parity, 1 stop bit, and **Flow control = None**. RTS/CTS or DSR/DTR can prevent PC-to-board transmission when only TX, RX, and ground are connected. [PuTTY serial settings](https://the.earth.li/~sgtatham/putty/0.81/htmldoc/Chapter4.html)

The [NSLU2 J2 pinout](https://www.rigacci.org/wiki/doku.php/doc/appunti/hardware/nslu2#serial_port_pinout) is pin 2 = board RX (adapter TX), pin 3 = board TX (adapter RX), pin 4 = ground, and pin 1 = 3.3 V (leave unconnected). If input still fails, power off before changing leads. With the adapter detached from the board, short **adapter TX to adapter RX** for a host-side loopback check; with PuTTY local echo off, typed characters should return to the window. Before connecting adapter TX to J2 pin 2, confirm that its idle level relative to ground is approximately +3.3 V TTL, not 5 V or PC RS-232 voltage. Do not connect adapter VCC.
