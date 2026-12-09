# Output-only NSLU2 RAM marker trial

This diagnostic probe has no interactive shell, serial read, or memory dump. Its `/init` prints `NSLU2_MARKER_ONLY_V1_20261209: userspace reached` once, then `NSLU2_MARKER_ONLY_V1_20261209: alive` every 30 seconds. It needs no USB key, DHCP, or flash change. If `NSLU2#` or `/bin/sh: PageTables:: not found` appears, capture the surrounding Linux version and marker lines: those messages cannot come from this probe's `/init`.

The [CI run](https://github.com/fantuz/NSLU2-revival/actions/runs/48226900756) passed and published the [artifact](https://github.com/fantuz/NSLU2-revival/actions/runs/48226900756/artifacts/16247779309). CI checked the cpio's `init` text and computed the RedBoot checksums. The builder is isolated as `scripts/make-marker-ram-probe.py`, so this fallback does not replace the merged serial-v2 builder. The rebuilt files are byte-for-byte identical to the earlier marker artifact; their SHA-256 and POSIX checksums below remain valid. **The new artifact has not yet been tried on hardware.** These are RAM-only boot files; do not flash them.

## Identifying the image that ran

A supplied Linux 6.12 serial excerpt prints `NSLU2 mini rootfs reached userspace; LED probe attempted`, then `/proc/meminfo` and `NSLU2#`. That exact banner belongs to the **first LED probe**, whose `/init` started an interactive shell unconditionally. It is absent from the later gated-shell and output-only variants. The excerpt identifies the cpio that ran, but the saved RedBoot load/checksum lines are needed to learn why that cpio was selected.

| Variant | First userspace marker | RedBoot cpio `cksum` | RedBoot kernel `cksum` |
| --- | --- | --- | --- |
| First LED probe | `NSLU2 mini rootfs reached userspace; LED probe attempted` | `389757106 186312` | `3039644732 3141223` |
| Gated serial shell | `NSLU2_SERIAL_READY` | `3017747530 187688` | `2779903045 3141223` |
| This output-only marker | `NSLU2_MARKER_ONLY_V1_20261209` | `3738489656 185136` | `3392665927 3141223` |

## Files and checksums

| File | RAM load and size | SHA-256 | POSIX `cksum` |
| --- | --- | --- | --- |
| `nslu2-marker-initramfs.cpio` | `0x01d00000–0x01d2d32f`, 185,136 bytes (`0x0002d330`) | `e4b00c569cdb2ae07e69368af120773d59a6e2baba5072c30f27f5327f935437` | `3738489656 185136` |
| `nslu2-marker-kernel.bin` | `0x01000000–0x012fee66`, 3,141,223 bytes (`0x002fee67`) | `87bbabe65b2652e0459fcf53cbe7ccd297435b05b51a6ed8cc9ca65d91325d9a` | `3392665927 3141223` |

## Prepare the Linux TFTP host

With the NSLU2 powered off and both USB ports empty, run from the Linux repository clone:

```sh
mkdir -p out/ram-marker
gh run download 48226900756 -R fantuz/NSLU2-revival \
  -n nslu2-output-only-ram-marker -D out/ram-marker
cd out/ram-marker
printf '%s  %s\n' e4b00c569cdb2ae07e69368af120773d59a6e2baba5072c30f27f5327f935437 nslu2-marker-initramfs.cpio | sha256sum -c -
printf '%s  %s\n' 87bbabe65b2652e0459fcf53cbe7ccd297435b05b51a6ed8cc9ca65d91325d9a nslu2-marker-kernel.bin | sha256sum -c -
cksum nslu2-marker-initramfs.cpio nslu2-marker-kernel.bin
cat init.txt
sudo install -m 0644 nslu2-marker-initramfs.cpio /srv/tftp/nslu2-marker-initramfs.cpio
sudo install -m 0644 nslu2-marker-kernel.bin /srv/tftp/nslu2-marker-kernel.bin
```

Both SHA-256 checks must say `OK`; the POSIX checksums must match the table. Keep the known-working TFTP server at `192.168.0.2:69`. The distinct filenames prevent an old probe from being served under the new names.

## Capture and boot

In PuTTY, before opening the serial session, use **Session → Logging → All session output** and a new file such as `C:\Users\maf\Downloads\NSLU2\serial-marker-2026-12-09.log`. Set 115200 8N1 and use the known receive-only connection. If that connection interferes with catching RedBoot, attach it only after RedBoot is halted, as in the successful earlier trial. Keep adapter TX and VCC disconnected. The serial log matters even if the screen scrolls too fast to read.

On the Linux host, return to the repository root and capture the interactive RedBoot console output too:

```sh
cd ~/NSLU2-revival
mkdir -p out/diagnostics
(set -o pipefail; python3 -u scripts/catch-redboot-delayed.py --timeout 90 --expect-source 192.168.0.2 --console 2>&1 | tee "out/diagnostics/redboot-marker-$(date +%Y%m%d-%H%M%S).log")
```

Start the helper before powering on the NSLU2. At `console>`, run:

```text
load -r -b 0x01d00000 -h 192.168.0.2 nslu2-marker-initramfs.cpio
cksum -b 0x01d00000 -l 0x0002d330
load -r -b 0x01000000 -h 192.168.0.2 nslu2-marker-kernel.bin
cksum -b 0x01000000 -l 0x002fee67
```

Proceed only if RedBoot prints `3738489656 185136` and `3392665927 3141223`. Then:

```text
exec 0x01000000
```

Expect Linux `6.12.33`, the one-time `userspace reached` marker, and an `alive` marker every 30 seconds. There is no prompt to type into. If the unit later reboots into its old Debian kernel, the serial log's Linux-version lines will show when that happened.
