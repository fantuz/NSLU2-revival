# Inspect and recover the unit

The old Debian USB root filesystem is missing or corrupt. In the [historical Debian boot path](https://www.cyrius.com/debian/nslu2/boot/), RedBoot, APEX, a kernel, and an initramfs remained in flash. A root-mount failure is therefore plausible, but the flash contents of this particular unit are unknown.

## Serial console

The unpopulated J2 header carries 3.3 V UART signals. The white stripe identifies pin 1 in the [documented NSLU2 pinout](https://www.rigacci.org/wiki/doku.php/doc/appunti/hardware/nslu2/):

| J2 pin | Signal | USB–UART connection |
| --- | --- | --- |
| 1 | 3.3 V | Leave unconnected |
| 2 | NSLU2 RX | Adapter TX |
| 3 | NSLU2 TX | Adapter RX |
| 4 | Ground | Adapter ground |

Verify the markings on this unit before connecting. Use an adapter with **3.3 V UART signal levels**, not RS-232 or 5 V UART. Starting with ground and adapter RX alone lets us capture output before adding adapter TX. Set the terminal to **115200 8N1, no flow control**. [UNSW NSLU2 serial setup](https://cgi.cse.unsw.edu.au/~cs9242/06/project/slug.shtml)

## First boot record

1. Disconnect USB devices and capture the complete serial output from power-on through failure. Keep the raw log locally; save a copy with private network details redacted under `tests/` using the [session template](../tests/boot-session-template.md).
2. Note whether the log reaches RedBoot, APEX, Linux decompression, USB enumeration, and root mounting. Do not infer the flash layout from an LED pattern alone.
3. Interrupt RedBoot during its short startup window. Record the output of these read-only commands:

   ```text
   help
   version
   ip_address
   ```

   The [first tested OEM RedBoot 1.92](../tests/redboot-first-session-2026-12-08.md) supports `help` and `version`, but rejects `fis list` and `fconfig -l`. Its `fis` help lists only flash-changing `erase` and `write`; do not try either. Other RedBoot builds may differ. The NSLU2 also uses hard-coded flash offsets. [NSLU2 flash layout](https://www.cyrius.com/debian/nslu2/boot/)

Stock RedBoot also offers a brief [Telnet window, usually at `192.168.0.1:9000`](https://www.harti.ch/harti/spare_time/nslu/NSLU2-Linux%20%20HowTo%20Telnet%20into%20Redboot.pdf) for a unit without serial wiring. Use an isolated Ethernet connection because the window is short.

For a unit that repeatedly boots its old USB installation, first press the **front Power button once** and wait for the LEDs to turn off before removing media. The [Linksys user guide](https://downloads.linksys.com/downloads/userguide/1224638671601/NSLU2_V10_UG_D-WEB.pdf) describes this as a soft shutdown switch. If it never responds, catch the next boot at `RedBoot>` by sending Ctrl-C on serial or by connecting to RedBoot's brief Telnet window. At that prompt Linux has not mounted the USB filesystem, so power can be removed before detaching the key. A ping to the old operating system's address (for example `192.168.0.77`) does not identify RedBoot; the usual RedBoot address is `192.168.0.1`, but verify this unit's configuration.

## Recovery path if Linux does not start

The NSLU2's network **firmware upgrade mode is distinct from the interactive RedBoot prompt used for TFTP RAM booting**. It runs without the USB key or a working OS. The [`upslug2` manual](https://manpages.ubuntu.com/manpages/xenial/man8/upslug2.8.html) describes disconnecting USB devices, powering off, holding the rear reset button while powering on, and releasing it when the status LED changes from amber to red after about ten seconds. On later units this may appear dark orange. Alternating red/green indicates upgrade mode; merely entering it does not write firmware. Avoid holding the rear Reset button while the device is already running: the [Linksys user guide](https://downloads.linksys.com/downloads/userguide/1224638671601/NSLU2_V10_UG_D-WEB.pdf) documents separate network and password reset actions in that state.

Ordinary `upslug2` flashing preserves RedBoot and SysConf. Its `--verify` mode compares an image without writing flash; `--Complete-reprogram` rewrites RedBoot and SysConf and is outside this first recovery attempt. Prepare a matching USB root filesystem before flashing the published OpenWrt factory image.

If the original USB key is still physically available, make an image of it on another computer before attempting a repair.
