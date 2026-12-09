# RedBoot catch diagnostics, 2026-12-09

## Observations

- The Linux host and NSLU2 were connected through a switch. The host route was intended to use `192.168.0.2` for RedBoot at `192.168.0.1:9000`.
- With the USB-to-UART adapter physically attached, catching RedBoot over Ethernet appeared less reliable. The adapter TX lead was present during one RAM `exec` attempt and was then removed. The exact electrical cause is not established.
- A receive-only COM10 capture at 115200 8N1 recorded a noisy RedBoot banner, countdown text, and `^C` / `RedBoot>` at one point. This serial prompt did not prove that the Ethernet helper had connected. The raw log stays local because it contains the device MAC.
- With both UART receive and ground leads detached from the NSLU2, one 90-second helper run reported **534 TCP attempts, 0 connections, and 0 countdowns**. The status LED changed during boot, but the helper never established TCP.
- No flash write was performed in these diagnostic attempts.
- The power source is an adjustable replacement adapter, and its selected voltage, measured output, current rating, and polarity have not yet been recorded. The [Linksys guide](https://downloads.linksys.com/downloads/userguide/NSLU2-EU_V10_UG_D-WEB.pdf#page=19) specifies 5 V DC, maximum 2 A; successful boots do not establish that the adjustable supply is correctly set or stable under load.

## Changes and next test

- [PR #2](https://github.com/fantuz/NSLU2-revival/pull/2) added route-source and connection diagnostics, a longer wait after a TCP connection, and an interactive-prompt check.
- [PR #3](https://github.com/fantuz/NSLU2-revival/pull/3) increased the pending TCP connect wait from 150 ms to 1 second so cold ARP/SYN setup has time to finish. GitHub Actions passed; hardware effectiveness is not yet established.
- [PR #4](https://github.com/fantuz/NSLU2-revival/pull/4) added `--trace` with timed socket results and an error histogram. A later attempt with the one-second wait and temporary static ARP still reported zero TCP connections; no packet capture has yet been supplied.
- [PR #5](https://github.com/fantuz/NSLU2-revival/pull/5) added opt-in `--console` to verify `version` and continue on the caught TCP socket without closing it for a second Telnet session.
- Next attempt: keep the serial adapter detached, confirm the host route uses `src 192.168.0.2`, set a temporary static neighbor using the MAC verified for this exact NSLU2, and start the updated helper before powering on. Remove the neighbor entry afterward.
- If TCP connections remain zero, capture ARP and TCP port 9000 traffic on the Linux wired interface during one boot. If connections become nonzero but no prompt appears, investigate RedBoot console and Ctrl-C behavior instead.

## Serial wiring check after network diagnosis

The historical [NSLU2 J2 pinout](https://www.rigacci.org/wiki/doku.php/doc/appunti/hardware/nslu2) lists pin 1 as 3.3 V, pin 2 as board RX, pin 3 as board TX, and pin 4 as ground. With both devices off, verify J2 pin 4 against board ground and check that pins 3 and 4 are not bridged. Compare a fully detached adapter with ground-only attached on separate power-on attempts to isolate whether ground itself changes the Ethernet catch. Leave adapter TX and VCC disconnected.

