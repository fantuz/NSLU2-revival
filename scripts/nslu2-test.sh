#!/bin/sh
# Manual dispatcher for batched RAM and guarded read-only disk diagnostics.
export PATH=/bin:/sbin:/usr/bin:/usr/sbin
umask 077

ram_log_path="${NSLU2_TEST_RAM_LOG_PATH:-/tmp/nslu2-ram-tests.log}"
ram_attestation_path="${NSLU2_TEST_RAM_ATTESTATION_PATH:-/tmp/nslu2-ram-attestation}"
disk_log_path="${NSLU2_TEST_DISK_LOG_PATH:-/tmp/nslu2-disk-tests.log}"
campaign_summary_path="${NSLU2_TEST_CAMPAIGN_SUMMARY_PATH:-/tmp/nslu2-campaign-summary}"
boot_id_path="${NSLU2_TEST_BOOT_ID_PATH:-/proc/sys/kernel/random/boot_id}"
ram_reuse_boot_id=unavailable
ram_reuse_sha256=unavailable

usage() {
  echo 'usage: nslu2-test ram | disk --confirm-readonly | all --confirm-readonly | campaign --confirm-readonly' >&2
  exit 2
}

boot_id() {
  value="$(cat "$boot_id_path" 2>/dev/null)" || value=unavailable
  case "$value" in '') value=unavailable ;; esac
  echo "$value"
}

attestation_field() {
  attestation_field_name="$1"
  attestation_field_count="$(
    grep -c "^${attestation_field_name}=" "$ram_attestation_path" 2>/dev/null
  )" || attestation_field_count=0
  [ "$attestation_field_count" = 1 ] || return 1
  sed -n "s/^${attestation_field_name}=//p" "$ram_attestation_path"
}

attestation_fail() {
  echo "NSLU2_TEST_FAIL: campaign.ram-attestation reason=$1"
  return 1
}

reuse_ram_attestation() {
  [ -s "$ram_attestation_path" ] ||
    attestation_fail missing-or-empty || return 1
  attested_schema="$(attestation_field schema)" ||
    attestation_fail malformed-schema || return 1
  attested_boot_id="$(attestation_field boot_id)" ||
    attestation_fail malformed-boot-id || return 1
  attested_status="$(attestation_field status)" ||
    attestation_fail malformed-status || return 1
  attested_log_path="$(attestation_field log_path)" ||
    attestation_fail malformed-log-path || return 1
  attested_log_sha256="$(attestation_field log_sha256)" ||
    attestation_fail malformed-log-sha256 || return 1

  [ "$attested_schema" = 1 ] ||
    attestation_fail unsupported-schema || return 1
  [ "$attested_status" = pass ] ||
    attestation_fail ram-status-not-pass || return 1
  [ "$attested_log_path" = "$ram_log_path" ] ||
    attestation_fail unexpected-log-path || return 1
  [ -s "$ram_log_path" ] ||
    attestation_fail ram-log-missing || return 1

  current_boot_id="$(boot_id)"
  [ "$current_boot_id" != unavailable ] ||
    attestation_fail current-boot-id-unavailable || return 1
  [ "$attested_boot_id" = "$current_boot_id" ] ||
    attestation_fail stale-boot-id || return 1

  case "$attested_log_sha256" in
    *[!0-9a-f]*|'') attestation_fail invalid-log-sha256; return 1 ;;
  esac
  [ "${#attested_log_sha256}" -eq 64 ] ||
    attestation_fail invalid-log-sha256 || return 1
  computed_log_sha256="$(sha256sum "$ram_log_path" 2>/dev/null | cut -d ' ' -f 1)" ||
    computed_log_sha256=unavailable
  [ "$computed_log_sha256" = "$attested_log_sha256" ] ||
    attestation_fail log-sha256-mismatch || return 1

  grep -Fxq "NSLU2_TEST_BEGIN: suite=ram version=2 boot_id=$current_boot_id" \
    "$ram_log_path" || attestation_fail ram-begin-marker-missing || return 1
  grep -Eq '^NSLU2_TEST_RESULT: suite=ram status=PASS passed=[0-9]+ failed=0 warned=[0-9]+$' \
    "$ram_log_path" || attestation_fail ram-pass-marker-missing || return 1
  grep -Fxq 'NSLU2_TEST_COMPLETE: suite=ram' "$ram_log_path" ||
    attestation_fail ram-complete-marker-missing || return 1
  if grep -Eq '^NSLU2_TEST_(FAIL|FAILED):' "$ram_log_path"; then
    attestation_fail ram-failure-marker-present
    return 1
  fi

  ram_reuse_boot_id="$current_boot_id"
  ram_reuse_sha256="$computed_log_sha256"
  echo "NSLU2_TEST_REUSE: suite=ram boot_id=$ram_reuse_boot_id log_sha256=$ram_reuse_sha256"
  return 0
}

run_ram() {
  /sbin/nslu2-test-ram
}

run_disk_body() {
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

  disk_ro="$(cat /sys/class/block/sda/ro 2>/dev/null)" || disk_ro=unavailable
  part_ro="$(cat /sys/class/block/sda1/ro 2>/dev/null)" || part_ro=unavailable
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

run_disk() {
  : > "$disk_log_path" || {
    echo "NSLU2_TEST_FAIL: disk.log path=$disk_log_path"
    return 1
  }
  run_disk_body > "$disk_log_path" 2>&1
  disk_run_rc=$?
  cat "$disk_log_path" || return 1
  return "$disk_run_rc"
}

write_campaign_summary() {
  summary_status="$1"
  summary_ram="$2"
  summary_disk="$3"
  summary_failure_stage="$4"
  summary_boot_id="$(boot_id)"
  summary_ram_sha256="$ram_reuse_sha256"
  summary_disk_sha256=unavailable
  if [ -s "$disk_log_path" ]; then
    summary_disk_sha256="$(sha256sum "$disk_log_path" 2>/dev/null | cut -d ' ' -f 1)" ||
      summary_disk_sha256=unavailable
  fi
  summary_factory_mac="$(head -n 1 /tmp/nslu2-factory-mac 2>/dev/null)" ||
    summary_factory_mac=unavailable
  summary_ip="$(head -n 1 /tmp/nslu2-ip 2>/dev/null)" || summary_ip=unavailable
  summary_mtd_promotion="$(
    grep '^NSLU2_MTD_POLICY:' "$ram_log_path" 2>/dev/null |
      tail -n 1 | tr ' ' '\n' |
      sed -n 's/^persistent_image_promotion=//p'
  )" || summary_mtd_promotion=unavailable
  case "$summary_mtd_promotion" in '') summary_mtd_promotion=unavailable ;; esac

  {
    echo 'schema=1'
    echo "boot_id=$summary_boot_id"
    echo "status=$summary_status"
    echo "ram=$summary_ram"
    echo "disk=$summary_disk"
    echo "failure_stage=$summary_failure_stage"
    echo "ram_log_sha256=$summary_ram_sha256"
    echo "disk_log_sha256=$summary_disk_sha256"
    echo "factory_mac=$summary_factory_mac"
    echo "ip=$summary_ip"
    echo "mtd_promotion=$summary_mtd_promotion"
  } > "$campaign_summary_path" || {
    echo "NSLU2_TEST_FAIL: campaign.summary path=$campaign_summary_path"
    return 1
  }
  summary_sha256="$(sha256sum "$campaign_summary_path" 2>/dev/null | cut -d ' ' -f 1)" ||
    summary_sha256=unavailable
  case "$summary_sha256" in
    *[!0-9a-f]*|'') echo 'NSLU2_TEST_FAIL: campaign.summary hash=unavailable'; return 1 ;;
  esac
  [ "${#summary_sha256}" -eq 64 ] || {
    echo 'NSLU2_TEST_FAIL: campaign.summary hash=invalid'
    return 1
  }
  echo "NSLU2_CAMPAIGN_SUMMARY: schema=1 status=$summary_status boot_id=$summary_boot_id ram=$summary_ram disk=$summary_disk failure_stage=$summary_failure_stage summary_sha256=$summary_sha256 path=$campaign_summary_path"
  return 0
}

if [ "${NSLU2_TEST_CAMPAIGN_ATTESTATION_CHECK:-0}" = 1 ]; then
  reuse_ram_attestation
  exit $?
fi

case "$1" in
  ram)
    [ "$#" -eq 1 ] || usage
    run_ram
    ;;
  disk)
    [ "$#" -eq 2 ] && [ "$2" = --confirm-readonly ] || usage
    run_disk
    ;;
  campaign)
    [ "$#" -eq 2 ] && [ "$2" = --confirm-readonly ] || usage
    campaign_boot_id="$(boot_id)"
    echo "NSLU2_TEST_BEGIN: suite=campaign version=1 boot_id=$campaign_boot_id"
    if ! reuse_ram_attestation; then
      echo 'NSLU2_TEST_SKIP: disk reason=ram-attestation-invalid'
      write_campaign_summary FAIL failed skipped ram-attestation || :
      echo 'NSLU2_TEST_RESULT: suite=campaign status=FAIL stage=ram-attestation'
      echo 'NSLU2_TEST_FAILED: suite=campaign'
      exit 1
    fi
    if ! run_disk; then
      write_campaign_summary FAIL reused-pass failed disk || :
      echo 'NSLU2_TEST_RESULT: suite=campaign status=FAIL stage=disk'
      echo 'NSLU2_TEST_FAILED: suite=campaign'
      exit 1
    fi
    if ! write_campaign_summary PASS reused-pass pass none; then
      echo 'NSLU2_TEST_RESULT: suite=campaign status=FAIL stage=summary'
      echo 'NSLU2_TEST_FAILED: suite=campaign'
      exit 1
    fi
    echo 'NSLU2_TEST_RESULT: suite=campaign status=PASS'
    echo 'NSLU2_TEST_COMPLETE: suite=campaign'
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
