# RedBoot catch diagnostics, 2026-12-09

## Observations

- The Linux host and NSLU2 were connected through a switch. The host route was intended to use `192.168.0.2` for RedBoot at `192.168.0.1:9000`.
- With the USB-to-UART adapter physically attached, catching RedBoot over Ethernet appeared less reliable. The adapter TX lead was present during one RAM `exec` attempt and was then removed. The exact electrical cause is not established.
- A receive-only COM10 capture at 115200 8N1 recorded a noisy RedBoot banner, countdown text, and `^C` / `RedBoot>` at one point. This serial prompt did not prove that the Ethernet helper had connected. The raw log stays local because it contains the device MAC.
- With both UART receive and ground leads detached from the NSLU2, one 90-second helper run reported **534 TCP attempts, 0 connections, and 0 countdowns**. The status LED changed during boot, but the helper never established TCP.
- No flash write was performed in these diagnostic attempts.
- The power source is an adjustable replacement adapter, and its selected voltage, measured output, current rating, and polarity have not yet been recorded. The [Linksys guide](https://downloads.linksys.com/downloads/userguide/NSLU2-EU_V10_UG_D-WEB.pdf#page=19) specifies 5 V DC, maximum 2 A; successful boots do not establish that the adjustable supply is correctly set or stable under load.
- A later JSONL trace began at 02:23:13 local time and was interrupted after 13.6 seconds: 15 attempts, zero connections, 13 one-second timeouts, and one `EHOSTUNREACH`. Its route source was `192.168.0.2`. A simultaneous `tcpdump` showed the NSLU2 answering ARP for `192.168.0.1` while the host sent SYNs on port 9000. The capture continued through later attempts, so later packets cannot all be assigned to this JSONL run.
- At 02:26:37.748 the host sent a SYN to port 9000; the NSLU2 returned a valid SYN-ACK at 02:26:42.567, 4.819 seconds later. The host immediately sent RST because that one-second attempt had closed. This is direct evidence that the short connect timeout can miss a response. Other SYNs received NSLU2 RSTs; no complete TCP handshake was captured. Power-on time was not recorded, so the reason for the delayed response remains unresolved.
- After the helper's TCP connect wait was increased to ten seconds on the `fix/redboot-delayed-synack` branch, the owner reported reaching its direct RedBoot console. The new trace and terminal output have not yet been supplied, so the exact connection timing is not recorded.
- At that caught console, `version` returned over Ethernet. COM10 opened at 115200 8N1 in receive-only mode but captured zero bytes during this Telnet command; RedBoot may direct output only to its selected console channel. With no USB key attached and J2 board TX/GND reportedly connected to adapter RX/GND, the owner then reported both RAM-probe checksums matched and sent plain `exec`. A COM10 receive-only capture started before `exec` remained zero bytes for 180 seconds. LED state and the final Ethernet console line are pending. This does not yet distinguish a silent kernel from a serial receive-path problem.

## Changes and next test

- [PR #2](https://github.com/fantuz/NSLU2-revival/pull/2) added route-source and connection diagnostics, a longer wait after a TCP connection, and an interactive-prompt check.
- [PR #3](https://github.com/fantuz/NSLU2-revival/pull/3) increased the pending TCP connect wait from 150 ms to 1 second so cold ARP/SYN setup has time to finish. GitHub Actions passed; hardware effectiveness is not yet established.
- [PR #4](https://github.com/fantuz/NSLU2-revival/pull/4) added `--trace` with timed socket results and an error histogram. The subsequent trace and packet capture identified a response arriving after the one-second connect deadline.
- [PR #5](https://github.com/fantuz/NSLU2-revival/pull/5) added opt-in `--console` to verify `version` and continue on the caught TCP socket without closing it for a second Telnet session.
- Next attempt: use the helper with a ten-second TCP connect wait and start a matching `tcpdump` before power-on. Leave the serial adapter detached. If the catch succeeds, use `--console` to keep that socket open for read-only `version` verification. If a valid SYN-ACK again arrives only after the socket closes, increase `--connect-timeout` further based on the measured delay.
- If connections become nonzero but no prompt appears, investigate RedBoot console and Ctrl-C behavior instead.

## Serial wiring check after network diagnosis

The historical [NSLU2 J2 pinout](https://www.rigacci.org/wiki/doku.php/doc/appunti/hardware/nslu2) lists pin 1 as 3.3 V, pin 2 as board RX, pin 3 as board TX, and pin 4 as ground. With both devices off, verify J2 pin 4 against board ground and check that pins 3 and 4 are not bridged. Compare a fully detached adapter with ground-only attached on separate power-on attempts to isolate whether ground itself changes the Ethernet catch. Leave adapter TX and VCC disconnected.
