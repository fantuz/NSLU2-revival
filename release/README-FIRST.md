<!-- SPDX-License-Identifier: GPL-2.0-only -->
# Read this first: NSLU2 RAM diagnostics v6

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

The frozen diagnostics-v6 pair is:

| Payload | Bytes | SHA-256 | POSIX checksum |
| --- | ---: | --- | --- |
| nslu2-usb-inspection-initramfs.cpio | 755172 | 3b50824a3d083f2a57ae92ab58798643934d4d4d88497042ce2b5d0265df2f25 | 2089698460 755172 |
| nslu2-usb-inspection-kernel.bin | 3141227 | b792b6b1547e6038fa002bf608c8e4f6775f8b8cdf3821e720ca5a7d12e387a6 | 472531521 3141227 |

Do not continue if any value differs.

## RedBoot load sequence

Replace TFTP_SERVER with the Linux host address. Load the initramfs first and
the kernel last:

    load -r -b 0x01d00000 -h TFTP_SERVER nslu2-usb-inspection-initramfs.cpio
    cksum -b 0x01d00000 -l 0x000b85e4

Require:

    POSIX cksum = 2089698460 755172

Then:

    load -r -b 0x01000000 -h TFTP_SERVER nslu2-usb-inspection-kernel.bin
    cksum -b 0x01000000 -l 0x002fee6b

Require:

    POSIX cksum = 472531521 3141227

Only after both checks match:

    exec 0x01000000

## Hardware campaign

Follow the maintained plan rather than improvising commands:

https://github.com/fantuz/NSLU2-revival/blob/main/tests/combined-usb-power-control-hardware-plan.md

Both USB ports remain empty through RAM attestation. Insert only the approved
expendable key when Gate B requests it. Save and redact the four RAM-backed
reports before testing the front Power button.

The release manifest may say publication_status=blocked. That status is
intentional until corresponding-source/provenance and hardware qualification
are complete.
