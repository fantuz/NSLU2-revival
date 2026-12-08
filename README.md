# NSLU2 revival

A proof of concept for running a recent Linux kernel on an original Linksys NSLU2 (Intel IXP420, 32 MiB RAM, 8 MiB flash) with its root filesystem on USB. This repository records sources, repeatable procedures, firmware provenance, and observed results.

## Status — 2026-12-08

| Item | Evidence |
| --- | --- |
| Modern Linux on NSLU2 | [Linus Walleij reports a real NSLU2 boot](https://dflund.se/~triad/krad/linksys-nslu2/) with Linux 6.12.33 and an OpenWrt USB root filesystem on 2025-06-15. This is an external result, not a test of our unit. |
| Our unit | Its former Debian USB key is missing or corrupt. The contents of its flash and its present boot failure have not yet been measured. |
| First experiment | Capture the serial boot log, inspect RedBoot without writing flash, then attempt a TFTP kernel boot from RAM with a prepared USB root filesystem. |
| Debian | Debian 13 `armel` is a possible later experiment using a custom little endian kernel. There is no verified Debian 13 boot on this NSLU2. |

## Project files

- [Sources and artifacts](docs/sources.md): published downloads and reusable upstream code.
- [Inspect and recover the unit](docs/recovery.md): serial connection, boot diagnosis, and RedBoot recovery.
- [TFTP boot from RAM](docs/tftp-boot.md): proposed test sequence and pass criteria.
- [Boot session template](tests/boot-session-template.md): record exact commands and observed results.
- [Firmware inventory](firmware/README.md): provenance requirements for images saved here later.

The first milestone is a **measured boot on the actual unit**. No firmware image has been built or flashed by this project yet. Keep the existing RedBoot and SysConf partitions intact while establishing a working RAM boot path.


