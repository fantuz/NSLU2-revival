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

mtd_writeable_state() {
  mtd_flags_input="$1"
  case "$mtd_flags_input" in
    0x*|0X*)
      mtd_flags_digits="${mtd_flags_input#??}"
      case "$mtd_flags_digits" in
        ''|*[!0-9a-fA-F]*) echo invalid; return 1 ;;
      esac
      mtd_flags_input="0x$mtd_flags_digits"
      ;;
    ''|*[!0-9]*) echo invalid; return 1 ;;
  esac
  mtd_flags_value=$((mtd_flags_input + 0))
  if [ $((mtd_flags_value & 1024)) -ne 0 ]; then
    echo yes
  else
    echo no
  fi
}

mtd_policy_promotion_state() {
  mtd_policy_layout_ok="$1"
  mtd_policy_redboot="$2"
  mtd_policy_sysconf="$3"
  mtd_policy_fis="$4"
  if [ "$mtd_policy_layout_ok" = yes ] &&
     [ "$mtd_policy_redboot" = no ] &&
     [ "$mtd_policy_sysconf" = no ] &&
     [ "$mtd_policy_fis" = no ]; then
    echo eligible-for-hardware-gate
  else
    echo blocked
  fi
}

mtd_flags_selftest() {
  [ "$(mtd_writeable_state 0xc00)" = yes ]
  [ "$(mtd_writeable_state 0X400)" = yes ]
  [ "$(mtd_writeable_state 0x800)" = no ]
  [ "$(mtd_writeable_state 2048)" = no ]
  if mtd_writeable_state invalid >/dev/null 2>&1; then
    return 1
  fi
  [ "$(mtd_policy_promotion_state yes no no no)" = eligible-for-hardware-gate ]
  [ "$(mtd_policy_promotion_state no no no no)" = blocked ]
  [ "$(mtd_policy_promotion_state yes no yes no)" = blocked ]
  echo 'NSLU2_MTD_FLAGS_SELFTEST_OK'
}

if [ "${NSLU2_TEST_MTD_FLAGS_SELFTEST:-0}" = 1 ]; then
  mtd_flags_selftest
  exit $?
fi

check_mtd_layout_entry() {
  mtd_index="$1"
  expected_mtd_name="$2"
  expected_mtd_size="$3"
  mtd_base="/sys/class/mtd/mtd$mtd_index"
  observed_mtd_name="$(cat "$mtd_base/name" 2>/dev/null)" || observed_mtd_name=
  observed_mtd_size="$(cat "$mtd_base/size" 2>/dev/null)" || observed_mtd_size=
  observed_mtd_type="$(cat "$mtd_base/type" 2>/dev/null)" || observed_mtd_type=
  observed_mtd_erasesize="$(cat "$mtd_base/erasesize" 2>/dev/null)" || observed_mtd_erasesize=
  if [ "$observed_mtd_name" = "$expected_mtd_name" ] &&
     [ "$observed_mtd_size" = "$expected_mtd_size" ] &&
     [ "$observed_mtd_type" = nor ] &&
     [ "$observed_mtd_erasesize" = 131072 ]; then
    :
  else
    mtd_layout_mismatches=$((mtd_layout_mismatches + 1))
  fi
  info "mtd-layout index=$mtd_index name=${observed_mtd_name:-missing} bytes=${observed_mtd_size:-missing} type=${observed_mtd_type:-missing} erasesize=${observed_mtd_erasesize:-missing}"
}

check_mtd_flags_entry() {
  mtd_flags_index="$1"
  expected_mtd_flags_name="$2"
  mtd_flags_key="$3"
  mtd_flags_base="/sys/class/mtd/mtd$mtd_flags_index"
  observed_mtd_flags_name="$(cat "$mtd_flags_base/name" 2>/dev/null)" || observed_mtd_flags_name=
  observed_mtd_flags="$(cat "$mtd_flags_base/flags" 2>/dev/null)" || observed_mtd_flags=
  observed_mtd_writeable="$(mtd_writeable_state "$observed_mtd_flags")" || observed_mtd_writeable=invalid
  if [ "$observed_mtd_writeable" != invalid ]; then
    mtd_flags_entries=$((mtd_flags_entries + 1))
  fi
  if [ "$observed_mtd_flags_name" != "$expected_mtd_flags_name" ] ||
     [ "$observed_mtd_writeable" = invalid ]; then
    mtd_flags_errors=$((mtd_flags_errors + 1))
  fi
  info "mtd-policy index=$mtd_flags_index name=${observed_mtd_flags_name:-missing} flags=${observed_mtd_flags:-missing} writeable=$observed_mtd_writeable"
  case "$mtd_flags_key" in
    redboot) redboot_writeable="$observed_mtd_writeable" ;;
    sysconf) sysconf_writeable="$observed_mtd_writeable" ;;
    fis) fis_writeable="$observed_mtd_writeable" ;;
  esac
}

boot_id="$(cat /proc/sys/kernel/random/boot_id 2>/dev/null)" || boot_id=
case "$boot_id" in
  '') boot_id=unavailable ;;
esac
echo "NSLU2_TEST_BEGIN: suite=ram version=2 boot_id=$boot_id"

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

service_machine="$(uname -m 2>/dev/null)" || service_machine=
service_elf_ident="$(
  hexdump -n 6 -v -e '6/1 "%02x"' /bin/busybox 2>/dev/null
)" || service_elf_ident=
if [ "$service_machine" = armv5teb ] &&
   [ "$service_elf_ident" = 7f454c460102 ]; then
  pass_check 'service-abi machine=armv5teb elf_class=32 elf_data=msb'
  echo 'NSLU2_SERVICE_PLATFORM: os=linux machine=armv5teb elf=32 endian=big'
else
  fail_check "service-abi machine=${service_machine:-missing} elf_ident=${service_elf_ident:-missing} expected=armv5teb:7f454c460102"
fi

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

button_backend=unavailable
case "$button_pid" in
  ''|*[!0-9]*) ;;
  *)
    for button_fd in /proc/"$button_pid"/fd/*; do
      [ -e "$button_fd" ] || continue
      button_target="$(readlink "$button_fd" 2>/dev/null)" || button_target=
      case "$button_target" in
        /dev/input/event*) button_backend=evdev ;;
        */gpio5/value) button_backend=gpio-sysfs ;;
      esac
    done
    ;;
esac
case "$button_backend" in
  evdev)
    pass_check 'button-backend value=evdev'
    ;;
  gpio-sysfs)
    button_direction="$(cat /sys/class/gpio/gpio5/direction 2>/dev/null)" || button_direction=
    button_value="$(cat /sys/class/gpio/gpio5/value 2>/dev/null)" || button_value=
    if [ "$button_direction" = in ] &&
       [ -r /sys/class/gpio/gpio5/value ]; then
      pass_check "button-backend value=gpio-sysfs direction=in"
      if [ "$button_value" = 1 ]; then
        warn_check 'button-level value=1 rear-power-button-may-be-held'
      fi
    else
      fail_check "button-backend value=gpio-sysfs direction=${button_direction:-missing}"
    fi
    ;;
  *) fail_check "button-backend value=$button_backend" ;;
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

if [ -n "$active_ip" ] &&
   netstat -ltn 2>/dev/null | grep -F "$active_ip:2323" | grep -q LISTEN; then
  pass_check "telnet-listener-socket address=$active_ip port=2323"
else
  fail_check "telnet-listener-socket address=${active_ip:-missing} port=2323"
fi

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

  service_reserve_kib=8192
  service_candidate_kib=$((mem_available - service_reserve_kib))
  [ "$service_candidate_kib" -ge 0 ] || service_candidate_kib=0
  info "service-memory available_kib=$mem_available reserve_kib=$service_reserve_kib candidate_kib=$service_candidate_kib"
  if [ "$mem_available" -lt 12288 ]; then
    warn_check "service-memory-headroom state=insufficient available_kib=$mem_available threshold_kib=12288"
  elif [ "$mem_available" -lt 16384 ]; then
    warn_check "service-memory-headroom state=constrained available_kib=$mem_available threshold_kib=16384"
  else
    info "service-memory-headroom state=ready available_kib=$mem_available threshold_kib=16384"
  fi
else
  fail_check "memory-accounting total_kib=${mem_total:-missing} available_kib=${mem_available:-missing}"
fi

epoch="$(date +%s 2>/dev/null)" || epoch=
case "$epoch" in
  ''|*[!0-9]*) warn_check "service-tls-clock epoch=${epoch:-missing}" ;;
  *)
    if [ "$epoch" -ge 1704067200 ]; then
      info "service-tls-clock state=ready epoch=$epoch"
    else
      warn_check "service-tls-clock state=too-old epoch=$epoch minimum=1704067200"
    fi
    ;;
esac

entropy_available="$(cat /proc/sys/kernel/random/entropy_avail 2>/dev/null)" || entropy_available=unavailable
random_state=missing
[ -c /dev/random ] && [ -c /dev/urandom ] && random_state=ready
hwrng_state=absent
[ -c /dev/hwrng ] && hwrng_state=present
if [ "$random_state" = ready ]; then
  info "service-entropy random_nodes=ready entropy_avail=$entropy_available hwrng=$hwrng_state"
else
  warn_check "service-entropy random_nodes=$random_state entropy_avail=$entropy_available hwrng=$hwrng_state"
fi

fd_limit="$(ulimit -n 2>/dev/null)" || fd_limit=unavailable
pid_limit="$(cat /proc/sys/kernel/pid_max 2>/dev/null)" || pid_limit=unavailable
thread_limit="$(cat /proc/sys/kernel/threads-max 2>/dev/null)" || thread_limit=unavailable
swap_total="$(grep '^SwapTotal:' /proc/meminfo 2>/dev/null | head -n 1 | tr -s ' ' | cut -d ' ' -f 2)" || swap_total=unavailable
info "service-limits open_files=$fd_limit pid_max=$pid_limit threads_max=$thread_limit swap_total_kib=$swap_total"

if ip route 2>/dev/null | grep -q '^default '; then
  info 'default-route=present'
else
  warn_check 'default-route=absent static-fallback-may-be-intentional'
fi

dhcp_dns="$(head -n 1 /tmp/nslu2-dhcp-dns 2>/dev/null)" || dhcp_dns=
if [ -n "$dhcp_dns" ]; then
  info "service-dhcp-dns servers=$dhcp_dns"
else
  warn_check 'service-dhcp-dns servers=missing'
fi

eth0_driver="$(readlink /sys/class/net/eth0/device/driver 2>/dev/null)" || eth0_driver=
case "$eth0_driver" in
  */ixp4xx_eth) pass_check 'eth0-driver value=ixp4xx_eth' ;;
  *) fail_check "eth0-driver observed=${eth0_driver:-missing}" ;;
esac

rx_errors="$(cat /sys/class/net/eth0/statistics/rx_errors 2>/dev/null)" || rx_errors=unavailable
tx_errors="$(cat /sys/class/net/eth0/statistics/tx_errors 2>/dev/null)" || tx_errors=unavailable
rx_dropped="$(cat /sys/class/net/eth0/statistics/rx_dropped 2>/dev/null)" || rx_dropped=unavailable
tx_dropped="$(cat /sys/class/net/eth0/statistics/tx_dropped 2>/dev/null)" || tx_dropped=unavailable
info "service-network-counters rx_errors=$rx_errors tx_errors=$tx_errors rx_dropped=$rx_dropped tx_dropped=$tx_dropped"

loopback_type="$(cat /sys/class/net/lo/type 2>/dev/null)" || loopback_type=
if [ "$loopback_type" = 772 ]; then
  pass_check 'loopback-device type=772'
else
  fail_check "loopback-device expected_type=772 observed=${loopback_type:-missing}"
fi
if ip address show dev lo 2>/dev/null | grep -Fq 'inet 127.0.0.1/8' &&
   ping -c 1 -W 1 127.0.0.1 >/dev/null 2>&1; then
  pass_check 'loopback-ipv4 address=127.0.0.1/8 ping=ok'
else
  fail_check 'loopback-ipv4 expected=127.0.0.1/8 ping=ok'
fi

usb_roots=0
for usb_root in /sys/bus/usb/devices/usb*; do
  [ -e "$usb_root" ] || continue
  usb_roots=$((usb_roots + 1))
done
if [ "$usb_roots" = 3 ]; then
  pass_check 'usb-root-hubs count=3'
else
  fail_check "usb-root-hubs expected=3 observed=$usb_roots"
fi

gpio_base="$(cat /sys/class/gpio/gpiochip0/base 2>/dev/null)" || gpio_base=
gpio_count="$(cat /sys/class/gpio/gpiochip0/ngpio 2>/dev/null)" || gpio_count=
if [ "$gpio_base" = 0 ] && [ "$gpio_count" = 16 ]; then
  pass_check 'gpio-controller base=0 ngpio=16'
else
  fail_check "gpio-controller expected_base=0 expected_ngpio=16 observed_base=${gpio_base:-missing} observed_ngpio=${gpio_count:-missing}"
fi

poweroff_driver="$(readlink /sys/bus/platform/devices/gpio-poweroff/driver 2>/dev/null)" || poweroff_driver=
case "$poweroff_driver" in
  */poweroff-gpio) pass_check 'gpio-poweroff-driver value=poweroff-gpio' ;;
  *) fail_check "gpio-poweroff-driver observed=${poweroff_driver:-missing}" ;;
esac

pci_usb_mismatches=0
for pci_spec in \
  '0000:00:01.0 0x1033 0x0035 0x0c0310 ohci-pci' \
  '0000:00:01.1 0x1033 0x0035 0x0c0310 ohci-pci' \
  '0000:00:01.2 0x1033 0x00e0 0x0c0320 ehci-pci'; do
  set -- $pci_spec
  pci_path="/sys/bus/pci/devices/$1"
  pci_vendor="$(cat "$pci_path/vendor" 2>/dev/null)" || pci_vendor=
  pci_device="$(cat "$pci_path/device" 2>/dev/null)" || pci_device=
  pci_class="$(cat "$pci_path/class" 2>/dev/null)" || pci_class=
  pci_driver="$(readlink "$pci_path/driver" 2>/dev/null)" || pci_driver=
  if [ "$pci_vendor" != "$2" ] || [ "$pci_device" != "$3" ] ||
     [ "$pci_class" != "$4" ]; then
    pci_usb_mismatches=$((pci_usb_mismatches + 1))
  fi
  case "$pci_driver" in
    */"$5") ;;
    *) pci_usb_mismatches=$((pci_usb_mismatches + 1)) ;;
  esac
done
if [ "$pci_usb_mismatches" = 0 ]; then
  pass_check 'pci-usb-controllers ohci=2 ehci=1'
else
  fail_check "pci-usb-controllers mismatches=$pci_usb_mismatches"
fi

led_mismatches=0
for led_name in \
  nslu2:red:status \
  nslu2:green:ready \
  nslu2:green:disk-1 \
  nslu2:green:disk-2; do
  led_max="$(cat "/sys/class/leds/$led_name/max_brightness" 2>/dev/null)" || led_max=
  if [ ! -d "/sys/class/leds/$led_name" ] || [ "$led_max" != 1 ]; then
    led_mismatches=$((led_mismatches + 1))
  fi
done
if [ "$led_mismatches" = 0 ]; then
  pass_check 'leds-gpio expected=4 observed=4 max_brightness=1'
else
  fail_check "leds-gpio expected=4 mismatches=$led_mismatches"
fi

status_trigger="$(cat /sys/class/leds/nslu2:red:status/trigger 2>/dev/null)" || status_trigger=
case "$status_trigger" in
  *'[heartbeat]'*) pass_check 'led-status-trigger value=heartbeat' ;;
  *) warn_check "led-status-trigger observed=${status_trigger:-missing}" ;;
esac

sysconf_name="$(cat /sys/class/mtd/mtd1/name 2>/dev/null)" || sysconf_name=
sysconf_size="$(cat /sys/class/mtd/mtd1/size 2>/dev/null)" || sysconf_size=
sysconf_type="$(cat /sys/class/mtd/mtd1/type 2>/dev/null)" || sysconf_type=
sysconf_erasesize="$(cat /sys/class/mtd/mtd1/erasesize 2>/dev/null)" || sysconf_erasesize=
sysconf_nvmem_size="$(stat -c '%s' /sys/bus/nvmem/devices/mtd1/nvmem 2>/dev/null)" || sysconf_nvmem_size=
if [ "$sysconf_name" = SysConf ] && [ "$sysconf_size" = 131072 ] &&
   [ "$sysconf_type" = nor ] && [ "$sysconf_erasesize" = 131072 ] &&
   [ -r /sys/bus/nvmem/devices/mtd1/nvmem ] &&
   [ "$sysconf_nvmem_size" = 131072 ]; then
  pass_check 'mtd-sysconf-nvmem name=SysConf bytes=131072 type=nor erasesize=131072'
else
  fail_check "mtd-sysconf-nvmem name=${sysconf_name:-missing} mtd_bytes=${sysconf_size:-missing} type=${sysconf_type:-missing} erasesize=${sysconf_erasesize:-missing} nvmem_bytes=${sysconf_nvmem_size:-missing}"
fi

mtd_count=0
for mtd_path in /sys/class/mtd/mtd[0-9]*; do
  [ -e "$mtd_path" ] || continue
  case "$mtd_path" in *ro) continue ;; esac
  mtd_count=$((mtd_count + 1))
done
mtd_layout_mismatches=0
check_mtd_layout_entry 0 'RedBoot' 262144
check_mtd_layout_entry 1 'SysConf' 131072
check_mtd_layout_entry 2 'Loader' 131072
check_mtd_layout_entry 3 'Kernel' 1441792
check_mtd_layout_entry 4 'Ramdisk' 6291456
check_mtd_layout_entry 5 'FIS directory' 131072
if [ "$mtd_count" = 6 ] && [ "$mtd_layout_mismatches" = 0 ]; then
  pass_check 'mtd-layout entries=6 bytes=8388608'
else
  warn_check "mtd-layout expected_entries=6 observed_entries=$mtd_count mismatches=$mtd_layout_mismatches historical-fis-layout-may-differ"
fi

mtd_flags_entries=0
mtd_flags_errors=0
redboot_writeable=unknown
sysconf_writeable=unknown
fis_writeable=unknown
check_mtd_flags_entry 0 'RedBoot' redboot
check_mtd_flags_entry 1 'SysConf' sysconf
check_mtd_flags_entry 2 'Loader' other
check_mtd_flags_entry 3 'Kernel' other
check_mtd_flags_entry 4 'Ramdisk' other
check_mtd_flags_entry 5 'FIS directory' fis
if [ "$mtd_flags_entries" = 6 ] && [ "$mtd_flags_errors" = 0 ]; then
  pass_check 'mtd-flags-readable entries=6 mask=0x400'
else
  fail_check "mtd-flags-readable expected_entries=6 observed_entries=$mtd_flags_entries errors=$mtd_flags_errors mask=0x400"
fi
mtd_policy_layout_valid=no
if [ "$mtd_count" = 6 ] && [ "$mtd_layout_mismatches" = 0 ] &&
   [ "$mtd_flags_entries" = 6 ] && [ "$mtd_flags_errors" = 0 ]; then
  mtd_policy_layout_valid=yes
fi
if [ "$mtd_policy_layout_valid" = yes ] &&
   [ "$redboot_writeable" = no ] && [ "$fis_writeable" = no ]; then
  pass_check 'mtd-redboot-fis-policy redboot=readonly fis_directory=readonly'
else
  warn_check "mtd-redboot-fis-policy layout_valid=$mtd_policy_layout_valid redboot_writeable=$redboot_writeable fis_directory_writeable=$fis_writeable scope=running-kernel future-usb-root-qualified=no"
fi
if [ "$mtd_policy_layout_valid" = yes ] && [ "$sysconf_writeable" = no ]; then
  pass_check 'mtd-sysconf-policy writeable=no persistent-image-promotion=eligible-for-hardware-gate'
else
  warn_check "mtd-sysconf-policy layout_valid=$mtd_policy_layout_valid writeable=$sysconf_writeable persistent-image-promotion=blocked"
fi
mtd_promotion="$(mtd_policy_promotion_state "$mtd_policy_layout_valid" \
  "$redboot_writeable" "$sysconf_writeable" "$fis_writeable")"
echo "NSLU2_MTD_POLICY: scope=running-kernel kernel=$(uname -r 2>/dev/null) layout_valid=$mtd_policy_layout_valid redboot_writeable=$redboot_writeable sysconf_writeable=$sysconf_writeable fis_directory_writeable=$fis_writeable persistent_image_promotion=$mtd_promotion"

nvmem_mismatches=0
for mtd_index in 0 1 2 3 4 5; do
  mtd_size="$(cat "/sys/class/mtd/mtd$mtd_index/size" 2>/dev/null)" || mtd_size=
  nvmem_size="$(stat -c '%s' "/sys/bus/nvmem/devices/mtd$mtd_index/nvmem" 2>/dev/null)" || nvmem_size=
  [ -r "/sys/bus/nvmem/devices/mtd$mtd_index/nvmem" ] ||
    nvmem_mismatches=$((nvmem_mismatches + 1))
  [ -n "$mtd_size" ] && [ "$mtd_size" = "$nvmem_size" ] ||
    nvmem_mismatches=$((nvmem_mismatches + 1))
done
if [ "$nvmem_mismatches" = 0 ]; then
  pass_check 'nvmem-layout entries=6'
else
  warn_check "nvmem-layout mismatches=$nvmem_mismatches"
fi

rtc_client="$(cat /sys/bus/i2c/devices/0-006f/name 2>/dev/null)" || rtc_client=
case "$rtc_client" in
  *x1205*) pass_check "rtc-i2c-client name=$rtc_client" ;;
  *) warn_check "rtc-i2c-client observed=${rtc_client:-missing}" ;;
esac
rtc_name="$(cat /sys/class/rtc/rtc0/name 2>/dev/null)" || rtc_name=
case "$rtc_name" in
  *x1205*) pass_check "rtc-x1205 name=$rtc_name" ;;
  *) warn_check "rtc-x1205 observed=${rtc_name:-missing} module-may-be-absent" ;;
esac

info "hostname=$(hostname 2>/dev/null)"
info "kernel=$(uname -a 2>/dev/null)"
info "cmdline=$(cat /proc/cmdline 2>/dev/null)"
info "date=$(date 2>/dev/null)"
echo 'NSLU2_TEST_SECTION: ram.service-readiness'
grep -E '^(MemAvailable|Cached|Slab|SReclaimable|SUnreclaim|KernelStack|PageTables|SwapTotal|SwapFree):' /proc/meminfo 2>/dev/null || :
info "service-platform machine=${service_machine:-missing} elf_ident=${service_elf_ident:-missing}"
info "service-clock epoch=${epoch:-missing}"
info "service-entropy entropy_avail=$entropy_available random_nodes=$random_state hwrng=$hwrng_state"
info "service-dns servers=${dhcp_dns:-missing}"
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
echo 'NSLU2_TEST_SECTION: ram.platform-power'
ls -l /sys/bus/platform/devices/gpio-poweroff/driver 2>/dev/null || :
echo 'NSLU2_TEST_SECTION: ram.button'
ls -l /proc/"$button_pid"/fd 2>/dev/null || :
echo 'NSLU2_TEST_SECTION: ram.pci'
for pci_path in /sys/bus/pci/devices/*; do
  [ -e "$pci_path" ] || continue
  pci_driver="$(readlink "$pci_path/driver" 2>/dev/null)" || pci_driver=unbound
  info "pci path=$pci_path vendor=$(cat "$pci_path/vendor" 2>/dev/null) device=$(cat "$pci_path/device" 2>/dev/null) class=$(cat "$pci_path/class" 2>/dev/null) driver=$pci_driver"
done
echo 'NSLU2_TEST_SECTION: ram.usb'
lsusb 2>/dev/null || :
echo 'NSLU2_TEST_SECTION: ram.leds'
for led_path in /sys/class/leds/*; do
  [ -d "$led_path" ] || continue
  info "led path=$led_path brightness=$(cat "$led_path/brightness" 2>/dev/null) max=$(cat "$led_path/max_brightness" 2>/dev/null) trigger=$(cat "$led_path/trigger" 2>/dev/null)"
done
echo 'NSLU2_TEST_SECTION: ram.rtc'
info "rtc-client=$(cat /sys/bus/i2c/devices/0-006f/name 2>/dev/null)"
info "rtc-driver=$(cat /sys/class/rtc/rtc0/name 2>/dev/null)"
echo 'NSLU2_TEST_SECTION: ram.mtd-metadata'
for mtd_path in /sys/class/mtd/mtd[0-9]*; do
  [ -e "$mtd_path" ] || continue
  case "$mtd_path" in *ro) continue ;; esac
  mtd_name="$(cat "$mtd_path/name" 2>/dev/null)" || mtd_name=unknown
  mtd_size="$(cat "$mtd_path/size" 2>/dev/null)" || mtd_size=unknown
  info "mtd-metadata path=$mtd_path name=$mtd_name bytes=$mtd_size"
done
echo 'NSLU2_TEST_SECTION: ram.mtd-policy'
for mtd_path in /sys/class/mtd/mtd[0-9]*; do
  [ -e "$mtd_path" ] || continue
  case "$mtd_path" in *ro) continue ;; esac
  mtd_name="$(cat "$mtd_path/name" 2>/dev/null)" || mtd_name=unknown
  mtd_flags="$(cat "$mtd_path/flags" 2>/dev/null)" || mtd_flags=unknown
  mtd_writeable="$(mtd_writeable_state "$mtd_flags")" || mtd_writeable=invalid
  info "mtd-policy-evidence path=$mtd_path name=$mtd_name flags=$mtd_flags writeable=$mtd_writeable"
done
echo 'NSLU2_TEST_SECTION: ram.nvmem-metadata'
for nvmem_path in /sys/bus/nvmem/devices/*; do
  [ -e "$nvmem_path" ] || continue
  info "nvmem-metadata path=$nvmem_path"
done

if [ "$failed" -eq 0 ]; then
  echo "NSLU2_TEST_RESULT: suite=ram status=PASS passed=$passed failed=$failed warned=$warned"
  echo 'NSLU2_TEST_COMPLETE: suite=ram'
  exit 0
fi

echo "NSLU2_TEST_RESULT: suite=ram status=FAIL passed=$passed failed=$failed warned=$warned"
echo 'NSLU2_TEST_FAILED: suite=ram'
exit 1
