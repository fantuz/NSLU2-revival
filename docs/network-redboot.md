# Catch RedBoot over Ethernet

**Status:** the helper caught RedBoot on one NSLU2; see the [first hardware session](../tests/redboot-first-session-2026-12-08.md).

The stock NSLU2 RedBoot briefly accepts Telnet at `192.168.0.1:9000` after power-on, regardless of the Linux address. The [NSLU2-Linux procedure](https://www.harti.ch/harti/spare_time/nslu/NSLU2-Linux%20%20HowTo%20Telnet%20into%20Redboot.pdf) races that short window and sends Ctrl-C. [`catch-redboot.py`](../scripts/catch-redboot.py) automates only those two actions, then accepts a limited set of read-only inventory commands. It does not flash anything or invoke TFTP.

## Host setup

1. Power off the NSLU2 with its front button and wait for the LEDs to go out. Remove the old USB key only after it is off. Keep that key aside for [imaging](hardware-intake.md).
2. Connect the NSLU2 and a Linux host through an isolated Ethernet switch. A switch keeps the host link up while the NSLU2 starts; a direct cable may also work. Disconnect other networks using `192.168.0.0/24` to avoid a routing conflict.
3. Identify the host Ethernet interface with `ip -br link`. Add a temporary address, replacing `enp1s0` with the actual interface:

   ```sh
   sudo ip link set enp1s0 up
   sudo ip address add 192.168.0.2/24 dev enp1s0
   ```

   The Python helper needs no root privileges. It uses only the standard library.

## Catch the prompt

Run the helper **before** powering on the NSLU2:

```sh
python3 scripts/catch-redboot.py --timeout 90
```

Power on normally, **without holding Reset**. The script repeatedly attempts the Telnet connection and sends Ctrl-C as soon as it connects. Success is a `RedBoot>` prompt followed by `inventory>`. On the OEM RedBoot 1.92 observed so far, use `help`, `version`, and `ip_address` for a read-only inventory. This build rejects `fis list` and does not implement `fconfig -l`, although the helper allows those read-only commands for other RedBoot variants. `quit` closes the connection but leaves RedBoot halted; power-cycle the unit when finished. The helper rejects commands outside its read-only list.

If the short window is missed, power off with the front button and repeat. Once caught, RedBoot remains at its prompt, so the old USB filesystem has not been mounted. No USB key is needed for this inventory. Save the output in the [boot session template](../tests/boot-session-template.md), redacting any private network identifiers before sharing it.

This is the interactive RedBoot console used later for a [TFTP kernel test from RAM](tftp-boot.md). It is **different** from firmware upgrade mode, which uses Reset during power-on and `upslug2`. See [recovery](recovery.md) for that procedure. Do not use `fis erase`, `fis write`, `fis create`, `fconfig` without `-l`, or `upslug2` during this inventory.

After the session, remove the temporary host address if you no longer need it:

```sh
sudo ip address del 192.168.0.2/24 dev enp1s0
```
