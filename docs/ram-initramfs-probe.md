# Experimental RAM-only initramfs LED probe

**Status:** offline build and validation passed. In the first NSLU2 hardware attempt, both RedBoot RAM checksums matched, but the old blinking orange/red status LED pattern and dark disk LEDs persisted after `exec`; the expected LED marker did not appear. Kernel entry and `/init` execution remain unconfirmed. See the [hardware test log](https://github.com/fantuz/NSLU2-revival/blob/main/tests/ram-initramfs-probe-first-boot-2026-12-08.md). This procedure writes **nothing to NSLU2 flash** and uses **no USB key**. It is a way to distinguish a kernel or RAM-userspace failure from the unresolved USB-root failure when no serial adapter is available.

The [CI build](https://github.com/fantuz/NSLU2-revival/actions/runs/48057236310) produced an [artifact](https://github.com/fantuz/NSLU2-revival/actions/runs/48057236310/artifacts/16166023112) containing `mini-initramfs.cpio`, `openwrt-ram-init-kernel.bin`, `manifest.txt`, `cpio-list.txt`, and `posix-cksum.txt`. The inputs were the previously verified 2025 OpenWrt raw NSLU2 kernel and the static big-endian [LED mini rootfs](mini-rootfs.md). The newc cpio is **uncompressed** because this kernel has `CONFIG_BLK_DEV_INITRD=y` but no `CONFIG_RD_*` decompressors. Its `/init` is the mini rootfs's LED-aware init script. The patched appended device tree supplies `linux,initrd-start` and `linux,initrd-end`; RedBoot's `exec -r/-s` ATAG route is not used because `CONFIG_ARM_ATAG_DTB_COMPAT` is disabled. [Pinned kernel config](https://github.com/openwrt/openwrt/blob/53b213b99b9ff801336a44354b9f163847b2a13b/target/linux/ixp4xx/config-6.12), [generic config](https://github.com/openwrt/openwrt/blob/53b213b99b9ff801336a44354b9f163847b2a13b/target/linux/generic/config-6.12)

The kernel tries `/init` from initramfs before the normal root-device mount; it calls `prepare_namespace()` only when `/init` is unavailable. Thus the original device-tree `root=/dev/sda1 rootwait` should not wait for USB when this cpio has unpacked successfully. [Linux v6.12 `init/main.c`](https://kernel.googlesource.com/pub/scm/linux/kernel/git/stable/linux/+/refs/tags/v6.12/init/main.c)

## Measured bounds and exact files

| Item | Value |
| --- | --- |
| Decompressed XZ kernel `Image` | 11,038,520 bytes, placed by ARM `AUTO_ZRELADDR` at approximately `0x00008000–0x00a8ef37` on this zero-based RAM board |
| Extra guard after measured `Image` | 2 MiB, ending `0x00c8ef37` before the zImage at `0x01000000` |
| Patched kernel | 3,141,223 bytes at `0x01000000–0x012fee66`; SHA-256 `ee904e2d2100f65902b3425da7777a09e56b2befca66efc91f1ed92184b2890d`; POSIX `cksum` `3039644732 3141223` |
| Uncompressed cpio | 186,312 bytes at `0x01d00000–0x01d2d7c7`; SHA-256 `adf1b9c30323ce6006d34b6a23b6e7ac885bd1b9f00dadeae1222e6c7294829b`; POSIX `cksum` `389757106 186312` |
| RedBoot-reported free RAM ceiling | `0x01ff3000`; both load ranges are below it |

The builder [checks these ranges](../scripts/make-ram-probe.py) and CI also listed the cpio with `cpio -it`, confirming `init`, `bin/sh`, and `dev/console`. ARM zImage relocation depends on overlap with the decompressed kernel; these measured regions do not overlap. [How ARM32 Linux decompresses](https://people.kernel.org/linusw/how-the-arm32-linux-kernel-decompresses). These offline checks **do not prove hardware success**.

## Download and verify on the Linux TFTP host

From the cloned repository, with GitHub CLI authentication if necessary:

```sh
mkdir -p out/ram-initramfs-probe
gh run download 48057236310 -R fantuz/NSLU2-revival \
  -n nslu2-experimental-ram-initramfs-probe -D out/ram-initramfs-probe
cd out/ram-initramfs-probe
printf '%s  %s\n' adf1b9c30323ce6006d34b6a23b6e7ac885bd1b9f00dadeae1222e6c7294829b mini-initramfs.cpio | sha256sum -c -
printf '%s  %s\n' ee904e2d2100f65902b3425da7777a09e56b2befca66efc91f1ed92184b2890d openwrt-ram-init-kernel.bin | sha256sum -c -
cksum mini-initramfs.cpio openwrt-ram-init-kernel.bin
```

The SHA-256 checks must both say `OK`, and `cksum` must match the table above. These are **new** checksums; the original unpatched kernel's `970996322` is not expected for this modified kernel. If `gh` is unavailable, download the artifact ZIP from the CI page, extract its contents into `out/ram-initramfs-probe`, and run the same checks.

Copy the checked files into the existing TFTP root, while the original published kernel stays separately available:

```sh
sudo install -m 0644 mini-initramfs.cpio /srv/tftp/mini-initramfs.cpio
sudo install -m 0644 openwrt-ram-init-kernel.bin /srv/tftp/openwrt-ram-init-kernel.bin
```

Keep the existing TFTP server bound to host `192.168.0.2:69`. No DHCP server or router is needed after RedBoot, because the mini init does not configure Ethernet. A direct NSLU2-to-host Ethernet link or isolated switch works for TFTP.

## Load into RAM, then observe

With NSLU2 power **off**, remove all USB keys; preserve the original key separately. Start `python3 scripts/catch-redboot.py --timeout 90` **before** powering on. At `inventory>`, type `quit`; reconnect with `telnet 192.168.0.1 9000`.

Load the **cpio first**, then the **kernel last**. This makes plain `exec` use the last loaded kernel image rather than the cpio:

```text
load -r -b 0x01d00000 -h 192.168.0.2 mini-initramfs.cpio
cksum -b 0x01d00000 -l 0x0002d7c8
load -r -b 0x01000000 -h 192.168.0.2 openwrt-ram-init-kernel.bin
cksum -b 0x01000000 -l 0x002fee67
```

The first RedBoot result must be `POSIX cksum = 389757106 186312`; the second must be `POSIX cksum = 3039644732 3141223`. The load ranges must match the table. **Do not `exec` if either check differs.** If both match, the experimental handoff is:

```text
exec
```

Allow a few minutes. The positive marker is **red status LED steady on plus both green disk LEDs steady on**. That would show this kernel entered the external RAM initramfs and executed `/init` without USB. The mini init intentionally produces no DHCP or SSH, so network silence is expected. A continuing orange/red heartbeat and dark disk LEDs is inconclusive: the handoff, DTB initrd properties, archive unpack, or init execution could have failed. In that case a 3.3 V serial log remains the decisive next step. Do not move USB devices or use flash-write commands during this test.

