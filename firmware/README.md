# Firmware inventory

No firmware binary has been flashed or booted by this project. The [offline results](../tests/offline-build-2026-12-08.md) record a compiled APEX loader and inspected NetBSD/OpenWrt test inputs; the [sources list](../docs/sources.md) links the publisher's OpenWrt artifacts.

For each image retained here, record its source URL or repository revision, retrieval/build date, byte size, SHA-256, architecture and endianness, expected boot path (`TFTP raw kernel` or `NSLU2 flash container`), paired USB root filesystem, and an actual boot result in `tests/`. A filename alone does not establish which NSLU2 firmware layout it uses.

Keep raw TFTP kernels distinct from `factory.bin` flash containers. The [OpenWrt NSLU2 image recipe](https://github.com/openwrt/openwrt/blob/main/target/linux/ixp4xx/image/Makefile) packages APEX and the kernel with `slugimage.pl`; the external root filesystem is a separate artifact.
