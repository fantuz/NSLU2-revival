# NSLU2 factory-MAC profile hardware record

- Date/time and timezone:
- Operator:
- Unit label:
- NSLU2 serial / chassis identifier:
- OpenWrt commit:
- Revival repository commit:
- Image SHA-256:
- USB media model / serial:
- Serial log:

## Preflight

- [ ] Original Debian media disconnected
- [ ] Expendable USB root identified
- [ ] Factory-MAC profile applied to a separate pinned checkout
- [ ] `CONFIG_MTD_REDBOOT_PARTS_READONLY=y`
- [ ] `# CONFIG_MTD_PARTITIONED_MASTER is not set`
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

## Cold-boot matrix

| Boot | MAC | DHCP address / server | Carrier | Ping | Authenticated shell | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | | | | | | |
| 2 | | | | | | |
| 3 | | | | | | |

## Multi-unit and button safety

- Other unit MACs / DHCP leases:
- Simultaneous lease collision observed:
- `/etc/rc.button/reset` absent:
- Early failsafe retained:
- Power-button shutdown cycles:
- Offline ext4 check results:

## Result

- [ ] PASS: stable per-unit factory identity, DHCP, remote control, and safe
      reset/power behavior
- [ ] FAIL
- Failure boundary and rollback evidence:


