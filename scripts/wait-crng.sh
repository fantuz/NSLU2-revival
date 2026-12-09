#!/bin/sh
# Gate the boot-local Telnet token on an initialized kernel random pool.
# The default source is read-only procfs. Test-only overrides point at a
# regular file and shorten the polling interval.
export PATH=/bin:/sbin:/usr/bin:/usr/sbin

entropy_file=${NSLU2_ENTROPY_AVAIL:-/proc/sys/kernel/random/entropy_avail}
wait_seconds=${NSLU2_CRNG_WAIT_SECONDS:-5}

while :; do
  entropy=
  IFS= read -r entropy <"$entropy_file" 2>/dev/null || entropy=
  case "$entropy" in
    ''|*[!0123456789]*)
      echo 'NSLU2_NET_CRNG_FATAL: entropy_avail was missing or non-numeric'
      exit 1
      ;;
  esac

  case $((entropy >= 256)) in
    1)
      echo "NSLU2_NET_CRNG_READY: entropy=$entropy"
      exit 0
      ;;
  esac

  echo "NSLU2_NET_CRNG_WAIT: entropy=$entropy"
  sleep "$wait_seconds"
done
