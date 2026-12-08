# Spare USB root filesystem preparation — 2026-12-08

**Status:** the published OpenWrt root filesystem archive was extracted to an ext4 spare key. The filesystem is confirmed unmounted, and the exact archive's NSLU2 board rule specifies DHCP. No NSLU2 boot or flash write has occurred.

The owner identified an expendable 7.5 GB Cruzer Blade on a Debian or Ubuntu Linux host. It initially appeared as a zero-byte device, then after reinsertion exposed its capacity and a whole-disk `iso9660` signature. The owner reported a DOS/MBR disk label and then a single partition occupying the available space. The original USB key was to remain separate; the particular NSLU2 unit and USB port have not yet been reported.

The owner ran the [USB root playbook](../docs/openwrt-usb-root.md) and supplied this result:

| Check | Observation |
| --- | --- |
| Published `rootfs.tar.gz` SHA-256 | Matched `f442b9d7e7f93c39aa7ad57812ce0f42f43d81f08742f3fd4820be4c5b0eda97` |
| ext4 format | `mke2fs 1.47.2`; 1,953,536 4 KiB blocks; 488,640 inodes; label `NSLU2ROOT` |
| ext4 filesystem UUID | `edac1aaf-a8e5-4acc-b228-b92c93e40923` |
| Archive extraction | GNU tar completed without a reported error |
| `/sbin/init` | Executable, root-owned, 12,492 bytes, dated 2025-06-15 |
| `/etc/config/network` | Absent immediately after extraction |

`mkfs.ext4` detected a previous ext4 filesystem with the same label and prompted; the owner chose to recreate it. The subsequent check for `/etc/config/network` failed, and the `EXIT` trap unmounted `/mnt/nslu2-openwrt`. A later `lsblk -f /dev/sdb` showed only `sdb1` as ext4 with label `NSLU2ROOT` and the UUID above, with no mountpoint; `findmnt /dev/sdb1` produced no mount. The [original playbook check](../docs/openwrt-usb-root.md) assumed `/etc/config/network` was precreated, which is not generally true for OpenWrt; the playbook has been corrected.

A read-only listing of the exact archive showed `./bin/config_generate`, `./etc/board.d/02_network`, and `/etc/uci-defaults` scripts. The owner then inspected the archived board script itself; its `linksys,nslu2` case calls `ucidef_set_interface_lan "eth0" "dhcp"`. [OpenWrt source from 2025-06-14](https://github.com/openwrt/openwrt/blob/53b213b99b9ff801336a44354b9f163847b2a13b/package/base-files/files/bin/config_generate) generates `/etc/config/network` on first boot, consistent with the [published image author's DHCP behavior](https://dflund.se/~triad/krad/linksys-nslu2/). The network setup is ready for a no-serial boot attempt, though actual boot and DHCP remain untested.
