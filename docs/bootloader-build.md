# Building an NSLU2 second-stage bootloader

**Status:** build procedure and source selection. No binary from this project has been booted on an NSLU2. Record compilation results separately from hardware results.

## Which component are we building?

| Component | Role on the NSLU2 | This experiment |
| --- | --- | --- |
| RedBoot | The factory first-stage loader starts at power-on and provides recovery and network loading. | Keep the unit's existing RedBoot. |
| Unslung | A modified Linksys Linux firmware whose boot scripts can move the root filesystem to USB. | Use its USB-root idea and historical procedures as references; it was not a replacement bootloader. |
| APEX | A small second-stage loader, historically placed where RedBoot expects a kernel, that can start a larger Linux image. | Rebuild an NSLU2-specific APEX binary and test it before considering flash packaging. |

The distinction is documented by the [2007 NSLU2 account in USENIX ;login:](https://www.usenix.org/system/files/login/articles/609-chak.pdf) and [Debian's explanation of its RedBoot → APEX → Linux chain](https://www.cyrius.com/debian/nslu2/boot/). Debian retained RedBoot so its recovery path survived an APEX or kernel failure.

## Pinned upstream source

[OpenWrt's APEX package recipe](https://git.openwrt.org/openwrt/openwrt/tree/?path=package/boot/apex/Makefile) pins [`linusw/apex`](https://github.com/linusw/apex) to commit `483e18aa133d5e25866570c29b124530b2d1e0d3` (`1.6.10-openwrt`). Use its [`openwrt-nslu2-armeb_config`](https://github.com/linusw/apex/blob/483e18aa133d5e25866570c29b124530b2d1e0d3/src/mach-ixp42x/openwrt-nslu2-armeb_config) for a standard 8 MiB, 32 MiB NSLU2. That config selects the IXP420, big-endian ARM, machine number 597, 115200-baud serial console, and APEX load address `0x01d00000`. It is not the `16mb` or little-endian variant.

The [pinned APEX build notes](https://github.com/linusw/apex/blob/483e18aa133d5e25866570c29b124530b2d1e0d3/README) describe its kernel-style configuration and cross-compiler prefix. The repository's `scripts/build-apex.sh` uses an Ubuntu `arm-linux-gnueabi` cross compiler with explicit big-endian flags. It fetches the pinned source and runs:

```sh
make ARCH=arm openwrt-nslu2-armeb_config
make ARCH=arm CROSS_COMPILE=arm-linux-gnueabi- KBUILD_HAVE_NLS=no \
  KCFLAGS='-std=gnu17 -mbig-endian -fno-pie' KAFLAGS=-mbig-endian \
  LDFLAGS=-EB clean all
```

From a Linux host or WSL, run:

```sh
bash scripts/build-apex.sh
```

The script supplies the experimental big-endian compiler and linker flags, validates the resulting ARM big-endian ELF, and saves `apex`, `apex.bin`, the config, manifest, and build log in `out/apex-nslu2/`. The little-endian Ubuntu cross compiler may still fail to link a big-endian loader; if so, use OpenWrt's native `armeb` toolchain. Preserve the compiler version, source commit, output sizes, and SHA-256 with each candidate binary. A reproducible build result establishes that the toolchain produced files; it does not establish that the code boots on the user's board.

## Validation before hardware testing

1. Check that the source checkout is exactly the pinned commit and the selected config is `openwrt-nslu2-armeb_config`.
2. Inspect the built ELF with `readelf -h` for ARM and big-endian encoding; inspect the raw `apex.bin` size and hash. Debian's historical Loader partition was 128 KiB, so a larger binary cannot fit that layout.
3. Keep `apex.bin` and any host build outputs separate from a packaged NSLU2 firmware image. Capture the unit's RedBoot banner and flash layout over serial before constructing a RAM-load test.
4. Test from RAM first using commands confirmed against that particular RedBoot instance. Log the serial result and any reset behavior in a boot session record.

The [Debian boot-process description](https://www.cyrius.com/debian/nslu2/boot/) explains why flash packaging is a separate step: stock RedBoot expects Sercomm headers at hard-coded offsets, while the Debian APEX layout splits the kernel and places a header inside that split. A raw `apex.bin` must not be treated as a flash-ready image. A firmware package also needs its own size, header, partition, and recovery checks before any write to flash.

This build is a historical compatibility experiment. A modern kernel and USB-root system are separate artifacts, covered by the [TFTP RAM-boot plan](tftp-boot.md).
