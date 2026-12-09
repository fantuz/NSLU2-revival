#!/bin/sh
# Read the factory Ethernet address from the RedBoot MTD partition through
# Linux's root-only, read-only MTD NVMEM sysfs provider. This script never
# opens /dev/mtd* and has no write path.
export PATH=/bin:/sbin:/usr/bin:/usr/sbin

mtd_class_root=${NSLU2_MTD_CLASS_ROOT:-/sys/class/mtd}
nvmem_root=${NSLU2_NVMEM_ROOT:-/sys/bus/nvmem/devices}
redboot_mtd=

factory_mac_read_fatal() {
  echo "NSLU2_FACTORY_MAC_READ_FATAL: $*" >&2
  exit 1
}

for candidate in "$mtd_class_root"/mtd*; do
  candidate_name="$(cat "$candidate/name" 2>/dev/null)" || continue
  case "$candidate_name" in
    RedBoot)
      case "$redboot_mtd" in
        '') redboot_mtd=${candidate##*/} ;;
        *) factory_mac_read_fatal 'multiple RedBoot MTD partitions found' ;;
      esac
      ;;
  esac
done

case "$redboot_mtd" in
  '') factory_mac_read_fatal 'RedBoot MTD partition not found by sysfs name' ;;
esac

# 0x3ffb0 is relative to the 0x40000-byte RedBoot partition. dd is input-only
# and count=6 is the complete factory Ethernet-address field.
factory_hex="$(
  dd if="$nvmem_root/$redboot_mtd/nvmem" \
    bs=1 skip=$((0x3ffb0)) count=6 2>/dev/null |
  hexdump -v -e '1/1 "%02x"'
)"

case "$factory_hex" in
  ????????????) ;;
  *) factory_mac_read_fatal 'factory field did not yield exactly 6 bytes' ;;
esac
case "$factory_hex" in
  *[!0123456789abcdef]*)
    factory_mac_read_fatal 'factory field was not 12 lowercase hex characters'
    ;;
  000000000000|ffffffffffff)
    factory_mac_read_fatal 'factory field was all-zero or all-ff'
    ;;
esac

first_octet=${factory_hex%??????????}
case $((0x$first_octet & 1)) in
  0) ;;
  *) factory_mac_read_fatal 'factory field was multicast, not unicast' ;;
esac

printf '%s\n' "$factory_hex" | sed 's/../&:/g;s/:$//'
