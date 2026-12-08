# First hardware RedBoot session — 2026-12-08

**Unit:** one of the owner's three NSLU2s; physical identifier and USB attachment during this session were not reported. **Method:** `scripts/catch-redboot.py` connected to `192.168.0.1:9000` and sent Ctrl-C during the boot-script window. No image was loaded, executed, or flashed.

The user supplied the following observations:

| Check | Observed result |
| --- | --- |
| Boot interruption | `== Executing boot script in 1.120 seconds - enter ^C to abort`, then `^C` and `RedBoot>` |
| Version | RedBoot 1.92 ROMRAM, built 2004-02-03, platform `IXDP425 Development Platform (XScale)` |
| RAM | `0x00000000-0x02000000`; available `0x000723a0-0x01ff3000` (32 MiB total) |
| NOR flash | `0x50000000-0x50800000`, 64 blocks of `0x00020000` bytes (8 MiB total) |
| Load/execute commands | `load` offers `-r`, `-h`, `-m`, `-b`; `exec` offers `-b`, `-l`, `-c`, entry point, and ramdisk options |
| OEM commands | `boot` is labeled “sercomm boot flow”; `move` is labeled “move kernel&ramdisk to ram” |
| `fis list` | Rejected. Usage shows only `fis erase` and `fis write`. |
| `fconfig -l` | Rejected as illegal command. |
| `ip_address` | Local `192.168.0.1/255.255.255.0`, gateway `192.168.0.1`, default server `0.0.0.0`, DNS `0.0.0.0` |

The `fls list` typo was rejected by the helper before transmission. No flash-changing command was sent. The [transfer-only TFTP playbook](../docs/tftp-boot.md) proposes loading the 3,141,155-byte OpenWrt kernel at `0x01000000` and comparing RedBoot's POSIX checksum with the host file. That RAM range fits this banner, but the transfer and any later kernel execution have not yet been tested. The default server is unset, so the load command specifies the host explicitly with `-h 192.168.0.2`.
