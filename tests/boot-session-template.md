# Boot session — YYYY-MM-DD

**Status:** template only; no result has been recorded.

Use the focused [combined hardware result template](combined-hardware-result-template.md)
for the diagnostics-v6 RAM, USB and power campaign. This generic template remains
useful for bootloader, kernel and early userspace experiments.

## Hardware and existing state

- NSLU2 board revision / markings:
- Serial adapter and signal level:
- USB port and key model:
- Existing flash firmware, if identifiable:
- Power-on LED sequence:

## Image provenance

- Kernel source URL and revision:
- Kernel file, size, SHA-256, endianness, appended DTB:
- Root filesystem archive URL and SHA-256:
- USB partition layout and filesystem:

## RedBoot inventory

Paste the full boot banner and read-only `help`, `version`, and `ip_address` output here. The OEM RedBoot 1.92 on our first unit rejects `fis list` and `fconfig -l`; note any differences on another unit. Remove any private network details before publishing.

## TFTP test

- Host and NSLU2 network addresses:
- TFTP server software and configuration:
- Exact RedBoot commands:
- Serial log file or pasted output:
- First failed stage or first shell prompt:
- `uname -a`, USB storage, and network observations:

## Result and next action

- Outcome: not run / bootloader / kernel / root mount / shell / network
- Evidence-backed diagnosis:
- Next change to test:
