# RAM network probe hardware acceptance, 2026-12-09

**Status:** passed end-to-end on one NSLU2, with factory-MAC and entropy-timing follow-ups still open.

This run is the first complete hardware acceptance of the RAM-only network path tracked in [issue #11](https://github.com/fantuz/NSLU2-revival/issues/11). It proved the chain from a RedBoot/TFTP RAM handoff through Linux userspace, NPE Ethernet, the home router's authoritative DHCP service, a TCP listener, the token gate, and an interactive BusyBox shell. It did not write NSLU2 flash.

The diagnostic token is deliberately omitted from this public record. The listener used cleartext Telnet on a trusted diagnostic LAN; this result is functional evidence, not a claim of production-grade authentication.

## Observed result

| Check | Hardware evidence | Result |
| --- | --- | --- |
| Kernel and architecture | `Linux 6.12.33`, `armv5teb` | Pass |
| Ethernet firmware and link | NPE-B firmware loaded; `eth0` linked at 100 Mb/s, full duplex | Pass |
| Authoritative DHCP | Lease `192.168.2.106/24` from router `192.168.2.1`, lease time 28,800 seconds | Pass |
| Routing | Connected route for `192.168.2.0/24`; default route through `192.168.2.1` | Pass |
| Remote listener | TCP port 2323 accepted a connection | Pass |
| Token gate | `NSLU2_NET_LOGIN_ACCEPTED` followed by the `NSLU2-net#` shell | Pass |
| Memory after login | `MemTotal: 23376 kB`; `MemAvailable: 16656 kB` | Pass |
| Boot arguments | `console=ttyS0,115200n8 root=/dev/sda1 rw rootwait` | Recorded |

The authenticated shell returned:

```text
Linux (none) 6.12.33 #0 Sun Jun 15 15:43:49 2025 armv5teb

Destination     Gateway         Genmask         Flags Iface
0.0.0.0         192.168.2.1     0.0.0.0         UG    eth0
192.168.2.0     0.0.0.0         255.255.255.0   U     eth0
```

At the time of inspection, `eth0` had exchanged 376 receive packets and 95 transmit packets with no reported errors, overruns, carrier errors, or collisions. It did report 31 receive drops. That did not prevent DHCP, login, or the interactive checks, but should be watched during a longer soak test before assigning a packet-forwarding service.

## Acceptance boundary

This run establishes that the current diagnostic image can:

1. reach RAM userspace on real NSLU2 hardware;
2. load the NPE-B firmware and operate the IXP4xx Ethernet interface;
3. coexist with the normal home network without running a competing DHCP server;
4. obtain an address from the router's DHCP service on `192.168.2.0/24`;
5. expose a PTY-backed, token-gated BusyBox shell on port 2323; and
6. retain approximately 16.3 MiB of available memory after login.

It does not yet establish repeatable identity across cold boots or safe token generation immediately after boot.

## Required follow-ups before fleet rollout

### Restore the factory MAC before DHCP

Linux used `96:9b:b5:12:76:19`, a locally administered address, instead of this unit's RedBoot factory address `00:14:bf:62:ce:c2`. The next probe must read the factory address from the RedBoot flash data using a read-only path, validate it, apply it while `eth0` is down, verify the applied address, and only then start DHCP.

Until that succeeds, router reservations cannot be relied upon and a cold boot may present a different client identity. A failure to recover a valid factory address must stop before DHCP rather than silently use a random address.

### Wait for the CRNG before creating the token

The serial log reported:

```text
[  251.686389] random: crng init done
```

The current probe generated its token and started the listener earlier. The token therefore must not be described as cryptographically strong, even though it successfully gated this trusted-LAN diagnostic session.

The next probe must delay token generation and listener startup until it has positively detected CRNG readiness, emit explicit wait and ready markers, and fail closed if readiness cannot be established. The several-minute delay is acceptable for a diagnostic build; an entropy-source profile can be evaluated separately.

## Next acceptance run

Use the next factory-MAC/CRNG-gated artifact unchanged on each labelled NSLU2:

1. record the RedBoot MAC;
2. verify the downloaded kernel and initramfs hashes;
3. boot only into RAM;
4. confirm the applied Linux MAC equals the RedBoot MAC;
5. confirm DHCP comes from the normal home router;
6. wait for the CRNG-ready marker before connecting;
7. authenticate and run `uname -a`, `ifconfig eth0`, `route -n`, `cat /proc/meminfo`, and `cat /proc/cmdline`;
8. cold-boot each unit three times and confirm its MAC remains stable; and
9. boot all three together and confirm three unique MAC addresses and leases.

Only after those checks pass should the same procedure be promoted from a one-unit proof to the fleet refresh playbook.
