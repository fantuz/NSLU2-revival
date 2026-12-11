# Pinned OpenWrt 6.18.66 kernel baseline

This is Phase 1 of the modern-kernel work: reproduce one upstream OpenWrt
baseline for the NSLU2 before attempting any size trims.  The workflow builds
Linux **6.18.66** for `ixp4xx/generic/linksys_nslu2`, validates its effective
configuration and RAM layout, and emits a raw `zImage + DTB` candidate.

> **RAM/TFTP candidate only. Never flash this file.** It has no NSLU2 flash
> container, flash layout, or recovery promise. The known-working 6.12.33
> artifact remains the fallback until this candidate passes physical testing.

## Locked inputs and output

The immutable upstream revision, kernel hash, compiler version, and target are
recorded in [`kernel/openwrt-6.18.66/source.lock`](../kernel/openwrt-6.18.66/source.lock).
The only OpenWrt selection fragment is
[`openwrt.seed.config`](../kernel/openwrt-6.18.66/openwrt.seed.config). Phase 1
has no kernel override or trim fragment. The lock and seed also pin the kernel
build identity to `nslu2-revival@ci`; otherwise Linux embeds the
ephemeral CI runner hostname twice and changes the derived GNU build ID.

The CI artifact is named `nslu2-openwrt-6.18.66-baseline` and contains:

- `nslu2-openwrt-6.18.66-raw-kernel.bin`: raw zImage with the exact NSLU2 DTB
  appended;
- `manifest.json`: source/compiler identity, DT model and boot arguments,
  component sizes, hashes, POSIX checksum, and all accepted RAM bounds;
- `sha256.txt` and `posix-cksum.txt`;
- `source.lock` and the seed, OpenWrt effective, diff, target, and effective
  Linux configurations under `config/`;
- `openwrt-source-commit.txt`.

The raw candidate deliberately excludes the OpenWrt factory/flash image even
though upstream can build one.

## Reproduce locally

On a Debian or Ubuntu x86-64 build host, install the packages listed in
[`build-openwrt-6.18-baseline.yml`](../.github/workflows/build-openwrt-6.18-baseline.yml),
then run:

```sh
JOBS=2 scripts/build-openwrt-6.18-baseline.sh \
  "$PWD/.work/openwrt-6.18.66" \
  "$PWD/out/openwrt-6.18-baseline"
```

The script fetches exactly the commit in `source.lock`. If the work directory
already exists, it must already be that revision and have no tracked or
untracked source changes; the script will not reset, clean, or replace it. The
output path must be absent or an empty real directory; a non-empty path or symlink is rejected so a retry cannot
mix stale files (especially a factory image) into the published artifact.

Before packaging, the build fails unless all of these remain true:

- OpenWrt resolves exactly to `ixp4xx/generic/linksys_nslu2` and Linux 6.18.66;
- the generated kernel release is exactly 6.18.66, `LINUX_COMPILER` reports
  the pinned GCC 15.3.0, and `compile.h` reports exactly
  `nslu2-revival@ci`;
- big-endian IXP4xx, appended DTB, serial console, PCI, NPE Ethernet, Realtek
  PHY, SCSI, ext4, and USB storage/host support are built in;
- known future removal candidates and performance optimization remain enabled,
  proving that this is the untrimmed baseline;
- the DT identifies an NSLU2 and requests
  `console=ttyS0,115200n8 root=/dev/sda1 rw rootwait`;
- the raw file loaded at `0x01000000` stays below the conservative `0x01400000`
  boundary and OEM RedBoot's observed `0x01ff3000` available-RAM end;
- the measured decompressed ARM Image at `0x00008000`, plus a 2 MiB guard,
  stays strictly below the compressed kernel load address.

CI also compares the final directory with an exact file allowlist and rejects
symlinks or extra directories before upload. Repeating a clean build with the
same locked inputs must reproduce the raw-kernel SHA-256; a changed checksum is
a failed reproducibility check, not a value to copy into the playbook. A factory/flash image therefore
cannot enter the named baseline artifact unnoticed.

## First hardware trial

Use Unit A first. Keep the original Debian key aside. Attach the serial adapter
at 115200 8N1 with flow control **None**. Begin receive-only (NSLU2 TX to
adapter RX plus ground; adapter TX disconnected), because driving the board RX
previously interfered with boot/catch and created input floods. Add adapter TX
only after the receive-only boot is captured and the wiring is known stable.
Use only an expendable USB key whose root filesystem is on `/dev/sda1`. With no
suitable key, `rootwait` will wait indefinitely after USB discovery; that is not
evidence of a kernel crash.

This raw candidate has **no initramfs**. It cannot reach userspace or initialize
NPE Ethernet by itself: those require a compatible big-endian ARM USB root with
the NPE-B firmware. Before moving the expendable key to Unit A, identify its
partition explicitly and perform this read-only preflight on the build host
(substitute its real partition for `/dev/sdX1`):

```sh
(
set -e
root_part=/dev/sdX1
test "$(lsblk -nro FSTYPE "$root_part")" = ext4
test -z "$(lsblk -nro MOUNTPOINTS "$root_part" | tr -d '[:space:]')"
sudo install -d -m 0755 /mnt/nslu2-6.18-preflight
sudo mount -o ro,noload "$root_part" /mnt/nslu2-6.18-preflight
trap 'sudo umount /mnt/nslu2-6.18-preflight' EXIT
test -x /mnt/nslu2-6.18-preflight/sbin/init
test -s /mnt/nslu2-6.18-preflight/lib/firmware/NPE-B
if test -f /mnt/nslu2-6.18-preflight/etc/config/network; then
  grep -Eq "eth0|dhcp" /mnt/nslu2-6.18-preflight/etc/config/network
else
  test -x /mnt/nslu2-6.18-preflight/bin/config_generate
  grep -Fq "linksys,nslu2" /mnt/nslu2-6.18-preflight/etc/board.d/02_network
fi
sudo umount /mnt/nslu2-6.18-preflight
trap - EXIT
)
```

A failed preflight is a stop condition. Do not substitute the preserved old
Debian key or assume that kernel Ethernet support embeds the NPE firmware.

1. Download the CI artifact and verify it in its directory:

   ```sh
   sha256sum -c sha256.txt
   cat manifest.json
   cat posix-cksum.txt
   ```

2. Copy only `nslu2-openwrt-6.18.66-raw-kernel.bin` into the TFTP root. Catch
   RedBoot over Ethernet as documented in [network-redboot.md](network-redboot.md).

3. Read `artifact.size_hex` and `artifact.posix_cksum` from `manifest.json`,
   then load and verify RAM (substitute the recorded length):

   ```text
   load -r -b 0x01000000 -h 192.168.0.2 nslu2-openwrt-6.18.66-raw-kernel.bin
   cksum -b 0x01000000 -l 0xLENGTH_FROM_MANIFEST
   ```

   The RedBoot checksum and byte count must match `posix-cksum.txt`. Stop if
   either differs.

4. Start the exact loaded address:

   ```text
   exec 0x01000000
   ```

5. Save the complete serial log and fill in
   [`tests/kernel-build-template.md`](../tests/kernel-build-template.md). Do not
   issue `fis`, `upgrade`, `write`, or any other flash command.

Promotion requires three successful cold RAM boots on Unit A, including USB
root detection and stable userspace/network observations, before trying Units B
and C. A failure returns to the 6.12.33 RAM procedure; it does not authorize a
flash experiment.

## Known limitations

- Earlier builds embedded different runner hostnames and produced differing
  kernel hashes. After pinning the build identity, two independent runners
  produced identical kernel bytes. Physical boot is pending.
  [Reproducibility evidence in PR #17](https://github.com/fantuz/NSLU2-revival/pull/17).
- This phase provides a kernel, not an initramfs or newly built USB root
  filesystem; userspace and network require the separately verified USB root.
- The DT currently pins root to `/dev/sda1`; device ordering with hubs or
  multiple keys is not tested.
- No `-Os`, feature removal, initramfs, flash image, or automated fleet action
  is part of Phase 1.
- The 32 MiB machine has little runtime headroom. A successful kernel handoff
  does not yet prove that a desired userspace workload is viable.
