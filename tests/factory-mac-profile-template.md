# NSLU2 factory-MAC profile hardware record

- Date/time and timezone:
- Operator:
- Unit label:
- NSLU2 serial / chassis identifier:
- OpenWrt commit:
- Revival repository commit:
- Image SHA-256:
- Canonical never-booted root image SHA-256:
- USB media model / serial:
- Permanent unit-to-media binding:
- Serial log:

## Preflight

- [ ] Original Debian media disconnected
- [ ] Expendable USB root identified
- [ ] Root separately restored from the canonical never-booted image
- [ ] Root has never booted on another NSLU2
- [ ] Root was not cloned from a filesystem after its first boot
- [ ] USB media assigned to this unit and labelled accordingly
- [ ] Factory-MAC profile applied to a separate pinned checkout
- [ ] `CONFIG_MTD_REDBOOT_PARTS_READONLY=y`
- [ ] `# CONFIG_MTD_PARTITIONED_MASTER is not set`
- [ ] MTD partition names and `/sys/class/mtd/mtd*/flags` recorded
- [ ] The `MTD_WRITEABLE` (`0x400`) flag bit is clear for both `RedBoot` and `FIS directory`
- [ ] `SysConf` remains outside the upstream RedBoot read-only policy unless a
      separate guard is implemented and verified
- [ ] Graceful-power profile included
- [ ] `CONFIG_TARGET_BUTTON_CUSTOMIZATION_RESET_DISABLED=y`
- [ ] No flash, FIS, upgrade, or MTD-write command used

## Identity evidence

| Source | Address |
| --- | --- |
| RedBoot console | |
| `mtd_get_mac_binary "RedBoot" 0x3ffb0` | |
| `/sys/class/net/eth0/address` | |
| `uci -q get network.lan.macaddr` | |
| OpenWrt label MAC | |

- [ ] Exact lowercase EUI-48
- [ ] Globally administered
- [ ] Unicast
- [ ] All five observations agree
- [ ] No invalid-read DHCP recovery fallback occurred

## Cold-boot matrix

| Boot | MAC | DHCP address / server | Carrier | Ping | Authenticated shell | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | | | | | | |
| 2 | | | | | | |
| 3 | | | | | | |

## Multi-unit and button safety

- Unit A media serial / canonical restore hash:
- Unit B media serial / canonical restore hash:
- Unit C media serial / canonical restore hash:
- [ ] Each unit used its own separately restored, never-booted root
- [ ] No booted root was moved or cloned between units
- Other unit MACs / DHCP leases:
- Simultaneous lease collision observed:
- `/etc/rc.button/reset` absent:
- Early failsafe retained:
- Power-button shutdown cycles:
- Offline ext4 check results:

## Result

- [ ] PASS: stable per-unit factory identity on permanently bound roots, DHCP,
      remote control, and safe reset/power behavior
- [ ] Full persistent-image promotion remains blocked until `SysConf`
      protection is implemented and verified
- [ ] FAIL
- Failure boundary and rollback evidence:


