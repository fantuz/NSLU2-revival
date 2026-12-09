# TFTP transfer to NSLU2 RAM

**Status:** the owner's RedBoot 1.92 [TFTP-loaded and checksummed the raw kernel in RAM](../tests/tftp-ram-transfer-2026-12-08.md). A later RAM-only `exec` was attempted, but a successful Linux boot has not been confirmed.

This first stage verifies that the published OpenWrt kernel can be fetched into RAM. It does not boot Linux or change flash. Keep both USB keys detached. The host uses `192.168.0.2/24`; this unit's RedBoot uses `192.168.0.1/24`. See the [network setup](network-redboot.md) and [observed RedBoot banner](../tests/redboot-first-session-2026-12-08.md).

`192.168.0.0/24` is this unit's **RedBoot network**, not a TFTP requirement or a proposed address for the installed OS. The owner's home network is `192.168.2.0/24` with DHCP. RedBoot's short-lived address is independent of Linux's later address; the [historical NSLU2 guide](https://www.harti.ch/harti/spare_time/nslu/NSLU2-Linux%20%20HowTo%20Telnet%20into%20Redboot.pdf) explicitly notes this distinction. The transfer-only test can stay on an isolated cable or switch without a router.

## Prepare the exact kernel on Debian or Ubuntu

From the repository root on the Linux host:

```sh
bash scripts/prepare-mini-os.sh openwrt
kernel=out/mini-os/openwrt-2025/openwrt-raw-kernel.bin
test "$(stat -c %s "$kernel")" = 3141155
printf '%s  %s\n' a4dde8bab2dec277bdc8717b0576f7a9a033d079dd7f7443117a18a805e5e0d9 "$kernel" | sha256sum -c -
cksum "$kernel"
```

The script downloads the [published 2025 factory image](https://dflund.se/~triad/krad/linksys-nslu2/) and extracts the raw big-endian ARM zImage with appended NSLU2 device tree. Its [image recipe](https://github.com/openwrt/openwrt/blob/6ffeea6a003e522200170da4e431cf1009d3b0d2/target/linux/ixp4xx/image/Makefile) places this kernel inside a larger Sercomm/APEX factory container. The recorded 3,141,155-byte SHA-256 is from our [independent preparation run](../tests/offline-build-2026-12-08.md); stop if the new file differs. **Serve `openwrt-raw-kernel.bin`, not `factory.bin`.**

Install a TFTP server and client plus a Telnet client:

```sh
sudo apt-get update
sudo apt-get install tftpd-hpa tftp-hpa inetutils-telnet
sudo install -d -m 0755 /srv/tftp
sudo install -m 0644 "$kernel" /srv/tftp/openwrt-raw-kernel.bin
sudo systemctl stop tftpd-hpa
sudo /usr/sbin/in.tftpd --foreground --ipv4 --address 192.168.0.2:69 --secure /srv/tftp
```

Leave the last command running in its terminal. `--foreground` is standalone listen mode; `--address` binds it to the host's isolated NSLU2 interface; `--secure` serves files relative to `/srv/tftp`. These options are documented by the [Debian `in.tftpd` manual](https://manpages.debian.org/bookworm/tftpd-hpa/in.tftpd.8.en.html). The system service is stopped to avoid a port-69 conflict. If another program uses UDP port 69, identify it before continuing.

In a second Linux terminal, test a binary round trip and compare the file:

```sh
tftp -v -m binary 192.168.0.2 -c get openwrt-raw-kernel.bin /tmp/nslu2-tftp-check.bin
stat -c '%s bytes' /tmp/nslu2-tftp-check.bin
sha256sum /tmp/nslu2-tftp-check.bin
```

The file must be 3,141,155 bytes and its digest must be `a4dde8bab2dec277bdc8717b0576f7a9a033d079dd7f7443117a18a805e5e0d9`. The [Debian `tftp` manual](https://manpages.debian.org/bookworm/tftp-hpa/tftp.1.en.html) documents binary mode and `get remotefile localfile`. Pass `get` and the two filenames as **separate arguments** after `-c`; the [client source](https://kernel.googlesource.com/pub/scm/network/tftp/tftp-hpa/+/a45a76fc40de48de177190fa182c42ca5e9bc11d/tftp/main.c) treats a quoted `"get ..."` as one invalid command and may print `tftp: invalid command: (null)`.

## Load and check RAM only

If the `inventory>` helper is still open, type `quit`. The NSLU2-Linux [Telnet guide](https://www.harti.ch/harti/spare_time/nslu/NSLU2-Linux%20%20HowTo%20Telnet%20into%20Redboot.pdf) says that after Ctrl-C has halted RedBoot, a later Telnet connection is possible until reboot. From the Linux host:

```sh
telnet 192.168.0.1 9000
```

At `RedBoot>`, enter **only**:

```text
load -r -b 0x01000000 -h 192.168.0.2 openwrt-raw-kernel.bin
cksum -b 0x01000000 -l 0x002fee23
```

The `-r` option requests a raw load and `-h` supplies the host explicitly because this unit reports default server `0.0.0.0`. The chosen 3,141,155-byte image occupies `0x01000000` through `0x012fee22`, inside the reported free RAM range `0x000723a0–0x01ff3000`. Compare RedBoot's decimal `cksum` number and length with `cksum "$kernel"` on the host; the [RedBoot manual](https://ecos.sourceware.org/docs-3.0/pdf/ecos-3.0-redboot-guide-a4.pdf#page=35) defines this as a POSIX checksum, and a [user of this exact RedBoot 1.92 build](https://mail-index.netbsd.org/port-arm/2015/05/04/msg003157.html) used the same `load -r -b ... -h ...` and checksum method. Record the complete output. **Stop at the RedBoot prompt after the checksum.** Do not type `exec`, `go`, `boot`, `fis write`, `fis erase`, or `upgrade` in this transfer-only stage.

If Telnet does not reconnect, or the load times out, stop and record the error; do not substitute flash commands. RedBoot can be caught again after a power cycle with `scripts/catch-redboot.py`. After a successful checksum, disconnect Telnet and remove power; the RAM load disappears when power is removed. No USB filesystem is mounted during this stage.

## Later Linux boot experiment

The extracted image is a plausible direct `exec` input, but only the published **APEX plus factory image and USB ext4 root filesystem** path has been reported booting on an NSLU2 by the [2025 image author](https://dflund.se/~triad/krad/linksys-nslu2/). A direct OEM RedBoot `exec` of this extracted kernel has not been verified. RedBoot's [Linux `exec` command](https://ecos.sourceware.org/docs-latest/redboot/exec-command.html) is distinct from `go`; the historical NSLU2 `boot; exec 0x01d00000` path reads flash and is not the RAM-image command.

The published kernel's device tree sets `root=/dev/sda1 rw rootwait`; the [matching ext4 USB root filesystem](openwrt-usb-root.md) is now prepared on the spare key. The [first Linux RAM boot playbook](first-linux-ram-boot.md) covers the cold USB insertion and home DHCP topology. Do not rely on `exec -c` to override those appended device-tree boot arguments. Without a 3.3 V serial adapter, an unsuccessful handoff may produce no useful diagnostic output. Keep the old USB key aside for imaging and use the [boot session template](../tests/boot-session-template.md) for the later test.

### Home-network DHCP after the handoff

For a later boot test that can be observed without serial, connect **the NSLU2, the Linux TFTP host's Ethernet port, and the home router's LAN port to the same Ethernet switch before booting**. The router may supply the switch. Keep `192.168.0.2/24` on the host's Ethernet port for RedBoot TFTP; it can coexist with a normal `192.168.2.x` address on that port. Do not add a gateway for the `192.168.0.0/24` address. Keep TFTP bound only to `192.168.0.2`.

| Stage | NSLU2 address | Host/router role |
| --- | --- | --- |
| RedBoot, before Linux | `192.168.0.1` as observed | Host `192.168.0.2` serves the kernel by TFTP. |
| Linux with the published OpenWrt USB root filesystem | Expected DHCP lease `192.168.2.x` | Home router supplies the lease; check its lease list, then try SSH at the assigned address. |

The [image author says](https://dflund.se/~triad/krad/linksys-nslu2/) this particular root filesystem disables `odhcpd`, `dnsmasq`, and the firewall and obtains its own address by DHCP. A direct NSLU2-to-host cable while the host reaches the home router only over Wi-Fi will **not** deliver the NSLU2's DHCP broadcasts to that router unless the host is explicitly configured to bridge or relay them. The project's [small BusyBox root filesystem](mini-rootfs.md) has no network service, so it cannot serve as the no-serial DHCP check. The RAM-only transfer in this playbook does not test the Linux DHCP stage.

