# Factory-MAC and CRNG-gate hardware trial — 2026-12-09

**Status:** the factory-identity and DHCP stages passed on physical hardware. The first CRNG-gated artifact then failed closed because its shell reader mishandled the numeric procfs attribute. That artifact is hardware-rejected and superseded. A corrected artifact is green offline; its hardware retest remains pending.

## Artifact disposition

The physical trial used [run 48367229419](https://github.com/fantuz/NSLU2-revival/actions/runs/48367229419), artifact 16313664231. **Do not use that artifact.** It is retained only as evidence for the diagnosed hardware failure; its old image checksums are intentionally not repeated here.

The corrected candidate is [run 48377739197](https://github.com/fantuz/NSLU2-revival/actions/runs/48377739197), [artifact 16320423392](https://github.com/fantuz/NSLU2-revival/actions/runs/48377739197/artifacts/16320423392), built from code/test head `c2d04af9a5b828bd8d4d177328fb832c1ffffca9`. It remains RAM-only and unmerged.

## Physical observations

The serial log proved the complete factory-MAC path before the failure:

```text
NSLU2_NET_FACTORY_MAC_READ: 00:14:bf:62:ce:c2
NSLU2_NET_FACTORY_MAC_APPLIED: 00:14:bf:62:ce:c2
NPE-B: firmware functionality 0x2, revision 0x2:1
eth0: link up, speed 100 Mb/s, full duplex
NSLU2_NET_ETH0_UP
NSLU2_NET_DHCP_BOUND: ip=192.168.2.177 subnet=255.255.255.0 router=192.168.2.1
NSLU2_NET_DHCP_OK: 192.168.2.177
NSLU2_NET_MAC:
00:14:bf:62:ce:c2
NSLU2_NET_CARRIER:
1
NSLU2_NET_OPERSTATE:
up
```

This is the first hardware proof that Linux used the unit's RedBoot factory address `00:14:bf:62:ce:c2`, rather than a random locally administered address, before requesting the router lease.

The next stage printed:

```text
NSLU2_NET_CRNG_FATAL: entropy_avail was missing or non-numeric
NSLU2_NET_CRNG_FATAL: readiness gate failed; token and Telnet disabled
NSLU2_NET_HEARTBEAT: CRNG fatal; token and Telnet disabled
[  250.106404] random: crng init done
```

No boot-local token or listener was created in this run. The fatal path therefore behaved correctly even though the readiness read was wrong. The complete local PuTTY log is not committed because it also contains a token from an older boot; this record contains only the sanitized markers relevant to this trial.

## Exact root cause and correction

The original helper used the BusyBox ash `read` builtin on `/proc/sys/kernel/random/entropy_avail`. BusyBox ash issues one-byte reads. Linux exposes this integer through the numeric `proc_dointvec` sysctl handler, which returns EOF when the file position is already nonzero. The builtin received only the first digit, returned failure before completing a line, and the helper's `|| entropy=` branch erased that assigned byte. The source was then falsely classified as missing or non-numeric.

The corrected helper uses one bulk read at offset zero:

```sh
entropy="$(cat "$entropy_file" 2>/dev/null)" || entropy=
```

Command substitution removes the optional trailing newline. Numeric validation, the `>= 256` readiness classification, periodic wait markers, and fail-closed behavior are unchanged. This is intentionally narrower than redesigning the gate around another random-device API.

CI now covers the real host procfs attribute under the same native BusyBox ash configuration, a newline-free fake attribute, exact threshold 256, above-threshold 1024, wait 128 then ready 256, and nonnumeric, empty, and absent sources. It also preserves factory-MAC ordering, packed-rootfs, PTY, token-gate, and no-flash assertions.

## Corrected artifact

The downloaded artifact archive is 4,344,128 bytes with SHA-256 `85ab8c74a9cb4edc4d6b81c170c243b7ddaef85dfac911c8c0ce366dc7c3518e`. An independent extraction reproduced these image values:

| Image | Size / RedBoot length | SHA-256 | POSIX `cksum` | Load address |
| --- | --- | --- | --- | --- |
| `nslu2-network-initramfs.cpio` | 313,696 / `0x0004c960` | `4fedda98638cf83fe274295aae4edc6c981a15fa68dd2317df045129f61c80cb` | `1400091319 313696` | `0x01d00000` |
| `nslu2-network-kernel.bin` | 3,141,223 / `0x002fee67` | `d68bc87f154933f539aca3986a509b374a7d52607204b3694b903b8d36c3c067` | `512989760 3141223` | `0x01000000` |

## Exact hardware retest

Keep both USB ports empty. Use receive-only 3.3 V serial, keep adapter TX and VCC disconnected, and make no flash command. After downloading and verifying only the corrected artifact, load it at RedBoot:

```text
load -r -b 0x01d00000 -h 192.168.0.2 nslu2-network-initramfs.cpio
cksum -b 0x01d00000 -l 0x0004c960
load -r -b 0x01000000 -h 192.168.0.2 nslu2-network-kernel.bin
cksum -b 0x01000000 -l 0x002fee67
exec 0x01000000
```

Do not execute until RedBoot prints both exact pairs:

```text
POSIX cksum = 1400091319 313696
POSIX cksum = 512989760 3141223
```

Acceptance requires this order:

1. `NSLU2_NET_FACTORY_MAC_READ: 00:14:bf:62:ce:c2`
2. `NSLU2_NET_FACTORY_MAC_APPLIED: 00:14:bf:62:ce:c2`
3. DHCP markers and a router lease
4. zero or more `NSLU2_NET_CRNG_WAIT: entropy=...` markers
5. `NSLU2_NET_CRNG_READY: entropy=...`
6. token and listener markers only after readiness
7. one `NSLU2_NET_LOGIN_ACCEPTED` session and usable shell

Expect the CRNG wait to last roughly four minutes on the observed unit. Preserve the serial log, but redact the boot-local token before publication. Any CRNG fatal marker rejects the corrected candidate. PR #26 must remain unmerged until this retest passes.
