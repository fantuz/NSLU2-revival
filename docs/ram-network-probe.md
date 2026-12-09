# NSLU2 DHCP RAM network probe

**Status (2026-12-09):** The PTY-corrected baseline passed router DHCP, token acceptance, and an interactive shell but used a random MAC and started before CRNG initialization. PR #26's first hardware trial then proved the fleet identity path: Linux read and applied RedBoot factory MAC `00:14:bf:62:ce:c2` before obtaining router lease `192.168.2.177`. Its first CRNG procfs reader falsely emitted a fatal marker and correctly left token/Telnet disabled; that run 48367229419 artifact 16313664231 is **hardware-rejected and superseded—do not use it**. Corrected [run 48377739197](https://github.com/fantuz/NSLU2-revival/actions/runs/48377739197) and [artifact 16320423392](https://github.com/fantuz/NSLU2-revival/actions/runs/48377739197/artifacts/16320423392) are green and independently verified. Hardware must still prove the corrected CRNG-ready listener/login path before merge. [Sanitized hardware evidence](../tests/network-probe-factory-mac-crng-hardware-2026-12-09.md).

Neither TFTP file is a flash image. Do not use RedBoot `fis erase`, `fis write`, `upgrade`, or any other flash command. Leave both USB ports empty for the first trial. Keep the original Debian USB device aside.

## Why the firmware is included

The NSLU2 device tree enables Ethernet on **NPE-B**. Linux's ixp4xx Ethernet driver calls `npe_load_firmware()` when `eth0` is first opened. The minimal serial initramfs had no NPE firmware or network setup. This network builder extracts only `/lib/firmware/NPE-B` from the [published NSLU2 OpenWrt rootfs](https://dflund.se/~triad/krad/linksys-nslu2/), after checking that archive's SHA-256. The extracted firmware's SHA-256 is `124022441a9e0189dcfb507044c571f5eb9d7bc5bdb42390468513f30fb396fb`. Its role follows the [OpenWrt NSLU2 package list](https://github.com/openwrt/openwrt/blob/main/target/linux/ixp4xx/image/Makefile#L818-L842) and the [Linux 6.12 Ethernet driver](https://github.com/torvalds/linux/blob/v6.12/drivers/net/ethernet/xscale/ixp4xx_eth.c#L1239-L1250).

The published kernel has `CONFIG_UNIX98_PTYS=y` but no devtmpfs. The corrected root filesystem therefore carries `/dev/ptmx -> pts/ptmx` and `/dev/pts`; `/init` mounts devpts with `gid=5,mode=620,ptmxmode=0666` before starting Telnet. BusyBox is built with `CONFIG_FEATURE_DEVPTS=y`. CI starts Telnet on a real devpts mount, supplies the token, and executes a shell marker through the allocated PTY. `/init` never waits for serial input.

## Factory identity and random-readiness gate

The candidate uses the kernel's root-only, read-only MTD NVMEM sysfs provider. Before the first `eth0` up or DHCP operation, it finds the partition whose `/sys/class/mtd/mtd*/name` is exactly `RedBoot`, then reads exactly six bytes from relative offset `0x3ffb0` through `/sys/bus/nvmem/devices/mtdX/nvmem`. It never opens `/dev/mtd*`, supplies no `dd of=` target, and contains no flash write path.

The parser requires exactly 12 lowercase hexadecimal characters after conversion, rejects all-zero, all-`ff`, and multicast addresses, formats the remaining value as a MAC address, and passes it to `ifconfig eth0 hw ether` while the interface is down. `/init` then compares `/sys/class/net/eth0/address` byte-for-byte with the expected value. Only the verified path may bring `eth0` up and start DHCP. Any missing partition, short read, invalid value, assignment error, or verification mismatch emits `NSLU2_NET_FACTORY_MAC_FATAL` and remains in a serial heartbeat loop with DHCP and Telnet disabled.

After networking is configured, `/sbin/wait-crng` validates that `/proc/sys/kernel/random/entropy_avail` is numeric and waits until it is at least 256. BusyBox ash's `read` builtin cannot safely consume this numeric procfs handler one byte at a time, so the corrected helper uses `entropy="$(cat "$entropy_file" 2>/dev/null)" || entropy=` to request the whole value at offset zero. While waiting it prints `NSLU2_NET_CRNG_WAIT: entropy=...`; on success it prints `NSLU2_NET_CRNG_READY`. Only then does PID 1 read a random UUID, save the boot-local token in RAM, and start Telnet. Missing, empty, or malformed sources emit `NSLU2_NET_CRNG_FATAL` and leave the listener disabled. The hardware initialized CRNG at about 250.1 seconds, so a several-minute wait is expected.

## Network and token

### Recommended home-LAN topology

The RAM probe is a DHCP **client**, not a DHCP server. On the normal home LAN, keep the router as the only authoritative DHCP service. The accepted baseline used locally administered `96:9b:b5:12:76:19` while RedBoot on the same unit reported `00:14:bf:62:ce:c2`. The PR #26 candidate is designed to present the factory value before DHCP and to stop before DHCP if it cannot prove that value. Do not create a router reservation until hardware prints `NSLU2_NET_FACTORY_MAC_APPLIED`, the printed address equals the unit's RedBoot MAC, and the same identity survives repeated cold boots.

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

After a factory MAC has been read, applied, and verified, the `192.168.0.77/24` address is a deliberate last-resort recovery address, not the intended service address. It remains reachable from the TFTP host if router DHCP fails. It has no gateway, and only one NSLU2 should use that fallback on a segment at a time. The current artifact does not parse network settings from the kernel command line, so let the router assign the lease for this test rather than relying on RedBoot `exec -c`. A reservation remains optional after the Linux MAC is shown to be stable.

RedBoot still uses `192.168.0.1`; the Linux TFTP host remains `192.168.0.2`. After `exec 0x01000000`, this image first tries DHCP on `eth0` for at most 20 seconds. On a home network with DHCP, expect a lease in `192.168.2.0/24`. The serial output shows `NSLU2_NET_DHCP_BOUND` and `NSLU2_NET_DHCP_OK` with the exact IP. The one-shot diagnostic client exits after acquiring its lease and does not renew it.

If no DHCP lease arrives, the image assigns `192.168.0.77/24`. The Linux host at `192.168.0.2` can then reach it. The serial output shows `NSLU2_NET_STATIC_FALLBACK` and a kernel diagnostic excerpt. There is no default gateway in fallback mode.

Telnet listens on the selected IP, port `2323`, but the candidate does not create the token or listener until `NSLU2_NET_CRNG_READY`. A fresh token from the kernel random UUID source is then printed as `NSLU2_NET_TOKEN` on **serial output** and saved in RAM for the login script. Every later heartbeat repeats that same boot-local token together with the listener's current process state, so a dropped one-shot serial line no longer forces an immediate reboot. The token is never emitted by a network service; enter it only at the Telnet prompt. Telnet still sends the token and commands in clear text, so this remains limited to an isolated or trusted local diagnostic network and must not be treated as production authentication.

### Immediate DHCP and PTY acceptance test

1. Put the router, Linux host, and NSLU2 on the same powered switch or LAN.
2. Keep router DHCP enabled and allow the MAC that Linux presents. Let the router assign a lease; use an optional reservation only after that Linux MAC is shown to be stable across boots.
3. Keep both USB ports empty and use the corrected receive-only serial setup.
4. Optionally capture DHCP before `exec`:

   ```sh
   sudo tcpdump -ni "$nslu2_l3" -vv 'udp port 67 or udp port 68'
   ```

5. Load the checksum-verified RAM pair and use plain `exec 0x01000000`.
6. First expect `NSLU2_NET_FACTORY_MAC_READ` and `NSLU2_NET_FACTORY_MAC_APPLIED`, with the applied address equal to this unit's RedBoot MAC. Only then expect DHCP DISCOVER/OFFER/REQUEST/ACK and `NSLU2_NET_DHCP_BOUND` plus `NSLU2_NET_DHCP_OK: <router-assigned address>`. The accepted baseline received `192.168.2.106`; another valid lease may differ.
7. Wait through any `NSLU2_NET_CRNG_WAIT` lines. Do not connect until `NSLU2_NET_CRNG_READY`, `NSLU2_NET_TOKEN`, and `NSLU2_NET_LISTENING` appear. Then ping the lease, test TCP 2323, paste the serial token into Telnet, and record:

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

The [network workflow](../.github/workflows/build-network-ram-probe.yml) downloads and verifies the published kernel/rootfs pair, compiles static ARM big-endian BusyBox with `CONFIG_FEATURE_DEVPTS=y`, `CONFIG_FEATURE_IFCONFIG_HW=y`, and the `dd`, `hexdump`, and `sed` applets, then packages both helpers into one initramfs. It covers valid and invalid factory NVMEM values; real procfs under native same-config BusyBox ash; newline-free, threshold, above-threshold, wait-then-ready, nonnumeric, empty, and missing entropy sources; packed ordering and no-flash assertions; and the PTY-backed token shell regression.

Do not use the first hardware-trial artifact from run 48367229419. It is retained only as rejected evidence, and its old checksums are intentionally omitted.

Use only [successful corrected run 48377739197](https://github.com/fantuz/NSLU2-revival/actions/runs/48377739197) and [artifact 16320423392](https://github.com/fantuz/NSLU2-revival/actions/runs/48377739197/artifacts/16320423392). The 4,344,128-byte ZIP has SHA-256 `85ab8c74a9cb4edc4d6b81c170c243b7ddaef85dfac911c8c0ce366dc7c3518e`. CI and an independent extraction produced the same image values:

| RAM file | Load address | Length | SHA-256 | POSIX `cksum` |
| --- | --- | --- | --- | --- |
| `nslu2-network-initramfs.cpio` | `0x01d00000` | 313,696 bytes (`0x0004c960`) | `4fedda98638cf83fe274295aae4edc6c981a15fa68dd2317df045129f61c80cb` | `1400091319 313696` |
| `nslu2-network-kernel.bin` | `0x01000000` | 3,141,223 bytes (`0x002fee67`) | `d68bc87f154933f539aca3986a509b374a7d52607204b3694b903b8d36c3c067` | `512989760 3141223` |

From the Linux repository clone:

```sh
mkdir -p out/network-trial
gh run download 48377739197 -R fantuz/NSLU2-revival \
  -n nslu2-dhcp-network-ram-probe -D out/network-trial
cd out/network-trial/network-probe
sha256sum -c sha256.txt
printf '%s  %s\n' 4fedda98638cf83fe274295aae4edc6c981a15fa68dd2317df045129f61c80cb nslu2-network-initramfs.cpio | sha256sum -c -
printf '%s  %s\n' d68bc87f154933f539aca3986a509b374a7d52607204b3694b903b8d36c3c067 nslu2-network-kernel.bin | sha256sum -c -
cat posix-cksum.txt
cat manifest.txt
```

Both SHA-256 checks must say `OK`. Compare the printed POSIX values and lengths to the table and to RedBoot's `cksum` after TFTP. Copy only the two named RAM files to the existing TFTP directory:

```sh
sudo install -m 0644 nslu2-network-initramfs.cpio /srv/tftp/
sudo install -m 0644 nslu2-network-kernel.bin /srv/tftp/
```

## Boot and observe

Power off before changing wires. For this trial, use **receive-only serial**: NSLU2 J2 pin 3 to the 3.3 V USB-UART adapter RX, J2 pin 4 to adapter GND. Keep adapter TX and VCC disconnected. PuTTY: 115200, 8N1, flow control **None**, and **Session → Logging → All session output** to a new file. Do not type in PuTTY.

Start the working Ethernet RedBoot catch helper on the Linux host before powering on the NSLU2. At its `console>` prompt, load the cpio first, then the kernel. The exact hexadecimal lengths from the successful CI manifest are included:

```text
load -r -b 0x01d00000 -h 192.168.0.2 nslu2-network-initramfs.cpio
cksum -b 0x01d00000 -l 0x0004c960
load -r -b 0x01000000 -h 192.168.0.2 nslu2-network-kernel.bin
cksum -b 0x01000000 -l 0x002fee67
exec 0x01000000
```

The two checksum commands must return these exact decimal checksum/length pairs:

```text
POSIX cksum = 1400091319 313696
POSIX cksum = 512989760 3141223
```

Proceed to `exec` only after both pairs match. The kernel should print Linux 6.12.33 and then:

```text
NSLU2_NET_INIT: RAM userspace reached; serial is output only
NSLU2_NET_DEVPTS_OK
NSLU2_NET_FACTORY_MAC_READ: ...
NSLU2_NET_FACTORY_MAC_APPLIED: ...
NSLU2_NET_ETH0_UP
NSLU2_NET_DHCP_BOUND: ip=...  (or NSLU2_NET_STATIC_FALLBACK: 192.168.0.77/24)
NSLU2_NET_CRNG_WAIT: entropy=...  (repeats until ready)
NSLU2_NET_CRNG_READY: entropy=...
NSLU2_NET_TOKEN: ...
NSLU2_NET_LISTENING: ...:2323
```

The console also labels the eth0 MAC address, carrier, and operstate. A recovery line repeats about every 30 seconds while PID 1 remains alive: `NSLU2_NET_HEARTBEAT: IP listener=listening|dead port=2323 token=UUID`. This line is serial-only. If `NSLU2_NET_FACTORY_MAC_FATAL`, `NSLU2_NET_CRNG_FATAL`, `ETH0_FAILED`, `DEVPTS_FAILED`, `TOKEN_FAILED`, or `TELNET_FAILED` appears, preserve the complete PuTTY log and do not treat the probe as a success. A factory-MAC fatal marker means no DHCP request should follow.

On a host that can reach the serial-reported Linux IP:

```sh
ping -c 3 -W 1 LINUX_IP
nc -vz -w 3 LINUX_IP 2323
telnet LINUX_IP 2323
```

Enter the serial-reported token. The login script prints `NSLU2_NET_LOGIN_ACCEPTED` before opening the shell. At `NSLU2-net#`, try `uname -a`, `ifconfig eth0`, and `cat /proc/meminfo`. This is a disposable root shell in RAM. `exit` closes only that Telnet session. To end the experiment, power off the NSLU2; there is no USB filesystem mounted and no flash write from this procedure.

## Limits

Hardware has proved RAM userspace, devpts/PTMX, NPE-B, 100 Mb/s full-duplex link, authoritative router DHCP, the token gate, and an interactive shell. The new hardware trial additionally proved read-only factory-MAC recovery, application, sysfs verification, and DHCP ordering. The first CRNG reader artifact is rejected; corrected run 48377739197 has passed real-procfs and fail-closed CI but still needs one hardware boot through `NSLU2_NET_CRNG_READY`, listener startup, and accepted login.

Telnet remains clear text and is allowed only on a trusted diagnostic LAN. The fallback address is usable only from a host on `192.168.0.0/24`; after DHCP succeeds, use the serial-reported lease instead of RedBoot's `192.168.0.1`. This procedure writes no NSLU2 flash and mounts no USB filesystem.
