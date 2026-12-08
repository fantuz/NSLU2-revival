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

## Open questions

The boot may have stopped during kernel startup, USB enumeration, root mounting, userspace initialization, or Ethernet setup. There is no serial console on this unit yet, and a DHCP reservation cannot help unless the NSLU2 sends a DHCP request. The next planned evidence is a read-only inspection of the **spare** USB filesystem for first-boot changes, especially `/etc/config/network`, which was absent from the prepared archive. If power must be removed without a reachable shutdown command, treat that ext4 filesystem as potentially dirty and preserve it for inspection before repair or reuse.
