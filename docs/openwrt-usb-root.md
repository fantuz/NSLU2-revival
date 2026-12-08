# Prepare a fresh USB root filesystem

**Status:** a 7.5 GB spare key has been prepared with the published root filesystem and [confirmed unmounted](../tests/usb-rootfs-prep-2026-12-08.md). It has not yet been booted on an NSLU2. The original key must remain separate.

The [published NSLU2 image](https://dflund.se/~triad/krad/linksys-nslu2/) expects one ext4 partition at `/dev/sda1` and the USB key in the port nearest the power connector. It supplies its own DHCP client. Use its matching root filesystem archive, already downloaded by `scripts/prepare-mini-os.sh openwrt`:

```sh
cd ~/NSLU2-revival
archive=out/mini-os/openwrt-2025/rootfs.tar.gz
printf '%s  %s\n' f442b9d7e7f93c39aa7ad57812ce0f42f43d81f08742f3fd4820be4c5b0eda97 "$archive" | sha256sum -c -
tar -tzf "$archive" | grep -E '(^|/)sbin/init$|(^|/)etc/config/network$'
```

## Identify the expendable key

With the original key detached, inspect the spare's model, serial, capacity, partition table, and mounts:

```sh
lsblk -o NAME,PATH,SIZE,MODEL,SERIAL,TRAN,TYPE,FSTYPE,PTTYPE,MOUNTPOINTS
ls -l /dev/disk/by-id/usb-*
```

Select the **whole-disk** `/dev/disk/by-id/usb-...` symlink that resolves to the intended spare and has nonzero capacity. Do not use a `-partN` symlink for the disk operations. A blank or ISO-imaged USB key may have no usable partition even if its MBR exists; `FSTYPE=iso9660` describes a filesystem signature, not the partition-table type. `lsblk` can lag immediately after a device changes; run `sudo udevadm settle` before checking again. [lsblk manual](https://man7.org/linux/man-pages/man8/lsblk.8.html)

## Make one MBR ext4 partition

Set `disk` to the verified stable whole-disk symlink, **not** a copied example. Inspect the resolved device and ensure neither the disk nor any child partition is mounted before the next block. The following changes erase the selected spare key's partition table and filesystem signatures:

```sh
disk=/dev/disk/by-id/usb-REPLACE_WITH_VERIFIED_WHOLE_DISK
readlink -f "$disk"
lsblk -o NAME,PATH,SIZE,MODEL,SERIAL,TRAN,TYPE,FSTYPE,PTTYPE,MOUNTPOINTS "$disk"
sudo wipefs -n "$disk"
```

After confirming the target, remove any leftover ISO signature, make an MBR (`msdos`) with one primary partition, and wait for the kernel to expose partition 1:

```sh
sudo wipefs -a "$disk"
sudo parted -s "$disk" mklabel msdos mkpart primary ext4 1MiB 100%
sudo partprobe "$disk"
sudo udevadm settle
part="${disk}-part1"
test -b "$part"
lsblk -o NAME,PATH,SIZE,TYPE,FSTYPE,PTTYPE,MOUNTPOINTS "$disk"
```

`wipefs -a` removes signatures from the selected whole disk; `parted mkpart` creates a partition but does not format it. [wipefs manual](https://man7.org/linux/man-pages/man8/wipefs.8.html), [parted manual](https://man7.org/linux/man-pages/man8/parted.8.html)

Only after confirming that `part` is the new partition on the chosen spare, format and fill it:

```sh
sudo mkfs.ext4 -L NSLU2ROOT "$part"
sudo install -d -m 0755 /mnt/nslu2-openwrt
sudo mount -t ext4 "$part" /mnt/nslu2-openwrt
sudo tar --numeric-owner --same-owner --same-permissions -xzpf "$archive" -C /mnt/nslu2-openwrt
sudo test -x /mnt/nslu2-openwrt/sbin/init
sudo ls -ld /mnt/nslu2-openwrt/etc /mnt/nslu2-openwrt/sbin/init
sudo sync
sudo umount /mnt/nslu2-openwrt
```

Run tar as root so ownership, modes, symlinks, and device nodes are retained. [GNU tar manual](https://www.gnu.org/software/tar/manual/html_node/Attributes.html) The key should contain only this root partition for the first boot, so Linux enumerates it as `/dev/sda1`. Insert it into the NSLU2 only while the board is powered off. Keep the old key detached and save the new key's partition-table and filesystem details in the [boot session template](../tests/boot-session-template.md).

The first extraction on this project found an executable `/sbin/init` but no `/etc/config/network`; see the [USB preparation record](../tests/usb-rootfs-prep-2026-12-08.md). This is consistent with OpenWrt's first-boot design: the [2025-06-14 boot script](https://github.com/openwrt/openwrt/blob/53b213b99b9ff801336a44354b9f163847b2a13b/package/base-files/files/etc/init.d/boot) invokes [`config_generate`](https://github.com/openwrt/openwrt/blob/53b213b99b9ff801336a44354b9f163847b2a13b/package/base-files/files/bin/config_generate), which creates `/etc/config/network` if absent, and the [NSLU2 board script](https://github.com/openwrt/openwrt/blob/53b213b99b9ff801336a44354b9f163847b2a13b/target/linux/ixp4xx/base-files/etc/board.d/02_network) selects DHCP on `eth0`. These sources predate the published archive by one day; the owner also checked the archived NSLU2 DHCP rule. The following command verifies another copy of the archive:

```sh
archive=out/mini-os/openwrt-2025/rootfs.tar.gz
tar -tzf "$archive" | grep -E '(^|/)(bin/config_generate|etc/init.d/boot|etc/board.d/02_network)$'
entry=$(tar -tzf "$archive" | awk '/(^|\/)etc\/board.d\/02_network$/ {print; exit}')
test -n "$entry" && tar -xOzf "$archive" "$entry" | grep -A6 -B3 'linksys,nslu2'
```

The [RAM-only TFTP transfer](../tests/tftp-ram-transfer-2026-12-08.md) is already verified. Kernel entry and USB root mounting remain later tests; no step above writes the NSLU2's flash.
