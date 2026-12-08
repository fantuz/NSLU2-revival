# First raw OpenWrt kernel `exec` attempt — 2026-12-08

**Status:** RedBoot accepted `exec`, but USB root mounting, userspace startup, and Ethernet operation remain unconfirmed. No flash write was performed.

## Setup

The [raw kernel TFTP-to-RAM transfer](tftp-ram-transfer-2026-12-08.md) previously matched the host file by length and POSIX checksum: 3,141,155 bytes and `970996322`. The owner then attempted the [RAM-only Linux handoff](../docs/first-linux-ram-boot.md) with the prepared, expendable ext4 USB key in the port nearest the power plug. The original USB key remained separate. RedBoot used `192.168.0.1/24`; the Linux TFTP host used `192.168.0.2/24`; the home router serves DHCP on `192.168.2.0/24`.

The owner reported issuing plain `exec` after `load`. An exact post-`exec` terminal transcript was not captured, so acceptance of the command should not be confused with a confirmed Linux boot.

## Observations after `exec`

| Check | Reported result |
| --- | --- |
| Original RedBoot Telnet session | Still appeared connected, but no command could be run and no usable prompt returned |
| New Telnet connection to `192.168.0.1:9000` | Failed |
| Ping to `192.168.0.1` | 100% packet loss |
| Router's `192.168.0.1` device listing | Not a DHCP lease; a reservation for the NSLU2 MAC did not produce a usable address |
| DHCP on the home `192.168.2.0/24` network | No NSLU2 lease observed |
| SSH or other access to the NSLU2 | None observed |
| Front red Ready/Status LED | Blinking |
| Passive LAN capture | A 60-second `tcpdump` on the Linux host's switch-facing interface saw other traffic but none from or to the NSLU2 MAC |

The loss of replies from `192.168.0.1` means the router's old address listing is not evidence of a currently reachable RedBoot or Linux interface. The blinking red LED is consistent with the [Linux NSLU2 device tree's heartbeat trigger](https://github.com/torvalds/linux/blob/v6.12/arch/arm/boot/dts/intel/ixp/intel-ixp42x-linksys-nslu2.dts), but its blink pattern was not characterized and it does not establish USB root mounting or userspace startup.

## Spare USB inspection after the attempt

The owner moved the expendable key to the Linux host and inspected its ext4 filesystem with a read-only `ro,noload` mount. The owner reported a `2026-12-08 11:00:46` ext4 timestamp, which falls in the host preparation period; the exact `dumpe2fs` field label and filesystem state have not yet been supplied. The reported time alone does not establish whether the NSLU2 mounted the filesystem.

Both `/etc/config/network` and `/etc/board.json` were absent in the read-only view. `/etc/config/network` was absent from the original rootfs archive and would normally be generated during OpenWrt first boot. Its continued absence suggests boot did not reach configuration generation, but does not locate the failure precisely: startup could have stopped before that step, and `ro,noload` deliberately skips journal replay on an unclean filesystem. The inspection did not repair or write the spare key. [Linux ext4 documentation](https://www.kernel.org/doc/html/latest/admin-guide/ext4.html)

## Upper-port and isolated DHCP retry

The owner then reported a second RAM boot attempt with the spare key moved to the upper USB port near Ethernet and a foreground DHCP server on the isolated Linux-host link. No DHCP request from the NSLU2 appeared at that server. This removes the home router's DHCP service as an explanation for the missing lease, but does not locate the boot failure.

The second attempt's complete RedBoot load/checksum transcript, post-`exec` LED pattern, and USB filesystem postmortem have not yet been recorded. In particular, no DHCP request alone cannot distinguish a root-mount stall from a later userspace or Ethernet failure.

## Open questions

The boot may have stopped during kernel startup, USB enumeration, root mounting, userspace initialization, or Ethernet setup. There is no serial console on this unit yet, and a DHCP reservation cannot help unless the NSLU2 sends a DHCP request. The read-only inspection found no generated network or board configuration. The complete ext4 superblock fields, including the mount path and filesystem state, are still needed to interpret the reported timestamp. Because the shutdown was not confirmed clean, treat the spare key as potentially dirty before any repair or reuse.
