<!-- SPDX-License-Identifier: GPL-2.0-only -->
# Read this first: NSLU2 RAM diagnostics v7

This bundle is a RAM/TFTP diagnostic candidate for the original 32 MiB Linksys
NSLU2. It is not a flash image, not a generic installer, and not a qualified
OpenWrt USB-root release.

## Absolute safety boundary

Never use these files with RedBoot fis, fconfig, upgrade, or another
flash-writing command. Load them only into the RAM addresses below. Power loss
or reboot removes the diagnostic system.

Keep original media disconnected. The USB inspection is bound to the recorded
expendable SanDisk device identity, NSLU2ROOT label, and ext4 UUID. A mismatch
must stop the test.

## Verify on the host

From the extracted bundle directory:

    sha256sum -c SHA256SUMS
    cksum nslu2-usb-inspection-initramfs.cpio       nslu2-usb-inspection-kernel.bin
    cat POSIX-CKSUMS

Use the two diagnostics-v7 files together. The kernel's appended device tree
records the end address of this exact initramfs.

| Payload | Bytes | SHA-256 | POSIX checksum |
| --- | ---: | --- | --- |
| nslu2-usb-inspection-initramfs.cpio | 755596 | 25a483527e9ce5a34522a339ed6490f6cd9da99fb9fd53d61d1cbf11cc7c6e3f | 1247531511 755596 |
| nslu2-usb-inspection-kernel.bin | 3141227 | 0f77f169b4c7e331e4071b7c5f79b95bef1680a074d4459965fb32c172dfe467 | 1754742716 3141227 |

Do not continue if any value differs.

## RedBoot load sequence

Replace TFTP_SERVER with the Linux host address. Load the initramfs first and
the kernel last:

    load -r -b 0x01d00000 -h TFTP_SERVER nslu2-usb-inspection-initramfs.cpio
    cksum -b 0x01d00000 -l 0x000b878c

Require:

    POSIX cksum = 1247531511 755596

Then:

    load -r -b 0x01000000 -h TFTP_SERVER nslu2-usb-inspection-kernel.bin
    cksum -b 0x01000000 -l 0x002fee6b

Require:

    POSIX cksum = 1754742716 3141227

Only after both checks match:

    exec 0x01000000

## Hardware campaign

Use the v7 plan from the same source revision as the candidate. Check that
its two payload hashes match the table above before proceeding.

https://github.com/fantuz/NSLU2-revival/blob/7192ebc8bab2fa525b3ab647f3e8185fdf3c6d42/tests/combined-usb-power-control-hardware-plan.md

Both USB ports remain empty through RAM attestation. Insert only the approved
expendable key when Gate B requests it. Save and redact the four RAM-backed
reports before testing the front Power button.

The release manifest may say publication_status=blocked. That status is
intentional until corresponding-source/provenance and hardware qualification
are complete.
