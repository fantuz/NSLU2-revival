# NSLU2 modern-kernel hardware test

Copy this file for every run. Preserve the complete serial log next to the
completed record. Phase 1 is RAM/TFTP only; never flash the candidate.

## Unit and setup

- Date/time and operator:
- Unit ID (A/B/C), MAC, board revision:
- PSU measured voltage/polarity/current rating:
- USB-UART adapter and wiring:
- Serial: 115200 8N1, flow control None: yes/no
- Host distribution, wired interface, host IP:
- Switch/direct cable:
- TFTP server command/root:
- Expendable USB key model/serial/port:
- USB partition/filesystem/root userspace provenance:
- Original media physically set aside: yes/no

## Artifact provenance

- GitHub Actions run URL and ID:
- Artifact name:
- OpenWrt commit (from `source.lock`):
- Kernel version:
- Candidate filename:
- Candidate byte count / hex length:
- SHA-256 expected / observed:
- POSIX checksum expected / RedBoot observed:
- `manifest.json` retained: yes/no
- Effective OpenWrt and kernel configs retained: yes/no

## Exact RedBoot transcript

```text
load -r -b 0x01000000 -h 192.168.0.2 <candidate>
cksum -b 0x01000000 -l <manifest length>
exec 0x01000000
```

Paste the full output, including load range and checksum:

```text

```

Confirm that no flash command was issued: yes/no

## Serial checkpoints

- Linux banner/version:
- Machine model reports Linksys NSLU2: yes/no
- Reported RAM and `Memory:` line:
- Kernel command line:
- NPE Ethernet/PHY messages:
- USB host initialization:
- USB key detected as `/dev/sda`:
- Partition `/dev/sda1` detected:
- ext4 root mount result:
- init/userspace marker:
- DHCP request/lease/address:
- SSH or serial login result:
- `MemTotal`, `MemAvailable`, slab and free memory after settling:
- First kernel warning/oops/error (or `none`):

Serial-log path and SHA-256:

## Cold-boot repetitions on Unit A

| Attempt | RedBoot checksum | Kernel handoff | `/dev/sda1` root | Userspace | Network | Serial-log path | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | | | | | | | |
| 2 | | | | | | | |
| 3 | | | | | | | |

## Result and next decision

- PASS / FAIL / INCONCLUSIVE:
- Last confirmed checkpoint:
- Reproducible failure signature:
- Known-good 6.12.33 fallback retested: yes/no/not needed
- Safe next action:
- Units B/C remain untouched: yes/no
