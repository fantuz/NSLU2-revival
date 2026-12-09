# NSLU2 DHCP RAM network probe

**Status (2026-12-09):** The first hardware run booted Linux 6.12.33 and repeatedly printed `NSLU2_NET_HEARTBEAT: 192.168.0.77`. This proves that the RAM userspace stayed alive and selected the static fallback after the DHCP attempt. The Linux host then received three ping replies at about 0.5 ms, opened TCP port 2323 successfully, and learned the neighbor entry; `STALE` after the probe is normal ARP cache aging. The PuTTY log lost the intervening one-shot token and listener lines, so token-gated shell access alone remains pending; the network path is not yet fully qualified. The hardened probe now repeats the boot-local token and live listener state in every serial heartbeat.

Neither TFTP file is a flash image. Do not use RedBoot `fis erase`, `fis write`, `upgrade`, or any other flash command. Leave both USB ports empty for the first trial. Keep the original Debian USB device aside.

## Why the firmware is included

The NSLU2 device tree enables Ethernet on **NPE-B**. Linux's ixp4xx Ethernet driver calls `npe_load_firmware()` when `eth0` is first opened. The minimal serial initramfs had no NPE firmware or network setup. This network builder extracts only `/lib/firmware/NPE-B` from the [published NSLU2 OpenWrt rootfs](https://dflund.se/~triad/krad/linksys-nslu2/), after checking that archive's SHA-256. The extracted firmware's SHA-256 is `124022441a9e0189dcfb507044c571f5eb9d7bc5bdb42390468513f30fb396fb`. Its role follows the [OpenWrt NSLU2 package list](https://github.com/openwrt/openwrt/blob/main/target/linux/ixp4xx/image/Makefile#L818-L842) and the [Linux 6.12 Ethernet driver](https://github.com/torvalds/linux/blob/v6.12/drivers/net/ethernet/xscale/ixp4xx_eth.c#L1239-L1250).

The root filesystem also carries `/dev/ptmx` (character device 5:2) and `/dev/pts`. The published kernel has `CONFIG_UNIX98_PTYS=y`, while its `CONFIG_DEVTMPFS` is disabled, so these nodes must already be in the cpio. `/init` mounts devpts before starting Telnet. It never waits for serial input.

## Network and token

RedBoot still uses `192.168.0.1`; the Linux TFTP host remains `192.168.0.2`. After `exec 0x01000000`, this image first tries DHCP on `eth0` for at most 20 seconds. On a home network with DHCP, expect a lease in `192.168.2.0/24`. The serial output shows `NSLU2_NET_DHCP_BOUND` and `NSLU2_NET_DHCP_OK` with the exact IP. The one-shot diagnostic client exits after acquiring its lease and does not renew it.

If no DHCP lease arrives, the image assigns `192.168.0.77/24`. The Linux host at `192.168.0.2` can then reach it. The serial output shows `NSLU2_NET_STATIC_FALLBACK` and a kernel diagnostic excerpt. There is no default gateway in fallback mode.

Telnet listens on the selected IP, port `2323`. A fresh token generated from the kernel random UUID source is printed as `NSLU2_NET_TOKEN` on **serial output** and saved in RAM for the login script. Every later heartbeat repeats that same boot-local token together with the listener's current process state, so a dropped one-shot serial line no longer forces an immediate reboot. The token is never emitted by a network service; enter it only at the Telnet prompt. Telnet still sends the token and commands in clear text, so run this only on a trusted local network and power off the RAM probe after the trial.

## Build and download

The [network workflow](../.github/workflows/build-network-ram-probe.yml) downloads and verifies the exact published kernel/rootfs pair, compiles static ARM big-endian BusyBox, checks applets and the login prompt/token flow with QEMU, compares the cpio NPE-B byte-for-byte with the source archive, verifies the cpio device node, and saves SHA-256 plus POSIX checksums. Its [hardened successful artifact](https://github.com/fantuz/NSLU2-revival/actions/runs/48231094105/artifacts/16250406259) is named `nslu2-dhcp-network-ram-probe`. It supersedes run 48225503966 because that image printed the token and listener state only once; earlier runs 48224060597 and 48224277541 were already superseded.

| RAM file | Load address | Length | SHA-256 | POSIX `cksum` |
| --- | --- | --- | --- | --- |
| `nslu2-network-initramfs.cpio` | `0x01d00000` | 261,956 bytes (`0x0003ff44`) | `97e1edf65ebb995514011f104d2c0ec97038c18d64824cda096e17d70a5fd0f4` | `527311030 261956` |
| `nslu2-network-kernel.bin` | `0x01000000` | 3,141,223 bytes (`0x002fee67`) | `63d76dbb0bb4248e031c51a96ab412390ddd14c28794181d2e26a11c37f47bfc` | `1445068274 3141223` |

From the Linux repository clone:

```sh
mkdir -p out/network-trial
gh run download 48231094105 -R fantuz/NSLU2-revival \
  -n nslu2-dhcp-network-ram-probe -D out/network-trial
cd out/network-trial/network-probe
sha256sum -c sha256.txt
printf '%s  %s\n' 97e1edf65ebb995514011f104d2c0ec97038c18d64824cda096e17d70a5fd0f4 nslu2-network-initramfs.cpio | sha256sum -c -
printf '%s  %s\n' 63d76dbb0bb4248e031c51a96ab412390ddd14c28794181d2e26a11c37f47bfc nslu2-network-kernel.bin | sha256sum -c -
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

Start the working Ethernet RedBoot catch helper on the Linux host before powering on the NSLU2. At its `console>` prompt, load the cpio first, then the kernel. The exact hexadecimal lengths from the successful CI manifest are included:

```text
load -r -b 0x01d00000 -h 192.168.0.2 nslu2-network-initramfs.cpio
cksum -b 0x01d00000 -l 0x0003ff44
load -r -b 0x01000000 -h 192.168.0.2 nslu2-network-kernel.bin
cksum -b 0x01000000 -l 0x002fee67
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

The console also labels the eth0 MAC address, carrier, and operstate. A recovery line repeats about every 30 seconds while PID 1 remains alive: `NSLU2_NET_HEARTBEAT: IP listener=listening|dead port=2323 token=UUID`. This line is serial-only. If `ETH0_FAILED`, `DEVPTS_FAILED`, `TOKEN_FAILED`, or `TELNET_FAILED` appears, preserve the complete PuTTY log and do not treat the probe as a success.

On a host that can reach the serial-reported Linux IP:

```sh
ping -c 3 -W 1 LINUX_IP
nc -vz -w 3 LINUX_IP 2323
telnet LINUX_IP 2323
```

Enter the serial-reported token. The login script prints `NSLU2_NET_LOGIN_ACCEPTED` before opening the shell. At `NSLU2-net#`, try `uname -a`, `ifconfig eth0`, and `cat /proc/meminfo`. This is a disposable root shell in RAM. `exit` closes only that Telnet session. To end the experiment, power off the NSLU2; there is no USB filesystem mounted and no flash write from this procedure.

## Limits

The CI checks source hashes, binary architecture, applets, cpio layout, and RAM address bounds. The first hardware run proved the RAM userspace and static-fallback heartbeat on the board, but it did not preserve the earlier NPE/PTY/listener markers. Host ping and TCP port 2323 have now been observed. Token-gated Telnet login still requires the hardened serial heartbeat before the network path is accepted. The fallback address is usable only from a host on `192.168.0.0/24`. If DHCP succeeds, use the serial-reported lease instead of RedBoot's old `192.168.0.1` address.
