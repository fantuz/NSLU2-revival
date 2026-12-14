# The NSLU2 revival journey

This guide follows the project from the stock Linksys bootloader to a modern Linux
shell and explains how to reproduce each checkpoint. The work targets the original
IXP4xx Linksys NSLU2 with 32 MiB of RAM and 8 MiB of flash. Unit A has booted Linux
6.12.33 and reached an ARMv5TE big-endian BusyBox shell in RAM. It has also used
its factory MAC to obtain a router lease and accept a diagnostic login. The
first combined run proved physical power-off and identified a readback problem
during USB inspection. The next test repeats the whole run with diagnostics v7.
A repeatable OpenWrt boot with the USB filesystem as `/` is still ahead.

See the [evidence ledger](progress.md) for recorded results, the [roadmap](roadmap.md)
for acceptance criteria, and the [live PR list](https://github.com/fantuz/NSLU2-revival/pulls)
for integration status.

## How we got here

| Checkpoint | What changed and why | Record |
| --- | --- | --- |
| Historical boot methods | Unslung adapted the stock Linux 2.4 firmware to use external storage. Debian used APEX to bridge OEM RedBoot's flash-layout constraints and load a kernel and initramfs. The published 2025 OpenWrt image also used APEX. We kept OEM RedBoot and tested the modern payload in RAM, making every reboot a return to the original boot path. | [Historical comparison](unslung-vs-modern-boot.md), [upstream inputs](sources.md) |
| December 8, 2026 · Inventory and transfer | Unit A's OEM RedBoot 1.92 reported 32 MiB RAM and 8 MiB flash. TFTP transferred the 3,141,155-byte published kernel into RAM at `0x01000000` and RedBoot returned POSIX checksum `970996322`. That proved the transfer. It did not yet establish Linux boot or USB root. APEX, NetBSD and tiny userspace probes were also prepared offline. | [RedBoot inventory](../tests/redboot-first-session-2026-12-08.md), [transfer](../tests/tftp-ram-transfer-2026-12-08.md), [offline experiments](../tests/offline-build-2026-12-08.md) |
| December 9 · Bootloader capture and serial | Catch attempts sometimes had zero TCP connections. One packet capture showed a SYN-ACK arriving about 4.8 seconds after the SYN, after the old one-second attempt had expired. Longer per-connection waits, socket tracing and keeping the caught socket for the console helped. Serial input produced floods on some attempts, so we used receive-only UART for evidence and Ethernet for commands. The precise cause of the serial interference remains open. | [Catch diagnosis](../tests/redboot-catch-2026-12-09.md), [serial setup](serial-console.md) |
| December 9 · Linux runs in RAM | A matched kernel/initramfs pair and explicit `exec 0x01000000` reached Linux 6.12.33, the NSLU2 device tree and BusyBox `/init`. A ready marker separated userspace startup from unreliable interactive serial input. USB could enumerate after the RAM shell was already running. | [RAM boot and follow-ups](../tests/ram-boot-2026-12-09.md) |
| December 9–10 · Ethernet becomes the control channel | Including NPE-B firmware enabled the Ethernet path. With IP and TCP reachable, the first diagnostic login still failed with `telnetd: can't find free pty`. A corrected devpts mount, PTMX link and BusyBox configuration enabled a usable shell. The next build restored the factory MAC before DHCP and waited for the kernel random generator (CRNG) before creating the token. Switching the entropy check to a bulk procfs read fixed a false fatal on real hardware. | [Initial network acceptance](../tests/network-probe-hardware-acceptance-2026-12-09.md), [corrected factory-MAC/CRNG trial](../tests/network-probe-factory-mac-crng-hardware-2026-12-09.md), [PR #26](https://github.com/fantuz/NSLU2-revival/pull/26) |
| December 10 · USB safety gate | The spare key enumerated as `sda` plus `sda1`. An early inspection candidate stopped at a UUID mismatch. A subsequent manual read-only mount logged ext4 orphan cleanup; that invalidated the no-write test. The replacement verifies the exact device, sets and checks block-layer read-only on the whole disk and partition, and requires `ro,noload` and a clean unmount. | [Retired hardware trial](../tests/usb-inspection-hardware-2026-12-10.md), [PR #32](https://github.com/fantuz/NSLU2-revival/pull/32) |
| December 10 · One diagnostic campaign | Front-button handling and BusyBox shutdown entered the RAM probe. Later revisions added OpenWrt file/ABI checks and passive MTD policy reporting. Diagnostics v6 reuses the automatic RAM suite's same-boot attestation, runs the USB check explicitly, and adds geometry, topology and unchanged block write counters to the saved report. The post-merge build and deterministic rebuild passed CI. | [Power controls](graceful-power-button.md), [PR #44](https://github.com/fantuz/NSLU2-revival/pull/44), [PR #50](https://github.com/fantuz/NSLU2-revival/pull/50), [post-merge CI](https://github.com/fantuz/NSLU2-revival/actions/runs/48619553452) |
| December 14–15 · Read-only USB and power-off | The v6 helper stopped when BusyBox reported both devices writable. A same-boot retry retained both setters and read the kernel flags in sysfs. All 24 files matched, both write counts stayed at zero and the disk was unmounted. A front-button press led to sync and all LEDs off. Version 7 incorporates sysfs verification and rejects failed reads. | [Hardware record](../tests/unit-a-ram-usb-power-2026-12-15.md), [v7 build](https://github.com/fantuz/NSLU2-revival/actions/runs/49415778599) |

The Linux 6.18.66 line is a separate experiment. Initial builds differed because
Linux embedded the runner hostname. With a pinned build identity, two clean CI
builds produced the same raw kernel with the appended NSLU2 device tree. The
physical baseline is next, before size trimming and service testing.
[Reproducibility evidence](https://github.com/fantuz/NSLU2-revival/pull/17),
[kernel build and trial plan](openwrt-6.18-kernel.md).

## Reproduce the working baseline

1. **Inventory the unit and preserve its original disk.** Label units A/B/C
   and record each unit's own factory MAC, revision and observed power state. Check
   for a regulated 5 V DC supply rated for at least 2 A, with verified plug fit
   and polarity. Image surviving original media before any attempt to use it.
   Use a separate expendable key for USB testing. [Hardware intake](hardware-intake.md).
2. **Capture the bootloader.** Give the Linux host a wired `192.168.0.2/24`
   address for RedBoot at `192.168.0.1:9000`. Verify `ip route get 192.168.0.1`
   selects that source. Start the catch helper before applying power. Run it in
   its default inventory mode first and record `version`, `ip_address` and
   `help`. For a transfer, `--trace --console` retains the caught socket and
   checks it with `version`; use that unrestricted console only for the
   documented RAM commands. [Catch and packet diagnosis](network-redboot.md).
3. **Capture serial receive-only.** With the board powered off when wiring,
   use a 3.3 V logic UART, connect board J2 pin 3 to adapter RX and pin 4 to
   ground, and leave adapter TX and VCC disconnected. Set 115200 baud, 8N1,
   and flow control None. If passive wiring coincides with catch failures,
   isolate the UART from the catch attempt and diagnose the Ethernet path.
   [Pinout and capture](serial-console.md).
4. **Use the previously hardware-accepted RAM network pair first.** The
   [network runbook](ram-network-probe.md) and [corrected record](../tests/network-probe-factory-mac-crng-hardware-2026-12-09.md)
   identify run `48377739197`, artifact `16320423392`, with USB ports empty for
   the baseline. Verify the archive against the recorded SHA-256, then use
   `sha256sum -c sha256.txt` and compare local `cksum` output with
   `posix-cksum.txt`. Put only the two selected boot files in the TFTP root.
   Use the [Linux TFTP setup](tftp-boot.md#prepare-the-exact-kernel-on-debian-or-ubuntu)
   for the server configuration and the paired artifact for the payload.
   Load the cpio first at
   `0x01d00000`, then the paired kernel at `0x01000000`. Check each inclusive
   load range, POSIX checksum **and** byte count against that artifact before
   issuing `exec 0x01000000`. Use artifact-specific filenames and lengths. If
   the artifact has expired, rebuild from its recorded source revision and
   record the new artifact as a new candidate.
5. **Observe Linux on the trusted diagnostic LAN.** After `exec`, use serial
   for the kernel and `/init` messages. Verify the factory MAC before DHCP,
   the router lease, the CRNG-ready marker, and the listener on TCP 2323 in that
   order. On Unit A the entropy wait took roughly four minutes. The bootloader
   and Linux can use different subnets on the same wired segment. Keep the
   home router as sole DHCP server if testing there. The Linux host serves
   TFTP on its secondary recovery address. Use the actual DHCP lease and save
   a denial with an incorrect dummy token and a fresh accepted session with the
   serial token. Collect `uname -a`, `ifconfig eth0`, `cat /proc/net/route` and
   `cat /proc/meminfo`. Telnet carries the transient root session in cleartext.
   Keep TCP 2323 on a trusted test segment and redact the token before sharing
   any serial or network transcript. [DHCP topology and acceptance](ram-network-probe.md).

If a checkpoint fails, use the last positive evidence to locate the next
component. A successful TFTP checksum establishes the RAM contents. The serial
kernel banner establishes the handoff. A prompt from RAM and `sda: sda1`
establish userspace and enumeration separately. A router lease establishes
network configuration. PTY-backed command output establishes interactive
access. Only a subsequent `/proc/mounts` and PID 1 record can establish that
the OpenWrt USB root is actually running.

## Repeat the combined test with diagnostics v7

The [combined hardware plan](../tests/combined-usb-power-control-hardware-plan.md)
pins the rebuilt diagnostics-v7 pair with RAM-only kernel boot arguments.
The earlier green artifact retained the upstream writable USB-root fallback.
The diagnostic now targets RAM even if the initramfs `/init` is unavailable.
Catch RedBoot with both USB ports empty, then verify the running RAM root
before attaching the approved spare for the campaign.

Collect three sets of evidence in one unmodified boot.

1. **RAM and network.** Record the artifact checks and RedBoot transcript,
   receive-only serial output, factory-MAC DHCP, CRNG-before-listener ordering,
   wrong-token denial, successful login, RAM suite v2 PASS and the boot ID and
   hash from `NSLU2_TEST_ATTESTATION_READY`.
2. **Exact spare key.** From the authenticated RAM shell run
   `/sbin/nslu2-test campaign --confirm-readonly` against the configured spare
   key. Require the same-boot reuse marker, verified disk and partition
   identity and read-only flags, topology and geometry, the bounded 8 MiB
   read with exact record counts, `ro,noload` mount policy, all 24 rootfs
   hashes, unchanged write counters, clean unmount, schema-4 handoff preflight
   and campaign PASS. Record the host-side kernel log through the final unmount
   and compare memory after login, after unmount, and after a short idle.
   Save `/tmp/nslu2-ram-tests.log`, `/tmp/nslu2-ram-attestation`,
   `/tmp/nslu2-disk-tests.log` and `/tmp/nslu2-campaign-summary` while the
   unit is powered. Require `1` from both `/sys/class/block/sda/ro` and
   `/sys/class/block/sda1/ro`. Check the final mount table before any power
   action. A UUID mismatch or actual orphan cleanup invalidates
   the gate. Use the guarded helper for all target-side mounts.
3. **Front Power button.** Once the media is unmounted and the reports saved,
   record the button request, shutdown and sync markers, and the physical
   power-off state. Reboot needs a separate USB-free run because it ends the current
   RAM session. The [power-test follow-up](https://github.com/fantuz/NSLU2-revival/issues/47)
   tracks simulated dispatch checks and the reduced hardware matrix.

The first USB guard is deliberately bound to the test key's USB serial, ext4
label and UUID and to `sda`/`sda1`. To use your own expendable key, inspect
its identity on the Linux host and follow the [USB preparation guide](openwrt-usb-root.md).
Align the builder, packer and workflow's expected-media checks with your key
and rebuild both boot files. Reformatting changes the UUID. After the first
single-port pass, the combined plan can qualify the other physical connector
with the same key in a separate RAM boot. That proves each connector
independently without live removal. [Issue #46](https://github.com/fantuz/NSLU2-revival/issues/46)
tracks the stricter one-boot remove-and-reinsert workflow with serial-based
device rediscovery. The eventual writable OpenWrt-root handoff remains assigned
to the connector nearest the DC jack until a separately reviewed design changes
that choice.

## Rebuild or modify the experiment

Use a Debian/Ubuntu x86-64 build host with the dependencies listed in the
[inspection workflow](../.github/workflows/build-usb-inspection-ram-probe.yml).
From a clean source checkout, the following are the workflow's build entry
points for diagnostics v7.

```sh
bash scripts/prepare-mini-os.sh openwrt
bash scripts/build-usb-inspection-rootfs.sh
python3 scripts/make-usb-inspection-ram-probe.py \
  --kernel out/mini-os/openwrt-2025/openwrt-raw-kernel.bin \
  --mini-rootfs out/usb-inspection-rootfs/mini-rootfs.tar.gz \
  --out out/usb-inspection-probe
```

- The first step fetches the published OpenWrt pair and extracts the raw
  kernel from the factory container. Use the raw kernel for RAM/TFTP. Keep the
  factory container out of the TFTP root.
- The rootfs builder compiles a static big-endian BusyBox with the pinned
  toolchain. It stages the diagnostic scripts, device nodes and NPE-B firmware.
  Networking, the RAM suite, the disk dispatcher and button handling all live
  in that RAM userspace.
- The packer produces the matched initramfs/kernel pair and manifests.
  Verify the inputs using the workflow's pinned hashes, then review
  `manifest.json`, `manifest.txt`, `sha256.txt` and `posix-cksum.txt`
  together. Run the workflow's validators and compare the two boot files from
  two builds for a repeatability check. A changed payload requires its own
  recorded checksums and RAM bounds.
- Change one variable per trial where possible. Keep a proven pair handy and
  record the source commit, build options, artifact and image identifiers,
  unit/port, full RedBoot checks, redacted serial markers, DHCP evidence,
  mount state, available memory and shutdown result. [Boot session template](../tests/boot-session-template.md).

A writable RAM-to-USB handoff is a separate design and acceptance test. It
starts from a verified host-side backup of the expendable key, then uses a
separate reviewed artifact and explicit consent for the writable transition.
The first successful run must demonstrate OpenWrt `procd` as PID 1, USB mounted
as `/`, a stable factory MAC and DHCP lease, usable authenticated access, and
clean shutdown with a clean host filesystem check. Repeat from cold power-on
before promoting the procedure. [Guarded handoff design](openwrt-switchroot-handoff.md).

For a different OS or kernel, keep the hardware evidence separate from the
6.12.33 baseline. The [6.18.66 build](openwrt-6.18-kernel.md) and
[small-OS matrix](mini-os-tests.md) document independent starting points.
Decisions about permanent boot, Debian and small appliance services belong
after the relevant baseline and workload measurements. [Roadmap](roadmap.md).
