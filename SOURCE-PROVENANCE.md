<!-- SPDX-License-Identifier: GPL-2.0-only -->
# Source and release provenance

This ledger separates reproducible build inputs from material that is not yet
cleared for public binary redistribution.

## Current diagnostics-v6 identity

The accepted RAM-only pair was first pinned at project payload commit
0cfa0f263b21d37cd8946bde88e731449d354498 and reproduced by later main CI.

| Payload | Bytes | SHA-256 | POSIX checksum |
| --- | ---: | --- | --- |
| nslu2-usb-inspection-initramfs.cpio | 755172 | 3b50824a3d083f2a57ae92ab58798643934d4d4d88497042ce2b5d0265df2f25 | 2089698460 755172 |
| nslu2-usb-inspection-kernel.bin | 3141227 | b792b6b1547e6038fa002bf608c8e4f6775f8b8cdf3821e720ca5a7d12e387a6 | 472531521 3141227 |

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
5. Complete the diagnostics-v6 Gate A/B/C hardware record without publishing
   the one-boot login token.
6. Rebuild from the release tag and require byte-identical payload hashes.

release/components.json is fail-closed while any item remains unresolved.

## Release archive policy

The curated archive contains only the two payloads, their manifests and
checksums, operator safety instructions, build identity, and license/provenance
documents. It excludes the factory image, full OpenWrt rootfs, native CI
helpers, ext4 fixtures, staging trees, raw logs, tokens, and private media.

The Actions artifact is a build record, not the distributable release asset.
