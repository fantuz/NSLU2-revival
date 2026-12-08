# Prepare a fresh USB root filesystem

**Status:** procedure for the expendable key; no prepared USB root filesystem has yet been confirmed on an NSLU2. The owner reported a 7.5 GB Cruzer Blade with an MBR but no partition and a leftover whole-disk `iso9660` signature. The original key must remain separate.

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
sudo test -f /mnt/nslu2-openwrt/etc/config/network
sudo sync
sudo umount /mnt/nslu2-openwrt
```

Run tar as root so ownership, modes, symlinks, and device nodes are retained. [GNU tar manual](https://www.gnu.org/software/tar/manual/html_node/Attributes.html) The key should contain only this root partition for the first boot, so Linux enumerates it as `/dev/sda1`. Insert it into the NSLU2 only while the board is powered off. Keep the old key detached and save the new key's partition-table and filesystem details in the [boot session template](../tests/boot-session-template.md).

The [RAM-only TFTP transfer](../tests/tftp-ram-transfer-2026-12-08.md) is already verified. Kernel entry and USB root mounting remain later tests; no step above writes the NSLU2's flash.
