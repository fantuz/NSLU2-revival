# RAM-only initramfs LED probe — first hardware attempt, 2026-12-08

**Status:** Both RedBoot RAM checksums matched the experimental build, but the expected LED marker did not appear after `exec`. Linux kernel entry and initramfs `/init` execution remain unconfirmed.

## Inputs and procedure

The owner followed the [experimental RAM-only probe playbook](https://github.com/fantuz/NSLU2-revival/blob/diagnostic-initramfs/docs/ram-initramfs-probe.md) from [draft PR #1](https://github.com/fantuz/NSLU2-revival/pull/1). Its [CI artifact](https://github.com/fantuz/NSLU2-revival/actions/runs/48057236310/artifacts/16166023112) contains an uncompressed `mini-initramfs.cpio` and a raw OpenWrt kernel with patched appended device tree, `openwrt-ram-init-kernel.bin`. The playbook prescribes loading the cpio first at `0x01d00000`, then the kernel at `0x01000000`, and finally issuing plain `exec`. It also prescribes removing USB keys. The owner confirmed the checksums and `exec`, but did not separately reconfirm the physical USB setup or paste the complete RedBoot transcript.

| RedBoot check | Owner-confirmed result | CI build expectation |
| --- | ---: | ---: |
| `mini-initramfs.cpio` | `389757106 186312` | `389757106 186312` |
| `openwrt-ram-init-kernel.bin` | `3039644732 3141223` | `3039644732 3141223` |

These matching POSIX checksums confirm the specified byte counts and checksum values at the RAM addresses checked by RedBoot. They do not confirm that Linux read or executed either image.

## Visible result

After `exec` and a wait of a few minutes, the owner reported the **old blinking orange/red Ready/Status LED pattern**, with **both green disk LEDs off**. The positive marker specified by the mini init — steady red status and both green disk LEDs steady on — was not observed. No UART boot log was available. No flash-write command was part of this RAM-only procedure, and no NSLU2 flash write was reported.

The owner also retried with and without DHCP and reported no improvement. This probe's mini init intentionally does not configure Ethernet, request DHCP, or start SSH. Network silence is therefore expected and does not diagnose this attempt.

## Interpretation and next evidence

The missing marker does not identify where boot stopped. Possibilities include RedBoot handoff, early kernel startup, device-tree initrd bounds, archive unpack, `/init` launch, or LED control. It also does not prove that the prior USB-root problem is the cause, because this probe was designed to run from RAM. The next decisive observation is a passive **3.3 V UART serial boot log**, captured from power-on through `exec` and the subsequent minutes. Preserve this result as inconclusive; do not infer a working kernel or userspace from the matching checksums alone.
