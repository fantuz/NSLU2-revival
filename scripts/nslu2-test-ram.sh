#!/bin/sh
# Passive, batched NSLU2 RAM/platform/network diagnostics.
# This helper deliberately contains no disk, filesystem, or flash operations.
export PATH=/bin:/sbin:/usr/bin:/usr/sbin

passed=0
failed=0
warned=0

pass_check() {
  passed=$((passed + 1))
  echo "NSLU2_TEST_PASS: ram.$*"
}

fail_check() {
  failed=$((failed + 1))
  echo "NSLU2_TEST_FAIL: ram.$*"
}

warn_check() {
  warned=$((warned + 1))
  echo "NSLU2_TEST_WARN: ram.$*"
}

info() {
  echo "NSLU2_TEST_INFO: ram.$*"
}

boot_id="$(cat /proc/sys/kernel/random/boot_id 2>/dev/null)" || boot_id=
case "$boot_id" in
  '') boot_id=unavailable ;;
esac
echo "NSLU2_TEST_BEGIN: suite=ram version=1 boot_id=$boot_id"

if grep -Eq '^[^ ]+ /proc proc ' /proc/mounts 2>/dev/null; then
  pass_check 'proc-mounted'
else
  fail_check 'proc-mounted expected=proc:/proc'
fi
if grep -Eq '^[^ ]+ /sys sysfs ' /proc/mounts 2>/dev/null; then
  pass_check 'sysfs-mounted'
else
  fail_check 'sysfs-mounted expected=sysfs:/sys'
fi
if grep -Eq '^[^ ]+ /dev/pts devpts ' /proc/mounts 2>/dev/null; then
  pass_check 'devpts-mounted'
else
  fail_check 'devpts-mounted expected=devpts:/dev/pts'
fi

if [ -c /dev/console ]; then
  pass_check 'console-node'
else
  fail_check 'console-node expected=character-device'
fi
if [ -c /dev/null ]; then
  pass_check 'null-node'
else
  fail_check 'null-node expected=character-device'
fi
if [ -c /dev/pts/ptmx ] && [ -L /dev/ptmx ]; then
  pass_check 'ptmx-node-and-link'
else
  fail_check 'ptmx-node-and-link expected=devpts-ptmx-plus-symlink'
fi

model="$(tr -d '\000' </proc/device-tree/model 2>/dev/null)" || model=
case "$model" in
  *'Linksys NSLU2'*) pass_check "device-tree-model value=$model" ;;
  *) fail_check "device-tree-model observed=${model:-missing}" ;;
esac

if [ -s /lib/firmware/NPE-B ]; then
  firmware_size="$(stat -c '%s' /lib/firmware/NPE-B 2>/dev/null)" || firmware_size=unknown
  pass_check "npe-firmware bytes=$firmware_size"
else
  fail_check 'npe-firmware expected=nonempty-/lib/firmware/NPE-B'
fi

if [ -d /sys/class/net/eth0 ]; then
  pass_check 'eth0-present'
else
  fail_check 'eth0-present expected=/sys/class/net/eth0'
fi

expected_mac="$(head -n 1 /tmp/nslu2-factory-mac 2>/dev/null)" || expected_mac=
observed_mac="$(cat /sys/class/net/eth0/address 2>/dev/null)" || observed_mac=
if [ -n "$expected_mac" ] && [ "$observed_mac" = "$expected_mac" ]; then
  pass_check "factory-mac expected=$expected_mac observed=$observed_mac"
else
  fail_check "factory-mac expected=${expected_mac:-missing} observed=${observed_mac:-missing}"
fi

carrier="$(cat /sys/class/net/eth0/carrier 2>/dev/null)" || carrier=
if [ "$carrier" = 1 ]; then
  pass_check 'eth0-carrier value=1'
else
  fail_check "eth0-carrier expected=1 observed=${carrier:-missing}"
fi
operstate="$(cat /sys/class/net/eth0/operstate 2>/dev/null)" || operstate=
if [ "$operstate" = up ]; then
  pass_check 'eth0-operstate value=up'
else
  fail_check "eth0-operstate expected=up observed=${operstate:-missing}"
fi

active_ip="$(head -n 1 /tmp/nslu2-ip 2>/dev/null)" || active_ip=
if [ -n "$active_ip" ] &&
   ip address show dev eth0 2>/dev/null | grep -Fq "inet $active_ip/"; then
  pass_check "eth0-ipv4 value=$active_ip"
else
  fail_check "eth0-ipv4 expected=${active_ip:-missing}"
fi

button_pid="$(head -n 1 /tmp/nslu2-button.pid 2>/dev/null)" || button_pid=
case "$button_pid" in
  ''|*[!0-9]*) fail_check "button-listener-pid observed=${button_pid:-missing}" ;;
  *)
    if kill -0 "$button_pid" 2>/dev/null; then
      pass_check "button-listener-alive pid=$button_pid"
    else
      fail_check "button-listener-alive pid=$button_pid"
    fi
    ;;
esac

telnet_pid="$(head -n 1 /tmp/nslu2-telnet.pid 2>/dev/null)" || telnet_pid=
case "$telnet_pid" in
  ''|*[!0-9]*) fail_check "telnet-listener-pid observed=${telnet_pid:-missing}" ;;
  *)
    if kill -0 "$telnet_pid" 2>/dev/null; then
      pass_check "telnet-listener-alive pid=$telnet_pid"
    else
      fail_check "telnet-listener-alive pid=$telnet_pid"
    fi
    ;;
esac

if [ "$boot_id" != unavailable ]; then
  pass_check "crng-boot-id value=$boot_id"
else
  fail_check 'crng-boot-id expected=readable'
fi

mem_total="$(grep '^MemTotal:' /proc/meminfo 2>/dev/null | head -n 1 | tr -s ' ' | cut -d ' ' -f 2)" || mem_total=
mem_available="$(grep '^MemAvailable:' /proc/meminfo 2>/dev/null | head -n 1 | tr -s ' ' | cut -d ' ' -f 2)" || mem_available=
memory_valid=1
case "$mem_total" in ''|*[!0-9]*) memory_valid=0 ;; esac
case "$mem_available" in ''|*[!0-9]*) memory_valid=0 ;; esac
if [ "$memory_valid" = 1 ]; then
  pass_check "memory-accounting total_kib=$mem_total available_kib=$mem_available"
  if [ "$mem_total" -lt 20000 ]; then
    warn_check "memory-total-low total_kib=$mem_total threshold_kib=20000"
  fi
else
  fail_check "memory-accounting total_kib=${mem_total:-missing} available_kib=${mem_available:-missing}"
fi

if ip route 2>/dev/null | grep -q '^default '; then
  info 'default-route=present'
else
  warn_check 'default-route=absent static-fallback-may-be-intentional'
fi

usb_roots=0
for usb_root in /sys/bus/usb/devices/usb*; do
  [ -e "$usb_root" ] || continue
  usb_roots=$((usb_roots + 1))
done
if [ "$usb_roots" -gt 0 ]; then
  pass_check "usb-root-hubs count=$usb_roots"
else
  fail_check 'usb-root-hubs count=0'
fi

if [ -e /dev/rtc0 ]; then
  info 'rtc0=present'
else
  warn_check 'rtc0=absent'
fi

info "hostname=$(hostname 2>/dev/null)"
info "kernel=$(uname -a 2>/dev/null)"
info "cmdline=$(cat /proc/cmdline 2>/dev/null)"
info "date=$(date 2>/dev/null)"
echo 'NSLU2_TEST_SECTION: ram.free'
free
echo 'NSLU2_TEST_SECTION: ram.uptime'
uptime
echo 'NSLU2_TEST_SECTION: ram.processes'
ps
echo 'NSLU2_TEST_SECTION: ram.ip-address'
ip address show dev eth0 2>/dev/null || :
echo 'NSLU2_TEST_SECTION: ram.ip-route'
ip route 2>/dev/null || :
echo 'NSLU2_TEST_SECTION: ram.ip-neigh'
ip neigh show 2>/dev/null || :
echo 'NSLU2_TEST_SECTION: ram.listeners'
netstat -ltn 2>/dev/null || :
echo 'NSLU2_TEST_SECTION: ram.usb'
lsusb 2>/dev/null || :
echo 'NSLU2_TEST_SECTION: ram.mtd-metadata'
for mtd_path in /sys/class/mtd/mtd[0-9]*; do
  [ -e "$mtd_path" ] || continue
  case "$mtd_path" in *ro) continue ;; esac
  mtd_name="$(cat "$mtd_path/name" 2>/dev/null)" || mtd_name=unknown
  mtd_size="$(cat "$mtd_path/size" 2>/dev/null)" || mtd_size=unknown
  info "mtd-metadata path=$mtd_path name=$mtd_name bytes=$mtd_size"
done

if [ "$failed" -eq 0 ]; then
  echo "NSLU2_TEST_RESULT: suite=ram status=PASS passed=$passed failed=$failed warned=$warned"
  echo 'NSLU2_TEST_COMPLETE: suite=ram'
  exit 0
fi

echo "NSLU2_TEST_RESULT: suite=ram status=FAIL passed=$passed failed=$failed warned=$warned"
echo 'NSLU2_TEST_FAILED: suite=ram'
exit 1
