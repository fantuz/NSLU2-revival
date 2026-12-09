# NSLU2 DHCP RAM network probe

**Status (2026-12-09):** The serial-v2 RAM image reached `NSLU2_SERIAL_READY_V2`, but the PuTTY capture then showed blank received lines and no usable input. A serial shell has **not** been established. This separate probe uses the same published Linux 6.12.33 kernel with a new RAM-only BusyBox root filesystem. It attempts DHCP, falls back to a static address, and starts a short-lived diagnostic Telnet shell. A CI build and a board trial are required before calling it working.

Neither TFTP file is a flash image. Do not use RedBoot `fis erase`, `fis write`, `upgrade`, or any other flash command. Leave both USB ports empty for the first trial. Keep the original Debian USB device aside.

## Why the firmware is included

The NSLU2 device tree enables Ethernet on **NPE-B**. Linux's ixp4xx Ethernet driver calls `npe_load_firmware()` when `eth0` is first opened. The minimal serial initramfs had no NPE firmware or network setup. This network builder extracts only `/lib/firmware/NPE-B` from the [published NSLU2 OpenWrt rootfs](https://dflund.se/~triad/krad/linksys-nslu2/), after checking that archive's SHA-256. The extracted firmware's SHA-256 is `124022441a9e0189dcfb507044c571f5eb9d7bc5bdb42390468513f30fb396fb`. Its role follows the [OpenWrt NSLU2 package list](https://github.com/openwrt/openwrt/blob/main/target/linux/ixp4xx/image/Makefile#L818-L842) and the [Linux 6.12 Ethernet driver](https://github.com/torvalds/linux/blob/v6.12/drivers/net/ethernet/xscale/ixp4xx_eth.c#L1239-L1250).

The root filesystem also carries `/dev/ptmx` (character device 5:2) and `/dev/pts`. The published kernel has `CONFIG_UNIX98_PTYS=y`, while its `CONFIG_DEVTMPFS` is disabled, so these nodes must already be in the cpio. `/init` mounts devpts before starting Telnet. It never waits for serial input.

## Network and token

RedBoot still uses `192.168.0.1`; the Linux TFTP host remains `192.168.0.2`. After `exec 0x01000000`, this image first tries DHCP on `eth0` for at most 20 seconds. On a home network with DHCP, expect a lease in `192.168.2.0/24`. The serial output shows `NSLU2_NET_DHCP_BOUND` and `NSLU2_NET_DHCP_OK` with the exact IP. The one-shot diagnostic client exits after acquiring its lease and does not renew it.

If no DHCP lease arrives, the image assigns `192.168.0.77/24`. The Linux host at `192.168.0.2` can then reach it. The serial output shows `NSLU2_NET_STATIC_FALLBACK`. There is no default gateway in fallback mode.

Telnet listens on the selected IP, port `2323`. A fresh token generated from the kernel random UUID source is printed as `NSLU2_NET_TOKEN` on **serial output** and saved in RAM for the login script. Enter that token at the Telnet prompt. Keep the PuTTY log because the token may scroll off screen. Telnet sends the token and commands in clear text; run this only on a trusted local network, and power off the RAM probe after the trial.

## Build and download

The [network workflow](../.github/workflows/build-network-ram-probe.yml) downloads and verifies the exact published kernel/rootfs pair, compiles static ARM big-endian BusyBox, checks applets with QEMU, compares the cpio NPE-B byte-for-byte with the source archive, verifies the cpio device node, and saves SHA-256 plus POSIX checksums. Its artifact is named `nslu2-dhcp-network-ram-probe`. Use a **completed, successful** workflow run; a failed run's partial artifact is not bootable.

From the Linux repository clone, replace `RUN_ID` with that successful run:

```sh
mkdir -p out/network-trial
gh run download RUN_ID -R fantuz/NSLU2-revival \
  -n nslu2-dhcp-network-ram-probe -D out/network-trial
cd out/network-trial/network-probe
sha256sum -c sha256.txt
cat posix-cksum.txt
cat manifest.txt
```

Both `sha256sum` checks must say `OK`. Compare the printed POSIX checksum values and file lengths to the successful CI log and to RedBoot's `cksum` after TFTP. Copy only the two named RAM files to the existing TFTP directory:

```sh
sudo install -m 0644 nslu2-network-initramfs.cpio /srv/tftp/
sudo install -m 0644 nslu2-network-kernel.bin /srv/tftp/
```

## Boot and observe

Power off before changing wires. For this trial, use **receive-only serial**: NSLU2 J2 pin 3 to the 3.3 V USB-UART adapter RX, J2 pin 4 to adapter GND. Keep adapter TX and VCC disconnected. PuTTY: 115200, 8N1, flow control **None**, and **Session → Logging → All session output** to a new file. Do not type in PuTTY.

Start the working Ethernet RedBoot catch helper on the Linux host before powering on the NSLU2. At its `console>` prompt, load the cpio first, then the kernel. Use the exact hexadecimal file lengths from the successful CI manifest:

```text
load -r -b 0x01d00000 -h 192.168.0.2 nslu2-network-initramfs.cpio
cksum -b 0x01d00000 -l 0xCPIO_LENGTH
load -r -b 0x01000000 -h 192.168.0.2 nslu2-network-kernel.bin
cksum -b 0x01000000 -l 0xKERNEL_LENGTH
exec 0x01000000
```

Proceed to `exec` only after both RedBoot POSIX checksums and lengths match the successful CI artifact. The kernel should print Linux 6.12.33 and then:

```text
NSLU2_NET_INIT: RAM userspace reached; serial is output only
NSLU2_NET_DEVPTS_OK
NSLU2_NET_ETH0_UP
NSLU2_NET_DHCP_BOUND: ip=...  (or NSLU2_NET_STATIC_FALLBACK: 192.168.0.77/24)
NSLU2_NET_TOKEN: ...
NSLU2_NET_LISTENING: ...:2323
```

`NSLU2_NET_HEARTBEAT` repeats about every 30 seconds while PID 1 remains alive. If `ETH0_FAILED`, `DEVPTS_FAILED`, `TOKEN_FAILED`, or `TELNET_FAILED` appears, preserve the complete PuTTY log and do not treat the probe as a success.

On a host that can reach the serial-reported Linux IP:

```sh
ping -c 3 -W 1 LINUX_IP
nc -vz -w 3 LINUX_IP 2323
telnet LINUX_IP 2323
```

Enter the serial-reported token. At `NSLU2-net#`, try `uname -a`, `ifconfig eth0`, and `cat /proc/meminfo`. This is a disposable root shell in RAM. `exit` closes only that Telnet session. To end the experiment, power off the NSLU2; there is no USB filesystem mounted and no flash write from this procedure.

## Limits

The CI checks source hashes, binary architecture, applets, cpio layout, and RAM address bounds. It cannot prove the board's PHY link, DHCP reply, NPE firmware startup, PTY mount, or Telnet login. Those require this first hardware trial. The fallback address is usable only from a host on `192.168.0.0/24`. If DHCP succeeds, use the serial-reported lease instead of RedBoot's old `192.168.0.1` address.
