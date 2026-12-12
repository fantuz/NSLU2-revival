# Hardware intake and original-media preservation

**Status:** Unit A has partial RedBoot, serial, RAM-boot and network evidence. Its
formal power and media inventory is incomplete, and Units B and C still need the
full intake below. Keep observations linked to the physical unit that produced
them rather than treating Unit A's results as fleet evidence.

## Power

The [Linksys NSLU2 datasheet](https://downloads.linksys.com/downloads/datasheet/1224638865078/NSLU2-EU_V10_DS_NC.pdf) specifies an external **5 V DC / 2 A** supply. The [user guide](https://downloads.linksys.com/downloads/userguide/NSLU2-EU_V10_UG_D-WEB.pdf) states 5 V DC, maximum 2 A. A replacement should provide regulated 5 V DC with a current rating of at least 2 A.

The manufacturer documents consulted do not specify barrel dimensions or polarity. For each candidate adapter, record its output label, polarity diagram, connector fit, and measured center-to-shell voltage before connecting it. Do not infer polarity from Linksys branding or from a matching 5 V / 2 A label. An old adapter may also need testing under load if a unit behaves inconsistently.

## Identify all three units

Assign removable labels **A**, **B**, and **C**. Photograph each unit's front, back, power jack, original PSU label, and any attached USB media. Record the serial number, MAC address, board markings if opened, adapter identification, visible modifications, and LED behavior in a private inventory; publish only redacted details in [the inventory template](../tests/unit-inventory-template.md).

Keep track of which USB port holds the surviving memory device. The [original Linksys setup guide](https://downloads.linksys.com/downloads/nslu2_qi.pdf) shows a flash key in Disk 2, while the [recent OpenWrt setup](https://dflund.se/~triad/krad/linksys-nslu2/) expects its root filesystem in the port nearest power. Port position alone does not identify the filesystem or firmware.

Use one of the units without original media for the first experimental TFTP and firmware work. Image the original key **before** powering its NSLU2 with that key inserted. Capture that unit's first boot log with the original key detached; use a clone on a different key for later USB boot tests.

## Preserve the inserted USB device

1. Photograph it in place and label its unit and port. Power the NSLU2 **off and unplug it** before removing the device; [Linksys says the NSLU2 is not hot-swappable](https://downloads.linksys.com/downloads/nslu2_qi.pdf).
2. On a Linux host, disable automount before inserting the key. Identify its **whole-device** path and size with `lsblk`; check that no partition is mounted. Resolve the `/dev/disk/by-id/usb-...` symlink and confirm it points to the whole device, not a `-partN` partition, with the expected capacity. A hardware write blocker is ideal. Linux `blockdev --setro` can mark the identified block device read-only; verify with `blockdev --getro`. This software setting does not protect an already mounted filesystem. [blockdev manual](https://man7.org/linux/man-pages/man8/blockdev.8.html)
3. Image the entire device to a file on a different disk, preserving a rescue map. For a confirmed whole-device source such as `/dev/disk/by-id/usb-...`, the first pass is:

   ```sh
   sudo ddrescue -n /dev/disk/by-id/usb-... /safe/destination/original-key.img /safe/destination/original-key.map
   sha256sum /safe/destination/original-key.img
   ```

   Replace every placeholder only after checking the source and destination. `-n` skips the slow scraping phase; the map permits a later retry if reads fail. [ddrescue manual](https://man.archlinux.org/man/ddrescue.1)
4. Record image size, SHA-256, read errors, partition table, filesystem types, and UUIDs. Inspect the **image**, leaving the original key aside. If an ext3/ext4 filesystem must be mounted for inspection, use a read-only loop device and `ro,noload`: the [Linux ext4 guide](https://www.kernel.org/doc/html/next/admin-guide/ext4.html) notes that a plain read-only mount may replay the journal and write to a dirty filesystem.

The repository is public. Keep the raw image and unredacted contents outside GitHub until they have been checked for personal files, credentials, and keys. Record hashes and redacted observations here. Make any repaired or experimental USB filesystem on a **different key**.
