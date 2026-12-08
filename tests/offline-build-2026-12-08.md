# Offline build and image inspection — 2026-12-08

**Scope:** GitHub-hosted Linux build and publisher-image inspection. No NSLU2 has been powered, booted, or flashed by this project. The original USB key was not accessed.

## APEX second-stage loader

The [APEX build run](https://github.com/fantuz/NSLU2-revival/actions/runs/48013306914) completed successfully on Ubuntu 24.04 using GCC 13.3.0 for `arm-linux-gnueabi`, explicit big-endian flags, and [`linusw/apex` commit `483e18aa`](https://github.com/linusw/apex/commit/483e18aa133d5e25866570c29b124530b2d1e0d3). The selected `openwrt-nslu2-armeb_config` passed checks for NSLU2, big endian, 8 MiB NOR flash, and 32 MiB SDRAM.

| Output | Size | SHA-256 |
| --- | ---: | --- |
| `apex.bin` (raw loader) | 54,884 bytes | `1d17a7e1bdfd915332fd56bd0b3bd0b5083b1d6608881c0e48c11488afba798f` |
| `apex` (ELF) | 293,744 bytes | `ff1e6d6cab1d1ffcfe773417c419d498024fe519505e12c15ef4163e0c0bfdad` |
| `apex.config` | — | `bb20d895b7329747605ffa68c7108d6b34fa0599136b7fa798f36e1c3dc8bb95` |

`readelf` reports ELF32, big-endian ARM, entry address `0x01d00000`. The [run artifact](https://github.com/fantuz/NSLU2-revival/actions/runs/48013306914/artifacts/16147125587) contains the loader, ELF, config, manifest, and build log. The older APEX build emitted nonfatal Kconfig/compiler/linker warnings; the binary has not yet been executed on a board. `apex.bin` is **not** a flash-ready NSLU2 firmware image.

## NetBSD 10.2 NSLU2 kernel

The [NetBSD preparation job](https://github.com/fantuz/NSLU2-revival/actions/runs/48014110039) fetched the publisher's `netbsd-NSLU2.bin.gz` from its [10.2 kernel directory](https://wwwcdn.netbsd.org/pub/NetBSD/NetBSD-10.2/evbarm-earmv5eb/binary/kernel/), matched it to the published SHA-512 manifest, and decompressed it. The compressed file's release SHA-512 was `3e1f5eb30cb2f6e0ea1da18a2627c621f1c28b37f98255ed2b40606305f5d9b60a18684caf63524f97d588b16fc2ef95797d14721dc8c2862a6c4d0d366eec0e`.

| Output | Size | SHA-256 |
| --- | ---: | --- |
| `netbsd-NSLU2.bin.gz` | 1,922,901 bytes | `e15590869a48d409a7b48976e4dca3a39272fb4e76bf139be70cbf11d6121e33` |
| `netbsd-NSLU2.bin` (RAM candidate) | 4,072,020 bytes | `e0436b9da931fb9e95169d441e8386a575506081557c2f66a01238c9f0290d44` |

The [artifact](https://github.com/fantuz/NSLU2-revival/actions/runs/48014110039/artifacts/16145718518) contains the raw and compressed kernel, release checksum, and manifest. A release checksum establishes file integrity against the publisher's manifest; the kernel still needs a serial/TFTP hardware test.

## OpenWrt 2025 published pair

The [OpenWrt preparation job](https://github.com/fantuz/NSLU2-revival/actions/runs/48014110039) fetched the [published pair](https://dflund.se/~triad/krad/linksys-nslu2/), checked the root filesystem archive with `gzip -t`, and used OpenWrt [`slugimage.pl` at commit `6ffeea6a`](https://github.com/openwrt/openwrt/blob/6ffeea6a003e522200170da4e431cf1009d3b0d2/scripts/slugimage.pl) to unpack the factory container. The extracted kernel was identified by `file` as a **big-endian ARM Linux zImage**.

| Output | Size | SHA-256 |
| --- | ---: | --- |
| `factory.bin` | 8,388,608 bytes | `d743b21e09901ef1cd850b729b13d0816fc796c5be6ff310296ee28f2020def1` |
| `rootfs.tar.gz` | 2,999,828 bytes | `f442b9d7e7f93c39aa7ad57812ce0f42f43d81f08742f3fd4820be4c5b0eda97` |
| `apex-from-factory.bin` | 54,576 bytes | `750b2197d20e61a95f4d51d8c9c9020c915188357ba8c2e69ad1ad47bedc0e82` |
| `openwrt-raw-kernel.bin` (RAM candidate) | 3,141,155 bytes | `a4dde8bab2dec277bdc8717b0576f7a9a033d079dd7f7443117a18a805e5e0d9` |

The [artifact](https://github.com/fantuz/NSLU2-revival/actions/runs/48014110039/artifacts/16147340166) contains the extracted loader and raw kernel plus a hash manifest. The published root filesystem is downloaded separately. Two runs fetched and extracted files with the same SHA-256 values listed above. These values identify what the jobs fetched; the publisher did not provide a signed manifest here. The factory container must not be used as a raw TFTP kernel.

GitHub Actions reported that these artifacts expire on **2027-03-08**. The scripts and source links remain in the repository so the preparations can be repeated. Hardware boot commands and RAM addresses await a serial RedBoot log from one of the actual units.
