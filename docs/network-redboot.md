# Catch RedBoot over Ethernet

**Status:** the helper caught RedBoot on one NSLU2; see the [first hardware session](../tests/redboot-first-session-2026-12-08.md).

The stock NSLU2 RedBoot briefly accepts Telnet at `192.168.0.1:9000` after power-on, regardless of the Linux address. The [NSLU2-Linux procedure](https://www.harti.ch/harti/spare_time/nslu/NSLU2-Linux%20%20HowTo%20Telnet%20into%20Redboot.pdf) races that short window and sends Ctrl-C. [`catch-redboot.py`](../scripts/catch-redboot.py) automates those two actions, then defaults to a limited read-only inventory. It does not flash anything or invoke TFTP automatically.

## Host setup

1. Power off the NSLU2 with its front button and wait for the LEDs to go out. Remove the old USB key only after it is off. Keep that key aside for [imaging](hardware-intake.md).
2. Connect the NSLU2 and a Linux host through an isolated Ethernet switch. A switch keeps the host link up while the NSLU2 starts; a direct cable may also work. Disconnect other networks using `192.168.0.0/24` to avoid a routing conflict.
3. Identify the host Ethernet interface with `ip -br link`. Add a temporary address, replacing `enp1s0` with the actual interface:

   ```sh
   sudo ip link set enp1s0 up
   sudo ip address add 192.168.0.2/24 dev enp1s0
   ```

   The Python helper needs no root privileges. It uses only the standard library.
4. For this NSLU2, leave the USB-to-UART adapter disconnected while catching RedBoot over Ethernet. In our tests, having the COM connection attached made the Telnet catch unreliable. Once the helper confirms `RedBoot>`, reconnect the adapter for passive serial logging before the RAM boot test. Keep the adapter's TX lead disconnected from the NSLU2's RX pin unless you deliberately need serial input. [RedBoot can select the first console that receives input](https://www.ecos.sourceware.org/docs-2.0/ref/user-interface.html); the precise cause of our interference is not yet proven.

## Catch the prompt

Run the helper **before** powering on the NSLU2:

```sh
python3 scripts/catch-redboot.py --expect-source 192.168.0.2 --timeout 90
```

Power on normally, **without holding Reset**. The script repeatedly attempts the Telnet connection and sends Ctrl-C as soon as it connects. Success is a `RedBoot>` prompt followed by `inventory>`. On the OEM RedBoot 1.92 observed so far, use `help`, `version`, and `ip_address` for a read-only inventory. This build rejects `fis list` and does not implement `fconfig -l`, although the helper allows those read-only commands for other RedBoot variants. `quit` closes the connection but leaves RedBoot halted; power-cycle the unit when finished. The helper rejects commands outside its read-only list.

To continue directly into a command console on the **same caught TCP connection**, add `--console`:

```sh
python3 scripts/catch-redboot.py --expect-source 192.168.0.2 --timeout 90 --trace --console
```

After the catch, the helper sends the read-only `version` command and requires a returning `RedBoot>` prompt to confirm the connection still responds. It then accepts commands you type without requiring `quit` or a second Telnet session. The console is unrestricted; use the RAM-only `load`, `cksum`, and `exec` sequence from the [TFTP playbook](tftp-boot.md), and do not type flash-writing commands. `quit` or `exit` still closes the local helper. After `exec`, RedBoot normally hands control to the kernel, so the network console may stop responding.

Before waiting, the helper prints the host source address selected by its route probe. The optional `--expect-source` check stops before power-on if it is not `192.168.0.2`. On success it reports the TCP connection attempt, elapsed time, and number of Ctrl-C bytes sent. On timeout it reports TCP attempts, successful connections, boot countdowns seen, Ctrl-C bytes sent, and the last socket error. If there were no TCP connections, check `ip route get 192.168.0.1` and `ip neigh show 192.168.0.1 dev enp1s0`, then check the switch path. If TCP connected but no stable prompt appeared, repeat with the serial adapter fully detached. The helper waits briefly to confirm a stable interactive prompt, since an automatic boot command can also print `RedBoot>`.

Each TCP attempt stays pending for up to ten seconds by default. A packet capture from this unit showed a SYN-ACK arriving 4.8 seconds after its SYN; with the previous one-second wait, Linux had already closed that socket and answered with RST. A definite connection refusal still triggers a quick retry. Use `--connect-timeout 15` if a new trace shows a valid SYN-ACK arriving later than ten seconds. The overall `--timeout` remains the limit for the whole catch attempt.

For a missed catch, add `--trace` to the helper command. It prints the path of a new JSON Lines file under `out/diagnostics/` and records the elapsed time, duration, and error for each TCP attempt, plus counts of any RedBoot bytes and interrupts after a connection. The final summary groups connection errors. The trace does not include raw RedBoot output. The `out/` directory is ignored by Git; keep raw traces local until private network details are reviewed. Socket tracing cannot show whether a SYN packet actually reached the NSLU2, so use the packet capture procedure below when every attempt fails before TCP connects.

### Optional: avoid ARP delay

The RedBoot Telnet window is about two seconds. If the Linux host is still resolving ARP during that window, an optional static neighbor entry can remove that delay. Use the **actual MAC address of the particular NSLU2 being tested**; you have three units, so do not reuse an address from another one. This changes only the Linux host's neighbor table. On the isolated Ethernet link, with `enp1s0` replaced by the actual wired interface:

```sh
printf 'MAC address of this NSLU2: '
read -r slug_mac
sudo ip neigh replace 192.168.0.1 lladdr "$slug_mac" nud permanent dev enp1s0
ip neigh show 192.168.0.1 dev enp1s0
```

Start `catch-redboot.py` before powering on as above. When finished, remove the temporary neighbor entry, even if the catch failed:

```sh
sudo ip neigh del 192.168.0.1 dev enp1s0
```

The [original NSLU2-Linux instructions](https://www.harti.ch/harti/spare_time/nslu/NSLU2-Linux%20%20HowTo%20Telnet%20into%20Redboot.pdf) also recommend a static ARP entry for this narrow window. The [Linux `ip neigh` manual](https://man7.org/linux/man-pages/man8/ip-neighbour.8.html) documents `replace`, `permanent`, and `del`.

### Capture packets if TCP connections stay at zero

In a second Linux terminal, start this capture with the actual wired interface before powering on. Wait for `listening on`, then start the helper in the first terminal and power on the NSLU2. Stop the capture with Ctrl-C after a catch or about twenty seconds later:

```sh
sudo tcpdump -i enp1s0 -e -nn -tttt -l \
  'arp or (tcp port 9000 and host 192.168.0.1)'
```

Host SYN packets with no SYN-ACK show that the socket is trying but nothing is answering over this path. No host SYN packets point back to the Linux route, interface, or local network stack. If a SYN-ACK is followed immediately by a host RST, compare its timestamp with the original SYN and the trace's per-attempt timeout: the reply may have arrived after the helper closed that socket. Do not infer that the NSLU2 received a SYN merely because the host capture shows it being sent.

If the short window is missed, power off with the front button and repeat. Once caught, RedBoot remains at its prompt, so the old USB filesystem has not been mounted. No USB key is needed for this inventory. Save the output in the [boot session template](../tests/boot-session-template.md), redacting any private network identifiers before sharing it.

This is the interactive RedBoot console used later for a [TFTP kernel test from RAM](tftp-boot.md). It is **different** from firmware upgrade mode, which uses Reset during power-on and `upslug2`. See [recovery](recovery.md) for that procedure. Do not use `fis erase`, `fis write`, `fis create`, `fconfig` without `-l`, or `upslug2` during this inventory.

After the session, remove the temporary host address if you no longer need it:

```sh
sudo ip address del 192.168.0.2/24 dev enp1s0
```
