# NSLU2 3.3 V serial console

**Status:** receive-only capture has recorded OEM RedBoot, Linux 6.12.33, USB enumeration and RAM userspace on Unit A. Use Ethernet for commands and serial for boot evidence. Bidirectional input remained unreliable in the [recorded trial](../tests/ram-boot-2026-12-09.md). For the current two-file RAM procedure, see the [revival guide](revival-journey.md#reproduce-the-working-baseline).

## Hardware and J2 pinout

Use a USB-to-UART adapter whose **TX and RX signals are 3.3 V logic**. An adapter advertised with a selectable 3.3 V power pin is not enough unless its signal level is also 3.3 V. A PC RS-232/DB9 port is not directly compatible with the NSLU2's TTL UART. The [NSLU2 pinout record](https://www.rigacci.org/wiki/doku.php/doc/appunti/hardware/nslu2) gives the J2 pins and 115200 8N1 settings; an [NSLU2 lab](https://cgi.cse.unsw.edu.au/~cs9242/06/project/slug.shtml) used an FT232RL interface at 3.3 V. [Opening and serial-connector photos](https://wtarreau.blogspot.com/2006/10/hacking-into-linksys-nslu2_8.html) provide a visual reference.

With NSLU2 power disconnected, open the case carefully and locate the four J2 contacts near the RTC/battery area. Identify **pin 1 by the white stripe** next to it before counting pins. If J2 has bare pads, fit a stable header or wires with power disconnected and inspect for solder bridges. A multimeter continuity check from J2 ground to a connector shield can help confirm orientation. Do not rely on wire colours or an unrelated board photo for pin numbering.

| NSLU2 J2 pin | Signal | USB-UART connection |
| --- | --- | --- |
| 1, white stripe | 3.3 V | **Leave unconnected.** |
| 2 | NSLU2 RXD | Adapter TX, optional for two-way console. |
| 3 | NSLU2 TXD | Adapter RX. |
| 4 | GND | Adapter GND. |

For the first capture, connect **only J2 pin 3 to adapter RX and J2 pin 4 to adapter GND**. That is enough to read boot output while continuing to control RedBoot through the already verified Ethernet/Telnet route. Leave adapter TX, VCC, RTS, CTS, and DTR disconnected. Power the NSLU2 from its normal external supply, not from the UART adapter. If two-way serial input is later needed, switch off the NSLU2 before adding adapter TX to J2 pin 2.

## Capture from the Debian or Ubuntu host

Plug the adapter into the Linux host and identify its stable device name:

```sh
ls -l /dev/serial/by-id/ 2>/dev/null || true
sudo dmesg --follow
```

Stop `dmesg --follow` with Ctrl-C once the adapter appears. The device is often `/dev/ttyUSB0`; it may instead be `/dev/ttyACM0`. Replace the example path below with the device actually shown. Install `picocom` if needed, then start capture **before** applying NSLU2 power:

```sh
sudo apt-get install picocom
script -q -f -c 'picocom --baud 115200 --flow n --parity n --databits 8 --stopbits 1 /dev/ttyUSB0' /tmp/nslu2-serial-boot.log
```

If opening the serial device is denied, run `script` with `sudo` for this session or grant the Linux user serial-device access. `script -f` flushes received output to the log as it arrives. The [picocom manual](https://manpages.debian.org/unstable/picocom/picocom.1.en.html) documents 115200 8N1 and no flow control; the [script manual](https://www.man7.org/linux/man-pages/man1/script.1.html) documents the capture flags. Exit picocom with **Ctrl-A, then Ctrl-X**. Keep the raw log outside the public repository until reviewing it for MAC addresses or other identifiers.

## Capture the historical raw-kernel experiment

1. Keep the original Debian USB device detached. Put only the selected expendable test key in the intended port while NSLU2 power is off.
2. Start the serial capture, then power on the NSLU2. With the two-wire passive connection, use `scripts/catch-redboot.py` and Telnet as before to halt RedBoot. The serial terminal should print the RedBoot banner even before Linux starts.
3. TFTP-load the same verified raw kernel at `0x01000000`, check the entire `0x002fee23` bytes, and issue plain `exec` only after RedBoot again reports `POSIX cksum = 970996322 3141155`. Do not use `fis`, `upgrade`, or other flash commands.
4. Capture at least the RedBoot handoff, PCI/USB discovery, any `/dev/sda1` message, root-mount result, and the first userspace lines. Search the log for `pci`, `usb`, `sda`, `root`, `VFS`, `panic`, `Out of memory`, and `init` to locate the stall. Copy a redacted excerpt into a test log after the cause is understood.

If no serial text appears at power-on, recheck the adapter device, 115200 8N1 settings, J2 orientation, and the passive TX-to-RX/GND wiring before changing boot images. A serial capture alone writes neither flash nor USB storage.
