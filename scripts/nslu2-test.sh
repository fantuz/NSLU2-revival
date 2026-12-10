#!/bin/sh
# Manual dispatcher for batched RAM and guarded read-only disk diagnostics.
export PATH=/bin:/sbin:/usr/bin:/usr/sbin

usage() {
  echo 'usage: nslu2-test ram | disk --confirm-readonly | all --confirm-readonly' >&2
  exit 2
}

boot_id() {
  value="$(cat /proc/sys/kernel/random/boot_id 2>/dev/null)" || value=unavailable
  case "$value" in '') value=unavailable ;; esac
  echo "$value"
}

run_ram() {
  /sbin/nslu2-test-ram
}

run_disk() {
  disk_boot_id="$(boot_id)"
  echo "NSLU2_TEST_BEGIN: suite=disk version=1 boot_id=$disk_boot_id"

  helper_rc=0
  /sbin/inspect-usb-readonly || helper_rc=$?
  disk_failed=0
  if [ "$helper_rc" -ne 0 ]; then
    echo "NSLU2_TEST_FAIL: disk.guarded-helper rc=$helper_rc"
    disk_failed=$((disk_failed + 1))
  else
    echo 'NSLU2_TEST_PASS: disk.guarded-helper'
  fi

  disk_ro="$(blockdev --getro /dev/sda 2>/dev/null)" || disk_ro=unavailable
  part_ro="$(blockdev --getro /dev/sda1 2>/dev/null)" || part_ro=unavailable
  if [ "$disk_ro" = 1 ] && [ "$part_ro" = 1 ]; then
    echo 'NSLU2_TEST_PASS: disk.block-readonly disk=1 partition=1'
  else
    echo "NSLU2_TEST_FAIL: disk.block-readonly disk=$disk_ro partition=$part_ro"
    disk_failed=$((disk_failed + 1))
  fi

  if grep -q ' /mnt/usb ' /proc/mounts; then
    echo 'NSLU2_TEST_FAIL: disk.clean-unmount observed=/mnt/usb-mounted'
    disk_failed=$((disk_failed + 1))
  else
    echo 'NSLU2_TEST_PASS: disk.clean-unmount'
  fi

  if [ "$disk_failed" -eq 0 ]; then
    echo 'NSLU2_TEST_RESULT: suite=disk status=PASS failed=0'
    echo 'NSLU2_TEST_COMPLETE: suite=disk'
    return 0
  fi
  echo "NSLU2_TEST_RESULT: suite=disk status=FAIL failed=$disk_failed"
  echo 'NSLU2_TEST_FAILED: suite=disk'
  return 1
}

case "$1" in
  ram)
    [ "$#" -eq 1 ] || usage
    run_ram
    ;;
  disk)
    [ "$#" -eq 2 ] && [ "$2" = --confirm-readonly ] || usage
    run_disk
    ;;
  all)
    [ "$#" -eq 2 ] && [ "$2" = --confirm-readonly ] || usage
    all_boot_id="$(boot_id)"
    echo "NSLU2_TEST_BEGIN: suite=all version=1 boot_id=$all_boot_id"
    if ! run_ram; then
      echo 'NSLU2_TEST_SKIP: disk reason=ram-suite-failed'
      echo 'NSLU2_TEST_RESULT: suite=all status=FAIL stage=ram'
      echo 'NSLU2_TEST_FAILED: suite=all'
      exit 1
    fi
    if ! run_disk; then
      echo 'NSLU2_TEST_RESULT: suite=all status=FAIL stage=disk'
      echo 'NSLU2_TEST_FAILED: suite=all'
      exit 1
    fi
    echo 'NSLU2_TEST_RESULT: suite=all status=PASS'
    echo 'NSLU2_TEST_COMPLETE: suite=all'
    ;;
  *) usage ;;
esac
