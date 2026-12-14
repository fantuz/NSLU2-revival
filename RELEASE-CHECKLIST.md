<!-- SPDX-License-Identifier: GPL-2.0-only -->
# Release checklist

This checklist governs the RAM/TFTP diagnostics release family. Publishing is
manual. CI may create a candidate archive while publication remains blocked.

## Scope and version

- [ ] Release tag and title match the curated notes.
- [ ] Tag points to the reviewed commit.
- [ ] The release is marked as a pre-release.
- [ ] Scope says RAM/TFTP only, never flash.
- [ ] No claim is made for USB root, procd as PID 1, Linux 6.18 hardware, or
      Debian unless separate evidence exists.

## Licensing and provenance

- [ ] release/components.json has publication_status set to publishable.
- [ ] Every blocker in SOURCE-PROVENANCE.md is resolved.
- [ ] Linux corresponding source/config/patches match the exact kernel binary.
- [ ] BusyBox and other GPL corresponding source are attached beside binaries.
- [ ] musl and compiler-runtime notices are complete.
- [ ] NPE-B matches the authoritative firmware and Intel notice is included.
- [ ] No third-party file is relabeled as project-owned GPL material.

## Build and artifact

- [ ] Tag build is green.
- [ ] Two independent packaging passes are byte-identical.
- [ ] Diagnostics version, boot arguments, load ranges, sizes, SHA-256 values,
      and POSIX checksums match RELEASE-MANIFEST.json.
- [ ] The payload pair matches the reviewed hardware candidate or a new pin has
      been approved.
- [ ] The archive contains only the allowlist.
- [ ] Archive SHA-256 is published outside the archive.
- [ ] No factory image, full rootfs, native helper, fixture, staging tree, raw
      log, token, credential, or private-media content is present.

## Hardware gate

- [ ] Gate A RAM/network and denied/accepted token evidence passed.
- [ ] Gate B exact-media read-only USB campaign passed with zero writes.
- [ ] Gate C front-button power-off passed after clean unmount.
- [ ] USB-free reboot returned to a fresh RedBoot banner.
- [ ] Result record is redacted and linked.
- [ ] The accepted one-boot token is absent from every public file.

## Publication

- [ ] README-FIRST commands and checksum values were reviewed.
- [ ] Curated notes separate proven results from pending work.
- [ ] Draft release and every attachment were reviewed before publication.
- [ ] Release URL and immutable asset hashes were added to the evidence ledger.
- [ ] Relevant issues were updated without closing unfinished hardware work.
