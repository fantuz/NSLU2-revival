# NSLU2 DHCP RAM network probe

**Status (2026-12-09):** The first hardware run booted Linux 6.12.33, reached static fallback, passed ping and TCP 2323, then exposed a missing-devpts PTY defect. The PTY-corrected probe has now succeeded on hardware: devpts and `/dev/ptmx -> pts/ptmx` were present, NPE-B loaded, `eth0` linked at 100 Mb/s full duplex, router DHCP assigned `192.168.2.106/24`, and the probe reported a listener on `192.168.2.106:2323`. The boot-local token value is intentionally absent from the repository, and token-gated board login is still pending. On this same unit Linux reported `96:9b:b5:12:76:19`, not RedBoot's `00:14:bf:62:ce:c2`; the MAC discrepancy remains unresolved.

Neither TFTP file is a flash image. Do not use RedBoot `fis erase`, `fis write`, `upgrade`, or any other flash command. Leave both USB ports empty for the first trial. Keep the original Debian USB device aside.

## Why the firmware is included

The NSLU2 device tree enables Ethernet on **NPE-B**. Linux's ixp4xx Ethernet driver calls `npe_load_firmware()` when `eth0` is first opened. The minimal serial initramfs had no NPE firmware or network setup. This network builder extracts only `/lib/firmware/NPE-B` from the [published NSLU2 OpenWrt rootfs](https://dflund.se/~triad/krad/linksys-nslu2/), after checking that archive's SHA-256. The extracted firmware's SHA-256 is `124022441a9e0189dcfb507044c571f5eb9d7bc5bdb42390468513f30fb396fb`. Its role follows the [OpenWrt NSLU2 package list](https://github.com/openwrt/openwrt/blob/main/target/linux/ixp4xx/image/Makefile#L818-L842) and the [Linux 6.12 Ethernet driver](https://github.com/torvalds/linux/blob/v6.12/drivers/net/ethernet/xscale/ixp4xx_eth.c#L1239-L1250).

The published kernel has `CONFIG_UNIX98_PTYS=y` but no devtmpfs. The corrected root filesystem therefore carries `/dev/ptmx -> pts/ptmx` and `/dev/pts`; `/init` mounts devpts with `gid=5,mode=620,ptmxmode=0666` before starting Telnet. BusyBox is built with `CONFIG_FEATURE_DEVPTS=y`. CI starts Telnet on a real devpts mount, supplies the token, and executes a shell marker through the allocated PTY. `/init` never waits for serial input.

## Network and token

### Recommended home-LAN topology

The RAM probe is a DHCP **client**, not a DHCP server. On the normal home LAN, keep the router as the only authoritative DHCP service. A reservation is optional and should be used only after the MAC Linux actually presents has been identified and shown stable across boots. In the corrected hardware run, Linux used locally administered `96:9b:b5:12:76:19` while RedBoot on the same unit reported `00:14:bf:62:ce:c2`; do not assume the RedBoot address is the DHCP-client address. The Linux address's stability has not yet been established, so the current procedure relies on the router-assigned lease and does not require a reservation.

RedBoot and the booted Linux system can use different subnets on the same Ethernet segment:

- RedBoot remains static at `192.168.0.1`.
- The Linux TFTP host keeps its normal `192.168.2.x` address and also carries `192.168.0.2/24` as a secondary address.
- After `exec`, the RAM probe broadcasts DHCP and the router assigns a leased `192.168.2.x` address.
- The host must provide TFTP only. Do not run a second DHCP server on the home LAN.

Choose the host's layer-3 LAN interface, then add the recovery address. If a physical Ethernet device is enslaved to a bridge, select the bridge (for example `br0`), not the enslaved port. For a tagged recovery LAN, select the VLAN interface (for example `enp1s0.2`).

```sh
nslu2_l3=enp1s0
ip -d link show dev "$nslu2_l3"
ip -br -4 addr show dev "$nslu2_l3"
sudo ip addr add 192.168.0.2/24 dev "$nslu2_l3"
ip -br -4 addr show dev "$nslu2_l3"
ip route get 192.168.0.1
ip route get 192.168.2.1
sudo ss -H -lunp | grep -E '192\.168\.0\.2:69([[:space:]]|$)|:67([[:space:]]|$)' || :
```

If `ip addr add` reports that the address already exists, inspect the displayed addresses and do not add a duplicate. The route to `192.168.0.1` must select `$nslu2_l3` with source `192.168.0.2`; the route to the home router at `192.168.2.1` must retain the host's normal `192.168.2.x` source and LAN path.

Bind TFTP specifically to `192.168.0.2:69`, not `0.0.0.0:69` or `[::]:69`, and verify that exact local address with the `ss` command above. Nothing on the Linux host may listen on UDP port 67 while this interface is attached to the home LAN. A `dnsmasq` instance used only for TFTP must have no `dhcp-range`; the existing standalone `in.tftpd --listen --address 192.168.0.2:69 --secure /srv/tftp` setup is simpler. Do not proceed unless `ss` shows the specific TFTP bind and no UDP-port-67 listener.

The `192.168.0.77/24` address is a deliberate last-resort recovery address, not the intended service address. It remains reachable from the TFTP host if router DHCP fails. It has no gateway, and only one NSLU2 should use that fallback on a segment at a time. The current artifact does not parse network settings from the kernel command line, so let the router assign the lease for this test rather than relying on RedBoot `exec -c`. A reservation remains optional after the Linux MAC is shown to be stable.

RedBoot still uses `192.168.0.1`; the Linux TFTP host remains `192.168.0.2`. After `exec 0x01000000`, this image first tries DHCP on `eth0` for at most 20 seconds. On a home network with DHCP, expect a lease in `192.168.2.0/24`. The serial output shows `NSLU2_NET_DHCP_BOUND` and `NSLU2_NET_DHCP_OK` with the exact IP. The one-shot diagnostic client exits after acquiring its lease and does not renew it.

If no DHCP lease arrives, the image assigns `192.168.0.77/24`. The Linux host at `192.168.0.2` can then reach it. The serial output shows `NSLU2_NET_STATIC_FALLBACK` and a kernel diagnostic excerpt. There is no default gateway in fallback mode.

Telnet listens on the selected IP, port `2323`. A fresh token generated from the kernel random UUID source is printed as `NSLU2_NET_TOKEN` on **serial output** and saved in RAM for the login script. Every later heartbeat repeats that same boot-local token together with the listener's current process state, so a dropped one-shot serial line no longer forces an immediate reboot. The token is never emitted by a network service; enter it only at the Telnet prompt. Telnet still sends the token and commands in clear text, so run this only on a trusted local network and power off the RAM probe after the trial.

### Immediate DHCP and PTY acceptance test

1. Put the router, Linux host, and NSLU2 on the same powered switch or LAN.
2. Keep router DHCP enabled and allow the MAC that Linux presents. Let the router assign a lease; use an optional reservation only after that Linux MAC is shown to be stable across boots.
3. Keep both USB ports empty and use the corrected receive-only serial setup.
4. Optionally capture DHCP before `exec`:

   ```sh
   sudo tcpdump -ni "$nslu2_l3" -vv 'udp port 67 or udp port 68'
   ```

5. Load the checksum-verified RAM pair and use plain `exec 0x01000000`.
6. Expect DHCP DISCOVER/OFFER/REQUEST/ACK in the capture and `NSLU2_NET_DHCP_BOUND` plus `NSLU2_NET_DHCP_OK: <router-assigned address>` on serial. The corrected hardware run received the leased address `192.168.2.106`; another valid lease may differ.
7. Ping the reported lease, test TCP 2323, paste the repeated serial token into Telnet, and record:

   ```sh
   uname -a
   ifconfig eth0
   cat /proc/net/route
   cat /proc/meminfo
   cat /proc/cmdline
   ```

If the probe falls back to `192.168.0.77`, preserve the serial and DHCP capture; the missing OFFER or ACK is then evidence to diagnose, not a reason to start a competing DHCP server. An `ip neigh` state of `STALE` merely means the cached neighbour has not been used recently.

This diagnostic image deliberately exits its DHCP client after receiving a lease and therefore does not renew it; it is intended for a short test. A persistent OpenWrt USB-root system uses `netifd` and `udhcpc` to obtain and renew the real router lease.

After the RAM-only test is powered off, remove the temporary address only if this procedure added it:

```sh
sudo ip addr del 192.168.0.2/24 dev "$nslu2_l3"
```

Do not remove a pre-existing address that is part of the host's normal recovery configuration.

## Build and download

The [network workflow](../.github/workflows/build-network-ram-probe.yml) downloads and verifies the exact published kernel/rootfs pair, compiles static ARM big-endian BusyBox with `CONFIG_FEATURE_DEVPTS=y`, checks its applets under QEMU, and tests the complete token-gated Telnet/PTY session with a native BusyBox twin built from the same source and configuration. It also compares NPE-B byte-for-byte, verifies the `/dev/ptmx` symlink and devpts mount options, checks RAM bounds, and saves SHA-256 plus POSIX checksums. Use only [successful run 48306006015](https://github.com/fantuz/NSLU2-revival/actions/runs/48306006015) and [artifact 16285740900](https://github.com/fantuz/NSLU2-revival/actions/runs/48306006015/artifacts/16285740900). Runs 48231094105 and 48225503966 are superseded because their BusyBox lacked devpts PTY support.

| RAM file | Load address | Length | SHA-256 | POSIX `cksum` |
| --- | --- | --- | --- | --- |
| `nslu2-network-initramfs.cpio` | `0x01d00000` | 262,308 bytes (`0x000400a4`) | `27c04278465cf14fc32db7a9b22d17c24b293a7012abca0458c44073c3f7d4ab` | `1694371532 262308` |
| `nslu2-network-kernel.bin` | `0x01000000` | 3,141,223 bytes (`0x002fee67`) | `0677e95938da5fd81681df5b820b6ab2a9527e3989cd803725a690d4d2c636b8` | `3324092657 3141223` |

From the Linux repository clone:

```sh
mkdir -p out/network-trial
gh run download 48306006015 -R fantuz/NSLU2-revival \
  -n nslu2-dhcp-network-ram-probe -D out/network-trial
cd out/network-trial/network-probe
sha256sum -c sha256.txt
printf '%s  %s\n' 27c04278465cf14fc32db7a9b22d17c24b293a7012abca0458c44073c3f7d4ab nslu2-network-initramfs.cpio | sha256sum -c -
printf '%s  %s\n' 0677e95938da5fd81681df5b820b6ab2a9527e3989cd803725a690d4d2c636b8 nslu2-network-kernel.bin | sha256sum -c -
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
cksum -b 0x01d00000 -l 0x000400a4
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

The CI checks source hashes, binary architecture, applets, cpio layout, RAM address bounds, devpts layout, and a real token-gated PTY shell command. Corrected hardware has now proved RAM userspace, devpts/ptmx, NPE-B firmware startup, 100 Mb/s full-duplex link, router DHCP, and the TCP 2323 listener. A token-gated board login and shell command remain required before the network path is fully accepted. The Linux-versus-RedBoot MAC discrepancy is recorded but not diagnosed here. The fallback address is usable only from a host on `192.168.0.0/24`; after DHCP succeeds, use the serial-reported lease instead of RedBoot's `192.168.0.1` address.
