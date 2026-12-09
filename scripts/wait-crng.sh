#!/bin/sh
# Gate the boot-local Telnet token on an initialized kernel random pool.
# The default source is read-only procfs. Test-only overrides point at a
# regular file and shorten the polling interval.
export PATH=/bin:/sbin:/usr/bin:/usr/sbin

entropy_file=${NSLU2_ENTROPY_AVAIL:-/proc/sys/kernel/random/entropy_avail}
wait_seconds=${NSLU2_CRNG_WAIT_SECONDS:-5}

while :; do
  entropy=
  # sysctl/procfs attributes may terminate a short read without a newline.
  # cat reads the whole attribute in one request; command substitution removes
  # its optional trailing newline without treating EOF-after-data as failure.
  entropy="$(cat "$entropy_file" 2>/dev/null)" || entropy=
  case "$entropy" in
    ''|*[!0123456789]*)
      echo 'NSLU2_NET_CRNG_FATAL: entropy_avail was missing or non-numeric'
      exit 1
      ;;
  esac

  normalized_entropy="$(echo "$entropy" | sed 's/^0*//')"
  case "$normalized_entropy" in
    '') normalized_entropy=0 ;;
  esac
  # After leading zeros are removed, these patterns are exactly 0..255.
  # Every other validated decimal string is therefore >= 256.
  case "$normalized_entropy" in
    [0123456789]|[0123456789][0123456789]|[01][0123456789][0123456789]|2[01234][0123456789]|25[012345])
      echo "NSLU2_NET_CRNG_WAIT: entropy=$entropy"
      sleep "$wait_seconds"
      ;;
    *)
      echo "NSLU2_NET_CRNG_READY: entropy=$entropy"
      exit 0
      ;;
  esac
done
