# Graceful NSLU2 power button

The NSLU2 does **not** use ACPI. It is an ARM/XScale IXP42x board whose
front buttons and power latch are wired directly to GPIOs. Linux 6.18 already
describes the complete hardware path:

- GPIO 5 is a `KEY_POWER` input;
- GPIO 12 is a `KEY_RESTART` input;
- GPIO 8 is the `gpio-poweroff` output, with a 5-second cutoff timeout.

OpenWrt's IXP4xx kernel already enables `CONFIG_POWER_RESET_GPIO=y`, and the
target already selects the standard `gpio_keys` input driver. The missing
userspace bridge is `kmod-button-hotplug`: it converts `KEY_POWER` input
events to OpenWrt button hotplug events. OpenWrt's existing
`/etc/rc.button/power` then invokes `/sbin/poweroff` on button release.
After services stop and the USB root is unmounted, the kernel's
`gpio-poweroff` driver asserts GPIO 8 to cut the NSLU2's power.

This profile is for a future persistent USB-root image. It changes no RedBoot
or flash state and is not present in the small RAM network probe.

The current [combined RAM diagnostic](../tests/combined-usb-power-control-hardware-plan.md)
uses its own small button listener and shutdown wrapper to prove GPIO input,
sync, clean diagnostic unmount and physical power cutoff.
[Unit A passed the front-button test](../tests/unit-a-ram-usb-power-2026-12-15.md)
on December 15 after the guarded USB inspection had unmounted the key.
The operator observed all LEDs off. The OpenWrt `procd` and button-hotplug
path described here still requires separate validation.

## Profile

Append [`openwrt.config`](../profiles/graceful-power/openwrt.config) after the
NSLU2 target selection and before `make defconfig`:

```sh
cat kernel/openwrt-6.18.66/openwrt.seed.config \
  profiles/graceful-power/openwrt.config > /path/to/openwrt/.config
make -C /path/to/openwrt defconfig
```

`CONFIG_IMAGEOPT=y` is required because OpenWrt exposes the target-button
customization symbols through its image-configuration menu. Without that
parent option, `make defconfig` correctly discards the requested reset-handler
setting.

The resolved image must contain:

```text
CONFIG_IMAGEOPT=y
CONFIG_TARGET_BUTTON_CUSTOMIZATION=y
# CONFIG_TARGET_BUTTON_CUSTOMIZATION_FAILSAFE_DISABLED is not set
CONFIG_PACKAGE_kmod-input-gpio-keys=y
CONFIG_PACKAGE_kmod-button-hotplug=y
CONFIG_TARGET_BUTTON_CUSTOMIZATION_RESET_DISABLED=y
```

Do **not** also select `kmod-gpio-button-hotplug`. It is an alternative
replacement for `gpio_keys`, and loading both implementations for the same
`gpio-keys` device is not a supported profile.

The reset-button customization is deliberate. Once button hotplug is active,
the stock OpenWrt reset handler can factory-reset a writable overlay after a
long press. This project removes that normal-runtime handler. Use an
authenticated `reboot` command instead. The separate early-boot failsafe
mechanism is not removed by this profile.

CI validates these assumptions against pinned OpenWrt commit
`8e9e284c88457c131d172d5bf57aa2b176affc64` and upstream Linux 6.18 with:

```sh
python3 scripts/check-nslu2-power-profile.py \
  --openwrt /path/to/pinned/openwrt \
  --linux /path/to/linux-v6.18
```

A static check is not a hardware result. The final USB-root build must also
record its effective OpenWrt and kernel configurations and package manifest.

## First hardware test

Use Unit A and only the expendable USB root. Keep the original Debian media
disconnected.

1. Confirm the system has completed boot and is reachable through the tested
   network control path.
2. Save serial output and run:

   ```sh
   grep -E 'button_hotplug|gpio_keys|gpio-poweroff' /proc/modules
   test -x /etc/rc.button/power
   test ! -e /etc/rc.button/reset
   logread -f
   ```

   `gpio-poweroff` may be built in and therefore absent from
   `/proc/modules`; confirm it in `dmesg` or the saved effective kernel
   config as well.
3. Press and release the front power button once. Do not hold the recessed
   reset button.
4. Require evidence that services stopped, the USB root was unmounted or
   remounted read-only, the kernel reached power-off, and the unit physically
   lost power within the device-tree's 5-second timeout.
5. On the Linux host, inspect the expendable key read-only and run an offline
   read-only filesystem check before promoting the profile:

   ```sh
   sudo e2fsck -fn /dev/disk/by-label/NSLU2ROOT
   ```

   Resolve the label to the exact expendable partition first; never substitute
   the original Debian key.

Repeat three cold boot/button-shutdown cycles on Unit A before trying Units B
and C. Record the button event, shutdown duration, final serial lines, ext4
check, and whether the board actually removed power.

## Failure boundaries

- A `KEY_POWER` event without shutdown indicates missing
  `kmod-button-hotplug` or a userspace hotplug/procd problem.
- A clean kernel halt without physical cutoff indicates the GPIO 8 power-latch
  path needs hardware investigation; it is not an ACPI problem.
- The RAM network probe intentionally lacks procd, the button-hotplug module,
  and a writable USB root. Its front button is not a graceful-shutdown test.
- Never use `poweroff -f`, pull power during USB writes, or enable the stock
  long-press factory-reset policy merely to make the button appear active.
