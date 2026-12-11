# Combined USB and power-control hardware validation

**Status: historical diagnostics-v4 pin.** The first diagnostics-v6 campaign
uses a different artifact and RAM-suite v2 markers. Follow the
[v6 campaign criteria](../docs/revival-journey.md#continue-to-the-diagnostics-v6-hardware-gate)
after the [v6 plan pin](https://github.com/fantuz/NSLU2-revival/issues/48) is ready.
The values and commands below are specific to the v4 reference procedure.

The preceding run does not establish the block-device read-only state: the unit
was shut down before `blockdev --getro` could be recorded. No `poweroff` command
was attempted. Record that run as **inconclusive**, not as a pass or failure of
the hardened USB guard or the new power-control path.

## Artifact under test

This table pins the accepted CI artifact. Never reuse sizes or checksums from
an older build.

| Field | Accepted value |
| --- | --- |
| GitHub Actions `RUN_ID` | `48499704660` |
| Artifact ID, ZIP byte count, and ZIP SHA-256 | `16379487233`; `5122997`; `4b45be60212941632d3507dd939c14b46cc2fc4321e4d838c008005a2ab2c256` |
| Artifact expiry | `2027-03-10 07:54:24 UTC` |
| Source commit | `99f34d8cf1b874943d4c670d37d4b5405a3b61b8` |
| Initramfs SHA-256 / POSIX checksum / byte count / hex length | `228f368386c661106d4d88bc386c1c0cbe46fa90c16009ae6c95003aa503756c`; `887781292 732292`; `732292`; `0x000b2c84` |
| Initramfs load range / remaining diagnostic budget | `0x01d00000–0x01db2c83`; `54140` bytes below the `786432`-byte ceiling |
| Kernel SHA-256 / POSIX checksum / byte count / hex length | `8b3d4a3b41d121d0de3ccc4cf2b58b6c327e02eb8f66e25a00309c85506d5c9c`; `3042348379 3141223`; `3141223`; `0x002fee67` |
| Kernel load range | `0x01000000–0x012fee66` |

The unpacked artifact must contain `manifest.json`, `manifest.txt`,
`posix-cksum.txt`, `sha256.txt`,
`nslu2-usb-inspection-initramfs.cpio`, and
`nslu2-usb-inspection-kernel.bin`. Verify both hash files locally. The manifest
must identify:

- the Cruzer serial `4C530599950804111501`, label `NSLU2ROOT`, and UUID
  `832aa223-f21c-49bc-aa9a-d960e51333be`;
- manual `halt`, `poweroff`, and `reboot` commands;
- front power button GPIO 5 and hardware power-off GPIO 8;
- `rear_reset_button_touched: false`; and
- diagnostics schema version 4 with the 24-file expected-rootfs hash manifest
  at `/etc/nslu2-expected-rootfs.sha256` and the OpenWrt init, service,
  network, package, and first-boot handoff chain described below.

## Safety and setup

- Use only the expendable 8 GB Cruzer named above. Keep the original Debian
  key detached.
- Do not run any RedBoot `fis`, `fconfig`, `upgrade`, flash erase, or flash
  write command. This test loads only RAM through TFTP.
- Use the front Power button only when a step explicitly requests it. The rear
  Reset button is not a shutdown control.
- Capture serial output at 115200 8N1 with flow control **None**. Copy the
  artifact's two boot files into the TFTP root on `192.168.0.2`.

Catch and halt RedBoot, then insert the tested Cruzer. Load the cpio first and
the kernel last, substituting the exact hex lengths from the accepted
`manifest.txt`:

```text
load -r -b 0x01d00000 -h 192.168.0.2 nslu2-usb-inspection-initramfs.cpio
cksum -b 0x01d00000 -l <INITRAMFS_HEX_LENGTH>
load -r -b 0x01000000 -h 192.168.0.2 nslu2-usb-inspection-kernel.bin
cksum -b 0x01000000 -l <KERNEL_HEX_LENGTH>
```

Both RedBoot checksums and byte counts must exactly match `posix-cksum.txt`.
Stop without `exec` on any mismatch. Otherwise run:

```text
exec 0x01000000
```

## Gate A — boot, batched RAM tests, button listener, and network shell

Require these serial markers before pressing a button:

```text
NSLU2_BUTTOND_STARTED: pid=<number>
NSLU2_BUTTON_BACKEND: gpio-sysfs gpio=5
NSLU2_BUTTON_ARMED
NSLU2_NET_DHCP_OK: <leased-address>
NSLU2_NET_LISTENING: <leased-address>:2323
NSLU2_TEST_BEGIN: suite=ram version=1 boot_id=<uuid>
NSLU2_TEST_PASS: ram.service-abi machine=armv5teb elf_class=32 elf_data=msb
NSLU2_SERVICE_PLATFORM: os=linux machine=armv5teb elf=32 endian=big
NSLU2_TEST_RESULT: suite=ram status=PASS passed=<number> failed=0 warned=<number>
NSLU2_TEST_COMPLETE: suite=ram
NSLU2_TEST_BOOT_STATUS: ram=pass log=/tmp/nslu2-ram-tests.log
```

`NSLU2_BUTTON_BACKEND: evdev` is also acceptable if a future kernel enables the
GPIO-key input driver. `NSLU2_BUTTON_UNAVAILABLE` is a failure. Log in through
port 2323 with the one-boot token printed on serial; never publish that token.

The RAM suite is passive and automatic. It checks mounted pseudo-filesystems,
device-tree identity, memory accounting, NPE firmware, factory MAC, Ethernet
state, driver and address, loopback and the bound Telnet socket, CRNG readiness,
the GPIO controller, the active button backend, the GPIO power-off binding,
the exact PCI USB controllers and three root hubs, all four GPIO LEDs, SysConf
and NVMEM metadata, and RTC metadata. Historical FIS-layout differences and a
missing modular RTC driver are warnings rather than disk-test blockers. A
failure must not close Telnet. After login, collect the complete report with:

```sh
cat /tmp/nslu2-ram-tests.log
```

### Diagnostics-v5 MTD policy evidence

The artifact pinned at the top of this plan is diagnostics v4 and does not
emit MTD flag policy markers. A diagnostics-v5 candidate adds passive reads of
`/sys/class/mtd/mtd*/flags`; it never opens `/dev/mtd*`, invokes an erase/write
utility, or writes sysfs. Keep the USB handoff schema at v4 because the disk
contract is unchanged.

For a v5 candidate, require six readable flag values and per-partition INFO
records, followed by a summary such as:

```text
NSLU2_TEST_PASS: ram.mtd-flags-readable entries=6 mask=0x400
NSLU2_TEST_WARN: ram.mtd-redboot-fis-policy layout_valid=yes redboot_writeable=yes fis_directory_writeable=yes scope=running-kernel future-usb-root-qualified=no
NSLU2_TEST_WARN: ram.mtd-sysconf-policy layout_valid=yes writeable=yes persistent-image-promotion=blocked
NSLU2_MTD_POLICY: scope=running-kernel kernel=<release> layout_valid=yes redboot_writeable=yes sysconf_writeable=yes fis_directory_writeable=yes persistent_image_promotion=blocked
```

The two warnings are expected when the RAM kernel does not include the future
OpenWrt 6.18 factory-MAC policy. They must not prevent `all
--confirm-readonly` from reaching the guarded disk suite. These markers report
only the currently running RAM kernel; repeat the same evidence collection
after booting any future persistent kernel. Missing or malformed flag values
are failures. A layout mismatch or writable `SysConf` keeps persistent-image promotion blocked;
never replace this observation with a write test.

Diagnostics v4 preserves the schema-v3 RAM service block, which records
available service memory after an 8 MiB
safety reserve, clock epoch for TLS validation, CRNG entropy, optional
`/dev/hwrng`, file/PID/thread limits, DHCP-provided DNS addresses, and Ethernet
error/drop counters. These are evidence or warnings, not application tests.
The platform and ELF identity checks are mandatory because a mismatched ABI
cannot boot or run a native service.

## Gate B — guarded, block-read-only USB inspection

From the authenticated network shell run the manual disk suite. The explicit
argument acknowledges that the suite will set the selected expendable disk and
partition read-only at the block layer:

```sh
/sbin/nslu2-test disk --confirm-readonly
blockdev --getro /dev/sda
blockdev --getro /dev/sda1
grep -E '^/dev/sda(1)? | /mnt/usb ' /proc/mounts || echo NSLU2_USB_NOT_MOUNTED
```

The helper must emit these markers in order:

```text
NSLU2_USB_ENUM_OK
NSLU2_USB_LINK: speed_mbps=<value>
NSLU2_USB_PARTITION_MAP_OK
NSLU2_USB_ID_OK
NSLU2_USB_BLOCK_RO_OK
NSLU2_USB_MEMORY: stage=before-read available_kib=<number>
NSLU2_USB_READ_SAMPLE_OK: bytes=8388608 uptime_start=<seconds> uptime_end=<seconds>
NSLU2_USB_MEMORY: stage=after-read-before-mount available_kib=<number>
NSLU2_USB_MOUNT_RO_OK
NSLU2_USB_MOUNT_POLICY_OK: options=<comma-separated-options>
NSLU2_USB_NO_ORPHAN_WRITE_OK
NSLU2_USB_KERNEL_ERRORS_OK
NSLU2_USB_FILES_OK
NSLU2_USB_ABI_OK: machine=arm elf=32 endian=big files=busybox,init,procd,ubusd,netifd,ubus,libc
NSLU2_USB_LOADER_OK: ld-musl-armeb.so.1 -> libc.so
NSLU2_USB_INIT_CHAIN_OK: init,preinit,procd,ubusd
NSLU2_USB_SERVICE_CHAIN_OK: ubus,netifd,boot,network,dhcp
NSLU2_USB_MODULE_ABI_OK: kernel=6.12.33
NSLU2_USB_PACKAGE_METADATA_OK: arch=armeb_xscale packages=base-files,kernel,procd,ubusd,netifd
NSLU2_USB_PRISTINE_CONFIG_OK: network,system,board.json absent
NSLU2_USB_SERVICE_PREREQS: loader=verified ca_bundle=<present-or-absent> libcurl=<present-or-absent>
NSLU2_USB_NETWORK_CONFIG_OK
NSLU2_USB_HASHES_OK
NSLU2_USB_SPACE_OK: available_kib=<number>
NSLU2_USB_MEMORY: stage=after-unmount available_kib=<number>
NSLU2_USB_UNMOUNT_OK
NSLU2_USB_HANDOFF_READY: schema=4 mode=readonly-preflight
NSLU2_USB_INSPECTION_COMPLETE
NSLU2_TEST_PASS: disk.guarded-helper
NSLU2_TEST_PASS: disk.block-readonly disk=1 partition=1
NSLU2_TEST_PASS: disk.clean-unmount
NSLU2_TEST_RESULT: suite=disk status=PASS failed=0
NSLU2_TEST_COMPLETE: suite=disk
```

Both `blockdev --getro` commands must print `1`, and the final mount check must
print `NSLU2_USB_NOT_MOUNTED`. The guarded helper reads exactly 8 MiB from
`/dev/sda1` into `/dev/null` only after both block-layer read-only checks pass.
It then verifies `ro` and `norecovery`, the pinned OpenWrt files and hashes,
DHCP-on-`eth0` generation, at least 256 MiB free, a clean kernel log, and both
read-only flags again after unmount. Do not manually mount the filesystem. In
the serial kernel log, `write access unavailable, skipping orphan cleanup` is
acceptable; `orphan cleanup on readonly fs` anywhere in this RAM boot is a
failure that must be investigated before another mount.

The diagnostics-v4 USB gate checks ELF32, big-endian data and ARM
`e_machine=0x0028` on the hash-pinned OpenWrt BusyBox, init, procd, ubusd,
netifd, ubus and musl libc. It requires the exact
`ld-musl-armeb.so.1 -> libc.so` loader link, the preinit/inittab chain, exact
`S10boot` and `S20network` runtime links, both init scripts, both DHCP helpers,
kernel `6.12.33` module metadata, APK architecture
`armeb_xscale`, and package records for base-files, kernel, procd, ubusd and
netifd. It also requires the fresh-key state: `network`, `system` and
`board.json` have not yet been generated. This is a prerequisite for a later
writable handoff, not a switch-root test. CA-bundle and libcurl presence remain
informational for later DNSProxy packaging. The test downloads no GHCR content
and makes no external DNS, HTTP or TLS request; compare the emitted platform
tuple with OCI manifests off-device.

To repeat every userspace diagnostic in one authenticated command, use
`/sbin/nslu2-test all --confirm-readonly`. The combined mode runs RAM first and
refuses to start the disk suite if any mandatory RAM check fails.

## Gate C — front-button power-off

After Gate B passes and the shell is idle, briefly press and release the
**front Power button** once. Do not press Reset. Require:

```text
NSLU2_BUTTON_POWER_REQUEST
NSLU2_SHUTDOWN_BEGIN: poweroff
NSLU2_SHUTDOWN_SYNCED: poweroff
```

`NSLU2_SHUTDOWN_USB_UNMOUNTED` is required only if `/mnt/usb` was still mounted;
after a successful Gate B it normally is not. The unit should physically power
off through GPIO 8. Any `NSLU2_SHUTDOWN_FAILED` or `NSLU2_SHUTDOWN_ABORTED`
marker is a failure; leave the unit running and collect the full log rather
than pulling power immediately.

This first combined run proves the safety-critical path: inspected media is
unmounted, synced, and powered down by the front button.

## Follow-up command matrix

Each successful action ends the current RAM boot, so test the remaining BusyBox
commands in separate RAM/TFTP boots. Re-run the artifact checksum gate every
time; Gate B need not be repeated after it has passed once.

| Boot | Shell command | Required serial result | Hardware result |
| --- | --- | --- | --- |
| 2 | `halt` | `NSLU2_SHUTDOWN_BEGIN: halt`, then `NSLU2_SHUTDOWN_SYNCED: halt` | kernel halts; physical power may remain on |
| 3 | `reboot` | `NSLU2_SHUTDOWN_BEGIN: reboot`, then `NSLU2_SHUTDOWN_SYNCED: reboot` | OEM RedBoot starts again; RAM image is gone |
| 4 | `poweroff` | `NSLU2_SHUTDOWN_BEGIN: poweroff`, then `NSLU2_SHUTDOWN_SYNCED: poweroff` | unit physically powers off |

For every boot, fail the test if `/mnt/usb` remains mounted, cleanup reports an
error, the final syscall returns, or the kernel panics. After a `reboot`, halt
RedBoot before it starts the old flash/USB boot path.

## Result record

Record the unit MAC, physical USB port, CI `RUN_ID`, artifact ID, source commit,
all RedBoot load ranges and checksums, DHCP lease, serial log filename, ordered
USB markers, `blockdev` results, power markers, LED behavior, and final power
state. Mark each gate `PASS`, `FAIL`, or `INCONCLUSIVE`; never infer a pass from
network silence or from the unit merely appearing powered off.
