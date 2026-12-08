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

## Freestanding ARMv5 userspace probe

The [probe build](https://github.com/fantuz/NSLU2-revival/actions/runs/48021212255) completed successfully with Ubuntu's `arm-linux-gnueabi-gcc` 13.3.0, `-march=armv5te`, explicit big-endian flags, and no C library. Its ELF header reports ARM, big endian, EABI5, and soft-float. The build checked for no interpreter or shared-library dependency. A tar archive contains the binary as `/sbin/init` and `/dev/console` as character device 5:1.

| Output | Size | SHA-256 |
| --- | ---: | --- |
| `init` | 976 bytes | `fe0284713aa0660dcb2a18aac8c237d3227be38ac3d1d4fbfc0fd44d8ea45628` |
| `rootfs.tar` | — | `e0864bb9f7d3f9a2aca19172f6c6c17f32893bd8b0cfdfb22cd073bbb5f4ea59` |

The [artifact](https://github.com/fantuz/NSLU2-revival/actions/runs/48021212255/artifacts/16148124658) contains the binary, tar archive, ELF inspection, and manifest. This is a **USB root filesystem candidate**, not a bootloader, kernel, or flash image. It has no shell or network services; a serial console is needed to observe its marker. It has not been run on a board.

## Minimal static BusyBox USB root filesystem

The [BusyBox build](https://github.com/fantuz/NSLU2-revival/actions/runs/48022668831) completed successfully using the SHA-256-pinned [OpenWrt 25.12.5 IXP4xx toolchain](https://archive.openwrt.org/releases/25.12.5/targets/ixp4xx/generic/) (GCC 14.3.0, target `armeb-openwrt-linux-muslgnueabi`) and [BusyBox 1.37.0 source](https://sources.cdn.openwrt.org/busybox-1.37.0.tar.bz2). The source SHA-256 was `3311dff32e746499f4df0d5df04d7eb396382d7e108bb9250e7b519b837043a4`; the toolchain SHA-256 was `12e7da4cebbb2f14bde1ad57575ba5388c5b53d16bb4efc7fb4cfd91176d49e6`.

| Output | Size | SHA-256 |
| --- | ---: | --- |
| `busybox` | 181,384 bytes | `cdb06392abe65de52d5f907dc5a7b6c7cff35e85fe02ddb3b2dedb1e47415b68` |
| `busybox.config` | — | `bdbe6d17c20b0a1be24b46455a4a0081d1d062923f2436f0518edf0fb9920f36` |
| `mini-rootfs.tar.gz` | 100,807 bytes | `8da6e8925ed0ff44a0e1e6b57105e64344918769fd0abf58a03b972b9d357842` |

`file` identified the binary as ELF32, MSB/big-endian ARM EABI5, statically linked. The build verified that it has no ELF interpreter or shared-library dependency, that `/bin/sh` is installed, and that `/sbin/init` and `/dev/console` are present in the staged root filesystem. The [artifact](https://github.com/fantuz/NSLU2-revival/actions/runs/48022668831/artifacts/16151065787) holds the archive, binary, config, manifest, and build log. It is a **USB root filesystem**, not a flash image or standalone kernel. The [preparation procedure](../docs/mini-rootfs.md) requires a fresh key; hardware boot and compatibility with the published 2025 kernel remain untested.

Earlier BusyBox runs exposed a truncated CDN download, a deprecated `tc` applet against new headers, an unattended Kconfig choice, a missing large-file setting, and a missing `/sbin` staging directory. The final script uses the checksum-pinned archive host, a deliberately small applet set, and explicit ELF and filesystem checks.

GitHub Actions reported that these artifacts expire on **2027-03-08**. The scripts and source links remain in the repository so the preparations can be repeated. A later [hardware RedBoot inventory](redboot-first-session-2026-12-08.md) established one unit's RAM range; the [first TFTP stage](../docs/tftp-boot.md) will test a RAM transfer and checksum without executing the kernel.

## LED-observable minimal USB root filesystem

The [follow-up build](https://github.com/fantuz/NSLU2-revival/actions/runs/48051720602) completed successfully from script commit `3d8af8bc375a9137730b4f90f6143d870f993628`. It retains the same 181,384-byte static big-endian BusyBox (`cdb06392abe65de52d5f907dc5a7b6c7cff35e85fe02ddb3b2dedb1e47415b68`) and adds an early `/sbin/init` LED marker. That script disables the red status heartbeat, sets red steady on, lights both green disk LEDs, attempts to remount the USB root read-only, and then enters the existing serial shell loop.

| Output | Size | SHA-256 |
| --- | ---: | --- |
| `mini-rootfs.tar.gz` (LED probe) | 101,102 bytes | `b48b72b1a12d0569878e31d97bce43646b1a6d03e597206dc93e2f5080d62e17` |

The [build artifact](https://github.com/fantuz/NSLU2-revival/actions/runs/48051720602/artifacts/16164035469) contains the archive and manifest. The earlier archive remains available from its own run. One intermediate follow-up run failed during BusyBox source download with curl HTTP/2 error 92; the final script forces HTTP/1.1 and retries transient errors. This artifact has not been booted on the NSLU2. It has no DHCP client or SSH server, so a successful hardware test must be judged by the [visible LED marker](../docs/mini-rootfs.md), not by a network lease.
