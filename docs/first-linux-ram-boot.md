# First Linux boot from RAM and a spare USB key

**Status:** planned, not yet run. The [raw OpenWrt kernel has been loaded and checksummed in RedBoot RAM](../tests/tftp-ram-transfer-2026-12-08.md). The [matching USB root filesystem](../tests/usb-rootfs-prep-2026-12-08.md) is on an unmounted ext4 spare key, and its archived NSLU2 network rule selects DHCP. This procedure leaves NSLU2 flash unchanged.

Direct `exec` from this OEM RedBoot to the extracted Linux zImage is an experiment. The [published 2025 NSLU2 boot](https://dflund.se/~triad/krad/linksys-nslu2/) used its APEX-wrapped factory firmware and ext4 USB root filesystem; it did not establish that a raw zImage boots directly from this particular RedBoot. A failed `exec` without serial output will not identify the failure stage.

## Prepare the physical network and key

1. At the halted `RedBoot>` prompt with no USB attached, remove NSLU2 power. RAM contents will be lost; the filesystem is not mounted. Keep the original USB device aside.
2. While power is off, insert the **spare** ext4 key into the NSLU2 USB port nearest the power connector. Do not use a hub for this first boot. The kernel's appended device tree expects `root=/dev/sda1 rw rootwait`.
3. Connect the NSLU2, the Linux TFTP host's Ethernet port, and the home router's LAN port to **one Ethernet switch** before powering on. The router's DHCP server stays active on `192.168.2.0/24`. The host retains `192.168.0.2/24` on its Ethernet port for RedBoot, without a new gateway; the NSLU2's RedBoot uses `192.168.0.1`. After Linux takes over, the USB root filesystem's DHCP client should obtain `192.168.2.x`. A direct NSLU2-to-host cable with the host reaching the router only over Wi-Fi will not pass the NSLU2's DHCP broadcast to that router.
4. Check that the host still has `192.168.0.2` on the switch-facing interface and that the TFTP server is serving the same file. The [transfer-only playbook](tftp-boot.md) gives the server and client commands. Keep the server running. The raw kernel SHA-256 must remain `a4dde8bab2dec277bdc8717b0576f7a9a033d079dd7f7443117a18a805e5e0d9`.

The [published image author](https://dflund.se/~triad/krad/linksys-nslu2/) says this root filesystem uses DHCP and disables its own `odhcpd`, `dnsmasq`, and firewall. The actual archived [`02_network` rule](../tests/usb-rootfs-prep-2026-12-08.md) has `linksys,nslu2` use DHCP on `eth0`. Missing `/etc/config/network` on the fresh key is expected: OpenWrt's [boot script](https://github.com/openwrt/openwrt/blob/53b213b99b9ff801336a44354b9f163847b2a13b/package/base-files/files/etc/init.d/boot) invokes [`config_generate`](https://github.com/openwrt/openwrt/blob/53b213b99b9ff801336a44354b9f163847b2a13b/package/base-files/files/bin/config_generate) to create it.

## Catch RedBoot and boot the RAM image

With the key inserted and TFTP ready, run the [catch helper](network-redboot.md) **before** powering on:

```sh
python3 scripts/catch-redboot.py --timeout 90
```

Power on normally, without holding Reset. Confirm `inventory>` appears; if it does, type `quit`. Reconnect from the same host with `telnet 192.168.0.1 9000`. At `RedBoot>`, repeat the verified load and checksum:

```text
load -r -b 0x01000000 -h 192.168.0.2 openwrt-raw-kernel.bin
cksum -b 0x01000000 -l 0x002fee23
```

Proceed only if RedBoot reports the raw file loaded and `POSIX cksum = 970996322 3141155`. Then the candidate Linux handoff is:

```text
exec
```

RedBoot's [`exec` documentation](https://ecos.sourceware.org/docs-latest/redboot/exec-command.html) uses the last loaded image's base, and an [IXP4xx example](https://doc.ecoscentric.com/ref/arm-ixp4xx-cf-ide.html) loads a raw zImage and issues plain `exec`. This does not prove that the NSLU2's 32 MiB RAM and this zImage's decompressor will succeed. Do not substitute `go`, `boot`, `upgrade`, or any `fis` flash command. Do not assume `exec -c` overrides the appended device-tree root arguments.

## Observe and stop

After `exec`, the RedBoot Telnet connection may close without Linux console output. Check the home router's DHCP lease list for the NSLU2's MAC address and a new `192.168.2.x` address. Allow several minutes for first boot. If a lease appears, try `ssh root@<leased-address>` and record `uname -a`, `/proc/cmdline`, `/proc/mounts`, `/proc/meminfo`, and the network address in the [boot session template](../tests/boot-session-template.md). If SSH works, shut down cleanly with `sync; poweroff` and wait for the board to stop before removing the key.

If there is no lease or SSH access, do not interpret that alone as a failed kernel: the bootloader handoff, decompression, USB root mount, userspace, or Ethernet setup may have stopped. A 3.3 V serial adapter is the best way to distinguish them. Do not assume the front power button cleanly shuts down this OpenWrt root filesystem; a button handler has not been verified. Any forced power removal in that state can leave the **spare** ext4 key dirty, so keep the original key detached and inspect the spare on the Linux host before retrying.
