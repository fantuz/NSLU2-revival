# Optional OpenWrt factory-MAC profile

The RAM network diagnostics proved the complete path from NPE-B firmware and
Ethernet link through router DHCP and a remote BusyBox shell. The accepted RAM
diagnostic now restores and verifies the unit's RedBoot factory address before
DHCP. A future direct persistent OpenWrt USB root needs the same deterministic
identity during normal board initialization.

This profile is an opt-in candidate for a future OpenWrt USB-root image. It is
not applied to the reproducible Linux 6.18.66 baseline, the RAM probe, RedBoot,
or any flash image.

## What the profile does

The rootfs overlay installs
`/etc/board.d/03_nslu2_factory_mac`. On `linksys,nslu2` only, that script:

1. sources OpenWrt's `/lib/functions/system.sh`;
2. reads six bytes with
   `mtd_get_mac_binary "RedBoot" 0x3ffb0`;
3. accepts only an exact lowercase EUI-48 that is neither all-zero nor
   all-`ff`, and whose first octet is a globally administered unicast value;
4. keeps `lan` on `eth0` with DHCP;
5. writes the accepted address to the generated `lan` configuration with
   `ucidef_set_interface_macaddr` and to the board label with
   `ucidef_set_label_macaddr`.

An empty, short, malformed, multicast, or locally administered value is
refused. The script reports the refusal and leaves the interface without a
forced address; it never tries to repair flash. Upstream `02_network` has
already enabled DHCP, so this recovery path can still send DHCP using the
kernel's random locally administered MAC. That is deliberately a reachable
recovery fallback, not fail-closed deterministic identity, and it fails the
promotion gate.

The accompanying kernel patch adds:

    CONFIG_MTD_REDBOOT_PARTS_READONLY=y
    # CONFIG_MTD_PARTITIONED_MASTER is not set

The first setting applies only to names covered by upstream Linux's RedBoot
parser policy: entries beginning with `RedBoot` and the exact name
`FIS directory`. On the observed NSLU2 layout this masks writes to `RedBoot`
and `FIS directory`, but not `SysConf`, `Loader`, `Kernel`, or `Ramdisk`. The
second setting retains the safer default in which Linux does not also expose a
writable master MTD device spanning the partitions. Neither setting writes
flash, and this profile does not claim full flash write protection. Until a
separate `SysConf` guard is implemented and verified, the persistent image
remains unqualified and must not include or invoke flash-mutation utilities.

## First-boot scope and media binding

`03_nslu2_factory_mac` is an OpenWrt `board.d` initializer. It supplies the
MAC while board and network configuration are first generated; it is not an
every-boot consistency guard. After that first boot, the writable USB root
contains the generated UCI and board data and is bound to that physical NSLU2.

Assign one USB root to one labelled unit. For Units A, B, and C, separately
restore the same verified canonical image to three pristine roots that have
never booted. Never move a booted root to another NSLU2, and never clone a root
after its first boot: either action can carry the first unit's MAC into the
next unit's UCI configuration. Reassigning media requires a complete restore
from the canonical never-booted image, not a partial UCI edit or copy of a
previously booted filesystem.

## Apply it to a separate checkout

Use a clean checkout of pinned OpenWrt commit
`8e9e284c88457c131d172d5bf57aa2b176affc64` that is separate from the
baseline build directory:

    scripts/apply-nslu2-factory-mac-profile.sh \
      "$PWD/.work/openwrt-6.18.66-factory-mac"

The apply script refuses the wrong commit, a dirty tree, or an existing
overlay destination. It applies the two-line kernel patch and installs the
board overlay. The resulting OpenWrt checkout is intentionally dirty. The
baseline build script will reject it, which prevents this optional profile
from changing the published baseline artifact by accident.

For the intended safe persistent profile, resolve it together with the
graceful power/reset policy:

    {
      cat kernel/openwrt-6.18.66/openwrt.seed.config
      cat profiles/graceful-power/openwrt.config
    } > .work/openwrt-6.18.66-factory-mac/.config
    make -C .work/openwrt-6.18.66-factory-mac defconfig

The MAC overlay does not install a button handler or change the graceful-power
configuration. The combined image must still resolve
`CONFIG_TARGET_BUTTON_CUSTOMIZATION_RESET_DISABLED=y`, keep the normal
runtime `/etc/rc.button/reset` handler absent, retain early boot failsafe,
and keep the power-button path enabled.

Static validation before and after applying the profile is:

    python3 scripts/check-nslu2-factory-mac-profile.py \
      --openwrt .work/openwrt-6.18.66-factory-mac
    scripts/apply-nslu2-factory-mac-profile.sh \
      .work/openwrt-6.18.66-factory-mac
    python3 scripts/check-nslu2-factory-mac-profile.py \
      --openwrt .work/openwrt-6.18.66-factory-mac --applied

CI also parses the scripts with both `dash` and BusyBox `ash`, exercises
valid and invalid MAC cases, resolves the OpenWrt target together with the
graceful power profile, and checks the pinned-source assumptions. These checks
do not replace a board trial.

## Hardware acceptance plan

Use Unit A and a separately restored, pristine expendable USB root first. Keep
the surviving Debian media disconnected and capture serial output. Record the
canonical pre-first-boot image hash, the USB media serial, and the unit label;
that root becomes permanently bound to Unit A after this boot.

1. Before trusting DHCP identity, read the value through the same production
   helper and compare it with RedBoot's reported address:

       . /lib/functions/system.sh
       mtd_get_mac_binary "RedBoot" 0x3ffb0
       cat /sys/class/net/eth0/address
       uci -q get network.lan.macaddr
       get_mac_label

   All four addresses must be the same globally administered unicast address.
   Do not create a router reservation on a mismatch.
2. Record `/proc/mtd`, `/sys/class/mtd/mtd*/flags`, the effective kernel
   configuration, and the boot log. Require the named `RedBoot` and
   `FIS directory` partitions, `CONFIG_MTD_REDBOOT_PARTS_READONLY=y`, and
   `# CONFIG_MTD_PARTITIONED_MASTER is not set`. For both protected partitions,
   require the `MTD_WRITEABLE` (`0x400`) flag bit to be clear. Record that
   `SysConf` remains outside this upstream parser policy; do not perform a write
   test. This accepts only the factory-identity read path. Full persistent-image
   promotion remains blocked until `SysConf` protection is implemented and
   verified.
3. Complete three cold boots. On every boot, require the same MAC, a real
   router DHCP lease on the home LAN, carrier, ping, and an authenticated
   remote shell. Record the lease and neighbor-table entry.
4. Restore the verified canonical image separately to a never-booted root for
   Unit B and another never-booted root for Unit C. Do not move Unit A's root
   or clone any post-first-boot filesystem. Record each unit-to-media binding.
   Each unit must reproduce its own RedBoot address. Then run all qualified
   units with their assigned roots at once and require three distinct MAC
   addresses and three non-conflicting DHCP leases.
5. With the graceful-power profile included, verify that the normal runtime
   reset handler remains absent and perform the documented three-cycle
   power-button shutdown test. The MAC profile must not weaken reset safety.
6. Power off cleanly and boot the prior expendable image to prove rollback.
   Because this profile issues no flash writes, it creates no RedBoot or
   `SysConf` state that requires restoration.

Promotion fails on a changed MAC across cold boots, a locally administered or
multicast address, an invalid-read DHCP recovery fallback, a missing/ambiguous
RedBoot partition, a DHCP collision, a root moved between units, a root cloned
after first boot, a re-enabled runtime factory-reset handler, any evidence of
an MTD write, or any claim that `SysConf` is protected without a separately
implemented and verified guard.


