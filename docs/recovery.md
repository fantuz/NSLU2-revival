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
   fis list
   fconfig -l
   ```

   `fconfig -l` lists configuration without changing it. The NSLU2 also uses hard-coded flash offsets, so `fis list` is only part of the inventory. [RedBoot configuration guide](https://ecos.sourceware.org/docs-latest/redboot/configuring-the-redboot-environment.html) · [NSLU2 flash layout](https://www.cyrius.com/debian/nslu2/boot/)

Stock RedBoot also offers a brief [Telnet window at `192.168.0.1:9000`](https://www.harti.ch/harti/spare_time/nslu/NSLU2-Linux%20%20HowTo%20Telnet%20into%20Redboot.pdf) for a unit without serial wiring. Use an isolated Ethernet connection because the window is short and the address is fixed.

## Recovery path if Linux does not start

The NSLU2's RedBoot network upgrade mode runs without the USB key or a working OS. The [`upslug2` manual](https://manpages.ubuntu.com/manpages/xenial/man8/upslug2.8.html) describes disconnecting USB devices, powering off, holding the rear reset button while powering on, and releasing it when the status LED changes from amber to red after about ten seconds. Alternating red/green indicates upgrade mode.

Ordinary `upslug2` flashing preserves RedBoot and SysConf. Its `--verify` mode compares an image without writing flash; `--Complete-reprogram` rewrites RedBoot and SysConf and is outside this first recovery attempt. Prepare a matching USB root filesystem before flashing the published OpenWrt factory image.

If the original USB key is still physically available, make an image of it on another computer before attempting a repair.


