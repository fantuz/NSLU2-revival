<!-- SPDX-License-Identifier: GPL-2.0-only -->
# Third-party notices

The GPL-2.0-only license at the repository root covers original
NSLU2-revival material only. It does not relicense upstream source, binaries,
firmware, toolchains, or referenced downloads.

The machine-readable companion to this inventory is release/components.json.
A status of blocked means that the component may be used for private hardware
validation but must not be attached to a public project release.

## Linux 6.12.33 kernel

- License: GPL-2.0-only.
- Current origin: extracted from the independently published 2025 NSLU2
  OpenWrt factory image.
- Transformation: scripts/prepare-mini-os.sh extracts the raw kernel and
  scripts/make-usb-inspection-ram-probe.py changes the appended device tree.
- Publication status: blocked.
- Missing item: the exact OpenWrt source commit, kernel configuration, patch
  set, and build inputs corresponding to the distributed 6.12.33 binary.

The unrelated Linux 6.18.66 CI source snapshot is not corresponding source for
this kernel.

## BusyBox 1.37.0

- License: GPL-2.0-only. BusyBox may include separately licensed source files.
- Source: https://sources.cdn.openwrt.org/busybox-1.37.0.tar.bz2
- SHA-256: 3311dff32e746499f4df0d5df04d7eb396382d7e108bb9250e7b519b837043a4
- Configuration: out/usb-inspection-rootfs/busybox.config, produced by
  scripts/build-usb-inspection-rootfs.sh.
- Publication requirement: attach complete corresponding source, exact
  configuration, project build scripts, and GPL text beside any binary asset.

BusyBox documents its GPLv2-only policy at https://busybox.net/license.html.

## musl and compiler runtime

The static binaries are produced by the pinned OpenWrt 25.12.5
armeb/musl/GCC 14.3.0 toolchain. musl is MIT-licensed; its standard notice is
in LICENSES/MIT-musl.txt. The exact musl revision and any linked GCC runtime
objects must be recorded before binary publication. If GCC runtime objects are
present, preserve the applicable GCC Runtime Library Exception notice.

## Intel IXP4xx NPE-B firmware

- License: LicenseRef-LICENSE.ixp4xx.
- Firmware version recorded by linux-firmware: February 26, 2007.
- Required form: unmodified binary only.
- License text: LICENSES/LicenseRef-LICENSE.ixp4xx.txt.
- Authoritative inventory:
  https://gitlab.com/kernel-firmware/linux-firmware/-/raw/main/WHENCE
- Current project origin: extracted from the checksum-pinned upstream OpenWrt
  root filesystem during the diagnostic build.

A release must verify the embedded NPE-B hash against an authoritative
linux-firmware copy and reproduce Intel's notice.

## OpenWrt inputs and external root filesystem

OpenWrt contains material under multiple licenses. The project currently
references an independently published factory image and root filesystem; it
does not claim ownership of either. The full root filesystem and factory image
are excluded from the first project release. Their URLs, hashes, and
transformations remain recorded in scripts/prepare-mini-os.sh and
docs/sources.md.

## Project-generated payloads

The initramfs combines original GPL-2.0-only project scripts and binaries with
the third-party components above. The packaged kernel remains governed by the
Linux license and its corresponding-source requirements. Aggregation inside a
release archive does not replace any component license or notice.
