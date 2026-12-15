<!-- SPDX-License-Identifier: GPL-2.0-only -->
# Contributing

Thank you for helping revive the Linksys NSLU2. Changes must preserve the
project's non-destructive recovery boundary and distinguish measured hardware
evidence from design work.

## License and sign-off

Original contributions to this repository are accepted under
GPL-2.0-only. Third-party material keeps its original license and must not be
relicensed under the project license.

**Developer Certificate of Origin (DCO) sign-off is optional for all
contributors.** Commits without a `Signed-off-by` line are welcome.
The same licensing, source attribution, testing and evidence requirements
apply to every contribution.

If you choose to certify the [Developer Certificate of Origin 1.1](https://developercertificate.org/),
use `git commit -s` to add your sign-off.

## Evidence and safety rules

- Never add private USB images, credentials, diagnostic login tokens, raw
  unredacted serial logs, or private inventory records.
- Never add a RedBoot flash-writing command to a working procedure without a
  separately reviewed recovery design and explicit maintainer authorization.
- Label results as CI-only, offline, hardware-observed, or inferred.
- Record exact source URLs, revisions, hashes, toolchains, commands, and
  hardware identifiers in redacted form.
- Keep RAM-only diagnostics, writable USB handoff work, and flash experiments
  in separate artifacts and pull requests.
- Do not change the frozen diagnostics-v7 payload while its first combined
  hardware campaign is pending.

## Third-party additions

A contribution that downloads, copies, embeds, links, or redistributes
third-party material must provide:

1. authoritative origin and immutable version;
2. cryptographic hash;
3. SPDX identifier or verbatim license reference;
4. redistribution and notice requirements;
5. corresponding-source location where required; and
6. a clear update to release/components.json and THIRD-PARTY-NOTICES.md.

Unknown provenance blocks binary publication.

## Tests

Run the relevant existing workflow and add negative tests for every new safety
gate. Release packaging changes must pass:

    python3 -m unittest tests/test_package_ram_diagnostics_release.py

Hardware success does not replace deterministic or negative CI fixtures.

## Security reports

Follow SECURITY.md. Do not place secrets, accepted diagnostic tokens, private
media, or exploitable details in a public issue.
