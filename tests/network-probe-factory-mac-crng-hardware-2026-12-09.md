# Factory-MAC and CRNG-gate hardware trial — 2026-12-09

**Status:** corrected run 48377739197 artifact 16320423392 passed the complete RAM-only hardware gate on 2026-12-10. The NSLU2 restored its factory MAC before DHCP, waited for CRNG readiness, created the token and listener only afterward, and accepted an interactive PTY-backed shell. The earlier artifact remains hardware-rejected and superseded.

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

## Corrected hardware acceptance — 2026-12-10

The corrected artifact completed two physical boots on Unit A. The first began with empty USB ports and later enumerated the expendable key by hotplug; the second booted with the same key already attached. Both remained RAM-rooted and made no flash write.

The sanitized serial order was:

```text
NSLU2_NET_FACTORY_MAC_READ: 00:14:bf:62:ce:c2
NSLU2_NET_FACTORY_MAC_APPLIED: 00:14:bf:62:ce:c2
NPE-B: firmware functionality 0x2, revision 0x2:1
eth0: link up, speed 100 Mb/s, full duplex
NSLU2_NET_DHCP_BOUND: ip=192.168.2.177 subnet=255.255.255.0 router=192.168.2.1
NSLU2_NET_DHCP_OK: 192.168.2.177
NSLU2_NET_MAC:
00:14:bf:62:ce:c2
NSLU2_NET_CRNG_WAIT: entropy=0
... monotonically increasing wait markers ...
NSLU2_NET_CRNG_WAIT: entropy=252
random: crng init done
NSLU2_NET_CRNG_READY: entropy=256
NSLU2_NET_TOKEN: <redacted>
NSLU2_NET_LISTENING: 192.168.2.177:2323
NSLU2_NET_LOGIN_ACCEPTED
```

CRNG initialization occurred at approximately 253.9 seconds on one boot and 243.6 seconds on the boot with USB already attached. No `NSLU2_NET_CRNG_FATAL` marker occurred. The token and listener appeared only after `NSLU2_NET_CRNG_READY`, and subsequent heartbeats continued to report the listener alive.

The accepted BusyBox shell proved:

- Linux 6.12.33 on ARMv5TE big-endian;
- factory MAC `00:14:bf:62:ce:c2` still present on `eth0`;
- address `192.168.2.177/24` and default route through `192.168.2.1`;
- entropy availability `256`;
- working `/dev/ptmx` and devpts with `gid=5,mode=620,ptmxmode=666`;
- `MemAvailable: 16584 kB`; and
- `NSLU2_M2_SHELL_OK` from the interactive shell.

`mount` listed only RAM `rootfs`, proc, sysfs, and devpts. No USB filesystem or flash partition was mounted. The full local logs contain boot-local tokens and are not published; every token in this record is replaced with `<redacted>`.

### Additional USB enumeration evidence

The expendable SanDisk Cruzer Blade enumerated successfully both after hotplug and when present at boot:

```text
Direct-Access     SanDisk  Cruzer Blade
[sda] 15630336 512-byte logical blocks: (8.00 GB/7.45 GiB)
sda: sda1
/sys/class/block/sda/dev = 8:0
/sys/class/block/sda/sda1/dev = 8:1
```

There were no USB resets, disconnects, I/O errors, OOM events, or reboots. `/dev/sda` and `/dev/sda1` were intentionally absent because this minimal initramfs has neither devtmpfs nor static block nodes. The attempted mount therefore failed before opening the filesystem and made no persistent write. A dedicated inspection initramfs must provide explicit block nodes and mount only with `ro,noload`.

A final read-only sysfs check of `/sys/bus/usb/devices/3-1/serial` returned `4C530599950804111501`, matching the intended expendable Cruzer. Model, capacity, partition layout, device numbers, and physical-media serial therefore close USB enumeration Gate 0. The non-blocking `NPE-A` reset timeout does not affect Ethernet, which uses the working NPE-B path. RX drops observed in the interactive session are tracked for later soak testing but did not break this gate.

The artifact archive and extracted files were independently verified before the trial. The sanitized runtime packet does not include the separate RedBoot console transcript; the published SHA-256 and POSIX checksum pairs below remain mandatory for every repeat run.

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

Expect the CRNG wait to last roughly four minutes on the observed unit. Preserve the serial log, but redact the boot-local token before publication. Any CRNG fatal marker rejects a repeat run. The 2026-12-10 corrected retest passed every runtime acceptance condition, so PR #26 is hardware-accepted.
