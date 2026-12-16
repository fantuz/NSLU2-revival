# Outstanding work and issue plan

Updated December 16, 2026. This register tracks
every open issue and the additional audit findings. It does not close hardware
milestones, authorize flash writes or replace the issue-specific acceptance
criteria.

The [Unit A record](../tests/unit-a-ram-usb-power-2026-12-15.md) preserves the
original diagnostics-v6 failure, same-boot sysfs retry and physical power-off.
The [v7 run](../tests/unit-a-v7-2026-12-15.md) passed the first connector and
front-button tests. Gate A and the [Linux host checks](usb-host-preflight.md)
remain incomplete. Any later initramfs or kernel change requires
a new deterministic build, independent review and a new artifact pin.

## Work register

| Issue | Current evidence | Proposed improvement | Type and dependency | Artifact impact | Closure evidence |
| --- | --- | --- | --- | --- | --- |
| [#10](https://github.com/fantuz/NSLU2-revival/issues/10) fleet baseline | Unit A has RedBoot, serial, Linux 6.12 RAM, factory-MAC DHCP and shell evidence. Units B and C lack formal intake. | Complete dated power, identity, UART, RedBoot, recovery and original-media records for all three units with the fleet templates. | Hardware and documentation. Preserve original media first. | None. | Three redacted unit records with measured power and a tested read-only recovery route. |
| [#11](https://github.com/fantuz/NSLU2-revival/issues/11) RAM DHCP and shell | Unit A v7 restored the factory MAC, obtained a router lease and waited for CRNG. The operator confirmed `Denied` for the dummy token. The accepted session was logged. | Capture the download SHA-256 check and both RedBoot checksums alongside the redacted login transcript during the USB-free reboot test. A later diagnostic should attest DHCP provenance. | Hardware now. Later payload work is tracked in #55. | Current run none. Later attestation changes the CPIO and requires #48. | One current-pair record containing checksums, DHCP, denial, acceptance and shell evidence. |
| [#12](https://github.com/fantuz/NSLU2-revival/issues/12) USB root | Unmodified v7 inspected the spare with zero writes in three campaigns on one boot. | Complete the host backup and filesystem checks, then build a separate explicit-confirmation handoff that resolves the approved media and performs controlled `switch_root`. | Hardware first, then a separately reviewed artifact. Depends on #11. | The read-only run changes nothing. Use a separate handoff artifact. | `procd` as PID 1, USB at `/`, factory MAC, DHCP, shell, memory evidence, clean shutdown, clean host filesystem check and repeated cold boot. |
| [#13](https://github.com/fantuz/NSLU2-revival/issues/13) Linux 6.18 | Source, toolchain identity and the 6.18.66 build are reproducible in CI. No board boot is recorded. | RAM-boot the untrimmed baseline before removing features. Compare one configuration change at a time against size, memory, Ethernet, USB and ext4. | Build and hardware. Use the stable diagnostic evidence as comparison. | New kernel pair and pin for each promoted candidate. | Repeated board boot with required drivers retained and measured improvement over the baseline. |
| [#14](https://github.com/fantuz/NSLU2-revival/issues/14) persistence | OEM RedBoot and TFTP provide a working temporary route. No persistent change is authorized. | Produce a decision record comparing no-change TFTP, APEX and any flash proposal with per-unit backup, address map, checksums and rollback. Default to no flash. | Owner decision after #10 and repeated #12. | None until a separately authorized experiment. | Reviewed decision and recovery drill. Any write requires new explicit authorization. |
| [#16](https://github.com/fantuz/NSLU2-revival/issues/16) appliance profiles | Recovery, DNS and entropy/time roles are design-only. ARMv5 big-endian limits are documented. | Start with the recovery-shepherd role after M2 through M4. Build native `armeb_xscale` packages and measure workload, memory and bounded writes. | Package and hardware work after #11, #12 and #13. | Separate service image or package set. | At least 8 MiB idle `MemAvailable`, no OOM or restart, bounded logs, repeated boots and a 24 to 72 hour soak. |
| [#46](https://github.com/fantuz/NSLU2-revival/issues/46) same-boot dual port | PR #53 provides safe separate-boot qualification. The current helper deliberately binds `sda` and `sda1`. | Resolve the disk from the exact USB serial after every insertion, support later device names, scope detach and error evidence per insertion, reapply read-only protection and fail on ambiguity. | Payload and hardware after the first-port v7 pass. | Changes the CPIO and requires #48. | Both ports in one boot with clean unmount before removal, exact identity, no writes and distinct topology. |
| [#63](https://github.com/fantuz/NSLU2-revival/issues/63) simultaneous USB copy | [CI fixtures and trial matrix](../tests/dual-usb-copy-plan.md). Physical evidence pending. | Validate identities and copy from the protected Cruzer to a separately approved 4 GB key. | After verified backup and connector qualification. | Needs a separate RAM profile. Keep v7 single-key. | Two cold boots with ports swapped, matching detached rereads, no source writes or discards, clean shutdowns. |
| [#47](https://github.com/fantuz/NSLU2-revival/issues/47) shutdown self-test | Unit A passed physical front-button power-off in RAM. USB-free reboot and simulated shutdown failures remain open. | Add a simulated backend for halt, poweroff, reboot, mounted and unmount-failure paths. Emit simulation-only markers and make final kernel syscalls unreachable in self-test mode. | Payload and CI after the v7 retest. | Changes the CPIO and requires #48. | Positive and negative CI results plus one real front-button power-off and one real reboot. |
| [#48](https://github.com/fantuz/NSLU2-revival/issues/48) artifact pins | The v6 and v7 pairs were pinned manually. | Add a deterministic generator and `--check` mode for manifest versions, required files, hashes, POSIX checksums, lengths, boot arguments, non-overlapping RAM ranges and marked plan-block replacement. | Host tooling. It should precede #49 and subsequent payload revisions. | None. | Reproduce the current pin exactly and reject missing, drifted, overlapping and unsafe fixtures. |
| [#49](https://github.com/fantuz/NSLU2-revival/issues/49) session automation | The manual catch and console path works. There is no restricted end-to-end runner. | Build an additive manifest-only runner with a fixed two-load/two-checksum grammar, dry-run default, explicit `--execute`, hidden token entry, redacted reports and no default shutdown. | Host tooling after the #48 manifest contract. | None. | Fake RedBoot and Telnet tests cover success, mismatch, overlap, forbidden input, prompt failure and token leakage. |
| [#54](https://github.com/fantuz/NSLU2-revival/issues/54) license and contributions | The public repository has no top-level license or contribution policy. | Inventory original and third-party material, obtain an owner license decision, add coverage and provenance language, contribution evidence rules and a security contact route. | Owner and documentation decision. | None. | Approved license and contribution policy without relicensing upstream firmware or private media. |
| [#55](https://github.com/fantuz/NSLU2-revival/issues/55) post-bench diagnostic hardening | The hardware plan manually checks DHCP, RAM root, command line, empty ports and abort cleanup. | Turn those checks into fail-closed attestations after preserving the v6 baseline. Add negative fixtures and explicit cleanup-failure markers. | Payload and CI after the v7 retest. | Changes the CPIO and requires #48. | New deterministic pair, green fixtures, new pin and measured comparison with v6. |
| [#56](https://github.com/fantuz/NSLU2-revival/issues/56) CI and retention | Main has no visible ruleset, workflows use mutable action tags, old workflows depend on expiring artifacts and many branches and artifacts remain. | Add RedBoot-helper PR CI, SHA-pin actions, make legacy inputs durable or archival, protect main and inventory evidence before any cleanup. | Host and repository maintenance. | None for host settings and workflow hardening. | Required checks and protection active, provenance documented, and a reviewed retention inventory. |

Issue #45, referenced by several later issues, is complete. Its diagnostics-v6
campaign is the baseline being preserved rather than an outstanding dependency.

## Implementation contracts

### Host automation before payload changes

1. Implement #48 first. Its machine-readable manifest becomes the only input
   accepted by #49.
2. Keep the existing manual RedBoot console available for expert recovery.
   The automated path must never accept arbitrary RedBoot commands.
3. Make execution opt-in. Local verification, load and checksum parsing must
   complete before an explicit `--execute` can send the entry point.
4. Read the one-boot token without echo and remove it from raw, JSON and
   Markdown output. Leave shutdown disabled unless the operator selects a
   reviewed terminal action.
5. Test the host tools with fake servers. Hardware success does not replace
   mismatch, timeout, forbidden-command and token-leak tests.

### Later diagnostic revision

After the v7 retest, combine #47 and #55 into one measured
diagnostic revision. Record DHCP versus fallback, assert the exact RAM-only
command line and initial root, reject downstream USB storage during boot
attestation, and make abort cleanup failures explicit. Run #48 to create a new
pin before trying it on a board.

Address #46 only after one connector passes with unmodified v7. Dynamic rediscovery must
start from the exact USB serial and canonical sysfs ancestry. Device names are
outputs, never selectors. Every insertion gets a fresh identity, geometry,
block-read-only, write-counter and scoped-kernel-log gate.

### Hardware and policy milestones

Issues #10 through #16 remain open until physical evidence or an owner decision
satisfies their acceptance criteria. A CI result can support those issues but
cannot close them. The writable handoff for #12 remains a separate artifact
from the read-only diagnostic. Issue #14 keeps no-flash as the default.

## Delivery order

1. Preserve the original v6 record and the separate v7 artifact pin.
2. Save the Gate A transfer checks and both login outcomes during Unit A's
   USB-free reboot test. Optionally qualify the other connector on a separate boot.
3. Complete Units B and C intake in parallel without attaching original media.
4. Implement #48, then #49 and the host-side portions of #56.
5. Build the later #47 and #55 diagnostic revision, compare it with v6 and
   repin it through #48.
6. Attempt #46 only after the single-port hardware gate passes.
7. Build and review the separate #12 writable handoff, then prove a repeatable
   OpenWrt USB root.
8. Qualify #13. Use those results to decide #14 and select the first #16 role.

## Single-PR boundary

PR #53 is the single proposal and issue cross-reference. It intentionally
contains no payload or flash change. Combining every implementation into one
code diff would erase the evidence boundary between host tooling, initramfs
changes, physical tests and owner decisions. Later implementation pull
requests should reference this register and close only the issue whose full
acceptance evidence they provide.
