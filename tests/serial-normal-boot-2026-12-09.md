# Serial normal boot — 2026-12-09

**Status:** A receive-only 115200 8N1 capture established the original flash boot chain and the immediate reason its Debian root mount fails with the expendable key. It has not captured the experimental 2025 OpenWrt RAM `exec`.

## Setup

The NSLU2 was observed from a Windows host on COM8 with only serial receive and ground intended. The capture opened COM8 after PuTTY closed; it did not transmit serial data, assert DTR/RTS, or write NSLU2 flash. The original Debian USB key remained detached. The inserted expendable 4 GB key was the previously prepared single-partition mini-rootfs key. The raw serial log stays local because it contains hardware identifiers.

## Observed normal boot

1. OEM RedBoot 1.92 (ROMRAM, built 2004-02-03) reported 32 MB RAM and executed its `boot;exec 0x01d00000` flash boot script.
2. APEX 1.4.15.2 loaded the kernel from `fis://kernel` and ramdisk from `fis://ramdisk`.
3. Debian Linux `2.6.26-2-ixp4xx` (Lenny build `2.6.26-26lenny2`) started. Its kernel command line included `console=ttyS0,115200`.
4. USB EHCI, mass storage, and the expendable flash device initialized. The device enumerated as `sda` with **`sda1` only**.
5. The initramfs waited for a root filesystem and reported that **`sda2` does not exist**, then entered the `(initramfs)` rescue shell. Output around the error was interleaved with shell prompts, so the full diagnostic sentence was not recovered cleanly.

This normal-boot root failure is expected with the current single-partition test key: the old Debian boot expects a second partition that is absent. The capture demonstrates a working original RedBoot → APEX → Debian kernel → USB enumeration path. It does **not** establish that the separate OpenWrt raw RAM image boots.

## Unwanted serial input

Without anyone typing, the rescue shell repeatedly tried to execute fragments of its own output, including `initramfs`, `sda2`, and `ALERT!`. A read-only direct COM8 capture observed this while PuTTY was closed, so PuTTY's local display echo does not explain it. The owner checked J2 pins 2 and 3 with a multimeter and found no hard continuity bridge. The input path remains unknown; possible electrical pickup or an internal loopback has not been verified. Readable kernel output is available, so the next RAM boot can still be diagnosed.

## Next test

With the NSLU2 powered off and both USB keys detached, capture COM8 from power-on, catch RedBoot over Ethernet, load the previously checked uncompressed cpio and patched 2025 OpenWrt kernel into RAM, verify both RedBoot checksums, and issue plain `exec`. Record the first kernel lines or the last line before silence. Do not use flash-write commands.
