<!-- SPDX-License-Identifier: GPL-2.0-only -->
# Source and release provenance

This ledger separates reproducible build inputs from material that is not yet
cleared for public binary redistribution.

## Current diagnostics-v7 identity

The RAM-only v7 pair was built from commit
`ed2ae553ca8483974503e1c6301ade3a82a29c2d` in
[run 49415778599](https://github.com/fantuz/NSLU2-revival/actions/runs/49415778599)
and reproduced in [run 49416715424](https://github.com/fantuz/NSLU2-revival/actions/runs/49416715424).
The v6 failure and temporary retry are recorded in the
[Unit A report](tests/unit-a-ram-usb-power-2026-12-15.md).
The unmodified v7 pair still requires hardware qualification.

| Payload | Bytes | SHA-256 | POSIX checksum |
| --- | ---: | --- | --- |
| nslu2-usb-inspection-initramfs.cpio | 755596 | 25a483527e9ce5a34522a339ed6490f6cd9da99fb9fd53d61d1cbf11cc7c6e3f | 1247531511 755596 |
| nslu2-usb-inspection-kernel.bin | 3141227 | 0f77f169b4c7e331e4071b7c5f79b95bef1680a074d4459965fb32c172dfe467 | 1754742716 3141227 |

Boot arguments:

    console=ttyS0,115200n8 root=/dev/ram ro rdinit=/init

These values identify a candidate, not permission to publish it.

## Pinned build inputs

- Published OpenWrt rootfs SHA-256:
  f442b9d7e7f93c39aa7ad57812ce0f42f43d81f08742f3fd4820be4c5b0eda97
- Extracted raw 6.12.33 kernel SHA-256:
  a4dde8bab2dec277bdc8717b0576f7a9a033d079dd7f7443117a18a805e5e0d9
- BusyBox 1.37.0 source SHA-256:
  3311dff32e746499f4df0d5df04d7eb396382d7e108bb9250e7b519b837043a4
- OpenWrt 25.12.5 toolchain SHA-256:
  12e7da4cebbb2f14bde1ad57575ba5388c5b53d16bb4efc7fb4cfd91176d49e6
- slugimage.pl source commit:
  6ffeea6a003e522200170da4e431cf1009d3b0d2

The exact URLs and transformations are executable in
scripts/prepare-mini-os.sh, scripts/build-usb-inspection-rootfs.sh, and
scripts/make-usb-inspection-ram-probe.py.

## Publication blockers

1. Map the Linux 6.12.33 binary to exact corresponding source, configuration,
   patches, and build scripts.
2. Produce a companion corresponding-source archive for BusyBox and every
   project-built GPL executable.
3. Record the exact musl revision and audit linked compiler runtime objects.
4. Verify NPE-B byte identity against linux-firmware and ship Intel's notice.
5. Complete the diagnostics-v7 Gate A/B/C hardware record without publishing
   the one-boot login token.
6. Rebuild from the release tag and require byte-identical payload hashes.

release/components.json is fail-closed while any item remains unresolved.

## Release archive policy

The curated archive contains only the two payloads, their manifests and
checksums, operator safety instructions, build identity, and license/provenance
documents. It excludes the factory image, full OpenWrt rootfs, native CI
helpers, ext4 fixtures, staging trees, raw logs, tokens, and private media.

The Actions artifact is a build record, not the distributable release asset.
