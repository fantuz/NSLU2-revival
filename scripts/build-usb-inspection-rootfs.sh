#!/usr/bin/env bash
set -euo pipefail

# RAM-only NSLU2 read-only USB inspection image. This preserves the accepted
# factory-MAC/DHCP/CRNG/token-gated network path and adds only the static block
# nodes and tools required to identify, mount ro,noload, inspect, and unmount
# the expendable ext4 key. It contains no flash or filesystem write workflow.

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
out="$repo_root/out/usb-inspection-rootfs"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir -p "$out"

toolchain_file=openwrt-toolchain-25.12.5-ixp4xx-generic_gcc-14.3.0_musl.Linux-x86_64.tar.zst
toolchain_sha=12e7da4cebbb2f14bde1ad57575ba5388c5b53d16bb4efc7fb4cfd91176d49e6
busybox_file=busybox-1.37.0.tar.bz2
busybox_sha=3311dff32e746499f4df0d5df04d7eb396382d7e108bb9250e7b519b837043a4

# The primary CDN has produced truncated connections on hosted runners. Resume
# the same checksum-pinned archive across OpenWrt's archive and mirror hosts.
toolchain_ok=0
for base in \
  https://archive.openwrt.org/releases/25.12.5/targets/ixp4xx/generic \
  https://openwrt.mirror.garr.it/mirrors/openwrt/releases/25.12.5/targets/ixp4xx/generic \
  https://mirror.sjtu.edu.cn/openwrt/releases/25.12.5/targets/ixp4xx/generic \
  https://downloads.openwrt.org/releases/25.12.5/targets/ixp4xx/generic; do
  toolchain_url="$base/$toolchain_file"
  if wget --https-only --tries=3 --timeout=30 --continue --progress=dot:giga \
      --output-document="$work/$toolchain_file" "$toolchain_url"; then
    if printf '%s  %s\n' "$toolchain_sha" "$work/$toolchain_file" | sha256sum -c -; then
      toolchain_ok=1
      break
    fi
    rm -f "$work/$toolchain_file"
  fi
done
test "$toolchain_ok" -eq 1

busybox_url=https://sources.cdn.openwrt.org/busybox-1.37.0.tar.bz2
curl --http1.1 --fail --location --retry 5 --retry-all-errors --silent --show-error \
  --output "$work/$busybox_file" "$busybox_url"
printf '%s  %s\n' "$busybox_sha" "$work/$busybox_file" | sha256sum -c -

mkdir -p "$work/toolchain"
tar --zstd -xf "$work/$toolchain_file" -C "$work/toolchain"
compiler="$(find "$work/toolchain" -path '*/bin/armeb-openwrt-linux-muslgnueabi-gcc' -print -quit)"
test -n "$compiler" && test -x "$compiler"
prefix="${compiler%gcc}"
"$compiler" -dumpmachine | grep -Eq '^armeb-'
"$compiler" --version | head -n 1

tar -xf "$work/$busybox_file" -C "$work"
src="$work/busybox-1.37.0"
export KCONFIG_NOTIMESTAMP=1

(
  cd "$src"
  make ARCH=arm CROSS_COMPILE="$prefix" allnoconfig
  for option in \
    BUSYBOX SHOW_USAGE FEATURE_VERBOSE_USAGE STATIC LFS FEATURE_DEVPTS \
    ASH SH_IS_ASH FEATURE_SH_MATH MOUNT BLOCKDEV CAT ECHO UNAME SLEEP LS DMESG SETSID \
    MKDIR KILL TIMEOUT IFCONFIG FEATURE_IFCONFIG_STATUS FEATURE_IFCONFIG_HW \
    ROUTE UDHCPC TELNETD FEATURE_TELNETD_STANDALONE DD HEXDUMP SED BLKID \
    FEATURE_BLKID_TYPE VOLUMEID FEATURE_VOLUMEID_EXT UMOUNT SYNC DF GREP \
    TEST TEST1 TEST2 FEATURE_TEST_64 HALT POWEROFF REBOOT \
    PRINTF PS FREE UPTIME DATE PIDOF IP FEATURE_IP_ADDRESS FEATURE_IP_LINK \
    FEATURE_IP_ROUTE FEATURE_IP_NEIGH PING FEATURE_FANCY_PING NETSTAT \
    HOSTNAME STAT FEATURE_STAT_FORMAT READLINK FEATURE_READLINK_FOLLOW \
    SHA256SUM FEATURE_MD5_SHA1_SUM_CHECK CKSUM HEAD TAIL WC CUT TR \
    MOUNTPOINT LSUSB; do
    sed -i "/^CONFIG_${option}=/d; /^# CONFIG_${option} is not set$/d" .config
    printf 'CONFIG_%s=y\n' "$option" >> .config
  done
  sed -i '/^CONFIG_SH_IS_NONE=/d; /^# CONFIG_SH_IS_NONE is not set$/d' .config
  sed -i '/^CONFIG_FEATURE_CALL_TELINIT=/d; /^# CONFIG_FEATURE_CALL_TELINIT is not set$/d' .config
  printf '# CONFIG_FEATURE_CALL_TELINIT is not set\n' >> .config
  make ARCH=arm CROSS_COMPILE="$prefix" oldconfig < <(yes '' 2>/dev/null)
  grep -Fxq 'CONFIG_STATIC=y' .config
  grep -Fxq 'CONFIG_LFS=y' .config
  grep -Fxq 'CONFIG_ASH=y' .config
  grep -Fxq 'CONFIG_SH_IS_ASH=y' .config
  grep -Fxq 'CONFIG_FEATURE_SH_MATH=y' .config
  grep -Fxq 'CONFIG_MOUNT=y' .config
  grep -Fxq 'CONFIG_CAT=y' .config
  grep -Fxq 'CONFIG_ECHO=y' .config
  grep -Fxq 'CONFIG_UNAME=y' .config
  grep -Fxq 'CONFIG_SLEEP=y' .config
  grep -Fxq 'CONFIG_LS=y' .config
  grep -Fxq 'CONFIG_DMESG=y' .config
  grep -Fxq 'CONFIG_SETSID=y' .config
  grep -Fxq '# CONFIG_FEATURE_CALL_TELINIT is not set' .config
  for option in \
    BUSYBOX SHOW_USAGE FEATURE_VERBOSE_USAGE FEATURE_DEVPTS BLOCKDEV MKDIR \
    KILL TIMEOUT IFCONFIG FEATURE_IFCONFIG_STATUS FEATURE_IFCONFIG_HW ROUTE \
    UDHCPC TELNETD FEATURE_TELNETD_STANDALONE DD HEXDUMP SED BLKID \
    FEATURE_BLKID_TYPE VOLUMEID FEATURE_VOLUMEID_EXT UMOUNT SYNC DF GREP \
    TEST TEST1 TEST2 FEATURE_TEST_64 HALT POWEROFF REBOOT \
    PRINTF PS FREE UPTIME DATE PIDOF IP FEATURE_IP_ADDRESS FEATURE_IP_LINK \
    FEATURE_IP_ROUTE FEATURE_IP_NEIGH PING FEATURE_FANCY_PING NETSTAT \
    HOSTNAME STAT FEATURE_STAT_FORMAT READLINK FEATURE_READLINK_FOLLOW \
    SHA256SUM FEATURE_MD5_SHA1_SUM_CHECK CKSUM HEAD TAIL WC CUT TR \
    MOUNTPOINT LSUSB; do
    grep -Fxq "CONFIG_${option}=y" .config
  done
  cp .config "$out/busybox.config"
  make -j2 ARCH=arm CROSS_COMPILE="$prefix" busybox
  make ARCH=arm CROSS_COMPILE="$prefix" CONFIG_PREFIX="$work/rootfs" install
) 2>&1 | tee "$out/build.log"

"${prefix}readelf" -h "$src/busybox" > "$out/elf-header.txt"
grep -Eq 'Data:.*big endian' "$out/elf-header.txt"
grep -Eq 'Machine:.*ARM' "$out/elf-header.txt"
! "${prefix}readelf" -l "$src/busybox" | grep -q INTERP
! "${prefix}readelf" -d "$src/busybox" | grep -q NEEDED
test -L "$work/rootfs/bin/sh"

button_src="$repo_root/scripts/nslu2-buttond.c"
test -s "$button_src"
"$compiler" -std=c11 -Os -static -Wall -Wextra -Werror \
  -o "$out/nslu2-buttond" "$button_src"
"${prefix}readelf" -h "$out/nslu2-buttond" > "$out/nslu2-buttond-elf-header.txt"
grep -Eq 'Data:.*big endian' "$out/nslu2-buttond-elf-header.txt"
grep -Eq 'Machine:.*ARM' "$out/nslu2-buttond-elf-header.txt"
! "${prefix}readelf" -l "$out/nslu2-buttond" | grep -q INTERP
! "${prefix}readelf" -d "$out/nslu2-buttond" | grep -q NEEDED
cc -std=c11 -Os -Wall -Wextra -Werror \
  -o "$out/nslu2-buttond-native-test" "$button_src"
"$out/nslu2-buttond-native-test" --self-test \
  | tee "$out/nslu2-buttond-self-test.txt"
grep -Fxq 'NSLU2_BUTTON_SELFTEST_OK' "$out/nslu2-buttond-self-test.txt"

stage="$work/rootfs"
mkdir -p "$stage/sbin" "$stage/etc" "$stage/dev/pts" "$stage/proc" "$stage/sys" "$stage/tmp" "$stage/root" "$stage/lib/firmware" "$stage/mnt/usb"
rm -f "$stage/sbin/init"
install -m 0755 "$repo_root/scripts/read-factory-mac.sh" "$stage/sbin/read-factory-mac"
install -m 0755 "$repo_root/scripts/wait-crng.sh" "$stage/sbin/wait-crng"
install -m 0755 "$repo_root/scripts/nslu2-test-ram.sh" "$stage/sbin/nslu2-test-ram"
install -m 0755 "$repo_root/scripts/nslu2-test.sh" "$stage/sbin/nslu2-test"
install -m 0755 "$out/nslu2-buttond" "$stage/sbin/nslu2-buttond"
sh -n "$stage/sbin/read-factory-mac"
sh -n "$stage/sbin/wait-crng"
sh -n "$stage/sbin/nslu2-test-ram"
sh -n "$stage/sbin/nslu2-test"
cat > "$stage/sbin/nslu2-shutdown" <<'EOF'
#!/bin/sh
# One cleanup path for manual halt/poweroff/reboot and the front button.
export PATH=/bin:/sbin:/usr/bin:/usr/sbin

action="$1"
case "$action" in
  halt|poweroff|reboot) ;;
  *)
    echo 'usage: nslu2-shutdown halt|poweroff|reboot' >&2
    exit 2
    ;;
esac

echo "NSLU2_SHUTDOWN_BEGIN: $action" >/dev/console
cd / || {
  echo 'NSLU2_SHUTDOWN_FAILED: could not change to /' >/dev/console
  exit 1
}

if grep -q ' /mnt/usb ' /proc/mounts; then
  if umount /mnt/usb; then
    echo 'NSLU2_SHUTDOWN_USB_UNMOUNTED' >/dev/console
  else
    sync
    echo 'NSLU2_SHUTDOWN_FAILED: /mnt/usb remains mounted' >/dev/console
    exit 1
  fi
fi
if grep -q ' /mnt/usb ' /proc/mounts; then
  sync
  echo 'NSLU2_SHUTDOWN_FAILED: /mnt/usb post-check failed' >/dev/console
  exit 1
fi

sync
echo "NSLU2_SHUTDOWN_SYNCED: $action" >/dev/console
case "$action" in
  halt) /sbin/halt -f ;;
  poweroff) /sbin/poweroff -f ;;
  reboot) /sbin/reboot -f ;;
esac
rc=$?
echo "NSLU2_SHUTDOWN_FAILED: $action syscall returned $rc" >/dev/console
# A successful reboot syscall never returns. Treat an unexpected zero return
# as failure too, so PID 1 stays alive instead of exiting and panicking.
[ "$rc" -ne 0 ] || rc=1
exit "$rc"
EOF
chmod 0755 "$stage/sbin/nslu2-shutdown"
sh -n "$stage/sbin/nslu2-shutdown"
cat > "$stage/sbin/init" <<'EOF'
#!/bin/sh
export PATH=/bin:/sbin:/usr/bin:/usr/sbin
export HOME=/root
export PS1='NSLU2-net# '
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev 2>/dev/null || :
mkdir -p /dev/pts
exec </dev/null >/dev/console 2>&1
shutdown_in_progress=0
button_pid=

start_button_listener() {
  if [ -n "$button_pid" ] && kill -0 "$button_pid" 2>/dev/null; then
    return
  fi
  /sbin/nslu2-buttond &
  button_pid=$!
  printf '%s\n' "$button_pid" >/tmp/nslu2-button.pid
  echo "NSLU2_BUTTOND_STARTED: pid=$button_pid"
}

shutdown_request() {
  action="$1"
  if [ "$shutdown_in_progress" != 0 ]; then
    echo "NSLU2_SHUTDOWN_DUPLICATE_IGNORED: $action"
    return
  fi
  shutdown_in_progress=1
  if /sbin/nslu2-shutdown "$action"; then
    # The final kernel syscall must not return on success.
    echo "NSLU2_SHUTDOWN_ABORTED: $action returned unexpectedly"
  else
    echo "NSLU2_SHUTDOWN_ABORTED: $action"
  fi
  shutdown_in_progress=0
  start_button_listener
}

trap 'shutdown_request halt' USR1
trap 'shutdown_request poweroff' USR2
trap 'shutdown_request reboot' TERM
start_button_listener
echo 'NSLU2_NET_INIT: RAM userspace reached; serial is output only'
echo 'NSLU2_NET_IFACES:'
ls /sys/class/net
echo 'NSLU2_NET_FIRMWARE:'
ls -l /lib/firmware/NPE-B
if mount -t devpts -o gid=5,mode=620,ptmxmode=0666 devpts /dev/pts; then
  echo 'NSLU2_NET_DEVPTS_OK: gid=5 mode=620 ptmxmode=0666'
  ls -l /dev/ptmx /dev/pts/ptmx
else
  echo 'NSLU2_NET_DEVPTS_FAILED'
  dmesg
  while :; do sleep 30; echo 'NSLU2_NET_HEARTBEAT: devpts failed'; done
fi
if ifconfig lo 127.0.0.1 up; then
  echo 'NSLU2_NET_LOOPBACK_OK: 127.0.0.1/8'
else
  echo 'NSLU2_NET_LOOPBACK_FAILED'
fi
factory_mac_fatal() {
  echo "NSLU2_NET_FACTORY_MAC_FATAL: $*"
  dmesg
  while :; do
    sleep 30
    echo 'NSLU2_NET_HEARTBEAT: factory MAC fatal; DHCP and Telnet disabled'
  done
}

factory_mac=
factory_mac="$(/sbin/read-factory-mac)" ||
  factory_mac_fatal 'RedBoot factory address missing or invalid'
echo "NSLU2_NET_FACTORY_MAC_READ: $factory_mac"

# The address must be replaced and verified while eth0 is still down. Only
# after that verification may the NPE firmware be started or DHCP be sent.
ifconfig eth0 down ||
  factory_mac_fatal 'could not keep eth0 down before address assignment'
ifconfig eth0 hw ether "$factory_mac" ||
  factory_mac_fatal 'ifconfig rejected the factory address'
observed_mac="$(cat /sys/class/net/eth0/address 2>/dev/null)" || observed_mac=
case "$observed_mac" in
  "$factory_mac") ;;
  *) factory_mac_fatal "verification mismatch expected=$factory_mac observed=$observed_mac" ;;
esac
echo "NSLU2_NET_FACTORY_MAC_APPLIED: $observed_mac"
printf '%s\n' "$factory_mac" >/tmp/nslu2-factory-mac

# Bringing eth0 up is what makes the ixp4xx driver load NPE-B.
if ifconfig eth0 0.0.0.0 up; then
  echo 'NSLU2_NET_ETH0_UP'
else
  echo 'NSLU2_NET_ETH0_FAILED'
  dmesg
  while :; do sleep 30; echo 'NSLU2_NET_HEARTBEAT: eth0 failed'; done
fi
active_ip=
if timeout -s KILL 20 udhcpc -i eth0 -s /etc/udhcpc.script -n -q -t 3 -T 3; then
  IFS= read -r active_ip </tmp/nslu2-ip || :
fi
case "$active_ip" in
  '') 
    echo 'NSLU2_NET_DHCP_NO_LEASE: kernel diagnostics follow'
    dmesg
    active_ip=192.168.0.77
    if ifconfig eth0 "$active_ip" netmask 255.255.255.0 up; then
      echo 'NSLU2_NET_STATIC_FALLBACK: 192.168.0.77/24'
    else
      echo 'NSLU2_NET_STATIC_FAILED'
      dmesg
      while :; do sleep 30; echo 'NSLU2_NET_HEARTBEAT: static failed'; done
    fi
    ;;
  *)
    echo "NSLU2_NET_DHCP_OK: $active_ip"
    ;;
esac
printf '%s\n' "$active_ip" >/tmp/nslu2-ip
ifconfig eth0
cat /proc/net/dev
echo 'NSLU2_NET_MAC:'
cat /sys/class/net/eth0/address
echo 'NSLU2_NET_CARRIER:'
cat /sys/class/net/eth0/carrier
echo 'NSLU2_NET_OPERSTATE:'
cat /sys/class/net/eth0/operstate
crng_fatal() {
  echo 'NSLU2_NET_CRNG_FATAL: readiness gate failed; token and Telnet disabled'
  dmesg
  while :; do
    sleep 30
    echo 'NSLU2_NET_HEARTBEAT: CRNG fatal; token and Telnet disabled'
  done
}
if /sbin/wait-crng; then
  :
else
  crng_fatal
fi
IFS= read -r token </proc/sys/kernel/random/uuid || token=
case "$token" in
  '')
    echo 'NSLU2_NET_TOKEN_FAILED: no random UUID after CRNG readiness; Telnet disabled'
    while :; do sleep 30; echo 'NSLU2_NET_HEARTBEAT: token failed'; done
    ;;
esac
umask 077
echo "$token" >/tmp/nslu2-token
echo "NSLU2_NET_TOKEN: $token"
echo "NSLU2_NET_TELNET_START: $active_ip port 2323"
telnetd -F -b "$active_ip" -p 2323 -l /sbin/ram-login &
telnet_pid=$!
printf '%s\n' "$telnet_pid" >/tmp/nslu2-telnet.pid
sleep 2
if kill -0 "$telnet_pid" 2>/dev/null; then
  listener_state=listening
  echo "NSLU2_NET_LISTENING: $active_ip:2323"
else
  listener_state=dead
  echo 'NSLU2_NET_TELNET_FAILED'
  dmesg
fi
ram_test_state=fail
ram_attestation=/tmp/nslu2-ram-attestation
: > "$ram_attestation"
if /sbin/nslu2-test-ram >/tmp/nslu2-ram-tests.log 2>&1; then
  ram_test_state=pass
fi
ram_test_boot_id="$(cat /proc/sys/kernel/random/boot_id 2>/dev/null)" || ram_test_boot_id=unavailable
ram_test_log_sha256="$(sha256sum /tmp/nslu2-ram-tests.log 2>/dev/null | cut -d ' ' -f 1)" || ram_test_log_sha256=unavailable
{
  echo 'schema=1'
  echo "boot_id=$ram_test_boot_id"
  echo "status=$ram_test_state"
  echo 'log_path=/tmp/nslu2-ram-tests.log'
  echo "log_sha256=$ram_test_log_sha256"
} > "$ram_attestation"
cat /tmp/nslu2-ram-tests.log
echo "NSLU2_TEST_BOOT_STATUS: ram=$ram_test_state log=/tmp/nslu2-ram-tests.log"
echo "NSLU2_TEST_ATTESTATION_READY: schema=1 status=$ram_test_state boot_id=$ram_test_boot_id log_sha256=$ram_test_log_sha256 path=$ram_attestation"
# The first hardware trial lost the one-shot userspace lines but retained later
# heartbeats. Repeat all data needed to recover the gated network session on
# output-only serial. The random token is still never sent over the network.
while :; do
  sleep 30
  if kill -0 "$telnet_pid" 2>/dev/null; then
    listener_state=listening
  else
    listener_state=dead
  fi
  echo "NSLU2_NET_HEARTBEAT: $active_ip listener=$listener_state ram_tests=$ram_test_state port=2323 token=$token"
done
EOF
chmod 0755 "$stage/sbin/init"
sh -n "$stage/sbin/init"
cat > "$stage/etc/udhcpc.script" <<'EOF'
#!/bin/sh
# BusyBox udhcpc passes interface, ip, subnet, router, and dns as environment.
export PATH=/bin:/sbin:/usr/bin:/usr/sbin
case "$1" in
  deconfig)
    ifconfig "$interface" 0.0.0.0 up
    ;;
  bound|renew)
    ifconfig "$interface" "$ip" netmask "$subnet" up || exit 1
    set -- $router
    case "$1" in
      '') ;;
      *) route add default gw "$1" dev "$interface" 2>/dev/null || : ;;
    esac
    echo "$ip" >/tmp/nslu2-ip
    echo "$dns" >/tmp/nslu2-dhcp-dns
    echo "NSLU2_NET_DHCP_BOUND: ip=$ip subnet=$subnet router=$router dns=$dns" >/dev/console
    ;;
esac
EOF
chmod 0755 "$stage/etc/udhcpc.script"
sh -n "$stage/etc/udhcpc.script"
cat > "$stage/sbin/ram-login" <<'EOF'
#!/bin/sh
# One boot-local token is printed only on serial output.
IFS= read -r expected </tmp/nslu2-token || exit 1
case "$expected" in '') exit 1 ;; esac
echo 'NSLU2 RAM diagnostic token (paste, then press Enter):'
IFS= read -r entered || exit 1
case "$entered" in
  "$expected")
    echo 'NSLU2_NET_LOGIN_ACCEPTED'
    echo 'NSLU2_TEST_COMMANDS: nslu2-test campaign --confirm-readonly | nslu2-test ram | nslu2-test disk --confirm-readonly | nslu2-test all --confirm-readonly'
    exec /bin/sh -i
    ;;
  *) echo 'Denied'; exit 1 ;;
esac
EOF
chmod 0755 "$stage/sbin/ram-login"
sh -n "$stage/sbin/ram-login"
cat > "$stage/sbin/inspect-usb-readonly" <<'EOF'
#!/bin/sh
# Gate 1 only: exact-media identification, ext4 ro,noload inspection, unmount.
export PATH=/bin:/sbin:/usr/bin:/usr/sbin
expected_serial=4C530599950804111501
expected_label=NSLU2ROOT
expected_uuid=832aa223-f21c-49bc-aa9a-d960e51333be
mountpoint=/mnt/usb
mounted=0

cleanup() {
  if [ "$mounted" = 1 ]; then
    umount "$mountpoint" 2>/dev/null || :
  fi
}
trap cleanup EXIT HUP INT TERM

fail() {
  echo "NSLU2_USB_INSPECTION_FAILED: $*"
  exit 1
}

block_write_fingerprint() {
  block_stat_path="$1"
  set -- $(cat "$block_stat_path/stat" 2>/dev/null) || return 1
  [ "$#" -ge 7 ] || return 1
  case "$5:$7" in
    *[!0-9:]*) return 1 ;;
    :) return 1 ;;
  esac
  echo "$5:$7"
}

memory_snapshot() {
  memory_available=unavailable
  memory_cached=unavailable
  memory_slab=unavailable
  memory_sunreclaim=unavailable
  memory_swap_total=unavailable
  memory_swap_free=unavailable
  sample_uptime=unavailable
  read -r sample_uptime unused </proc/uptime || sample_uptime=unavailable
  while read -r metric value unit; do
    case "$metric" in
      MemAvailable:) memory_available="$value" ;;
      Cached:) memory_cached="$value" ;;
      Slab:) memory_slab="$value" ;;
      SUnreclaim:) memory_sunreclaim="$value" ;;
      SwapTotal:) memory_swap_total="$value" ;;
      SwapFree:) memory_swap_free="$value" ;;
    esac
  done </proc/meminfo
  echo "NSLU2_USB_MEMORY: $1 available_kib=$memory_available uptime=$sample_uptime cached_kib=$memory_cached slab_kib=$memory_slab sunreclaim_kib=$memory_sunreclaim swap_total_kib=$memory_swap_total swap_free_kib=$memory_swap_free"
}

require_clean_kernel_log() {
  if { dmesg 2>/dev/null || echo 'NSLU2_USB_DMESG_UNAVAILABLE'; } | grep -Eiq \
      'NSLU2_USB_DMESG_UNAVAILABLE|orphan cleanup on readonly fs|USB disconnect|reset (low|full|high|super)-speed USB device|Buffer I/O error on dev sda|I/O error.*(dev )?sda|EXT4-fs (error|warning).*(sda1|device sda1)|oom-kill|Out of memory|Killed process|page allocation failure'; then
    fail 'kernel log unavailable or reports a USB, ext4, block, or memory error'
  fi
}

[ -b /dev/sda ] || fail '/dev/sda is not a block device'
[ -b /dev/sda1 ] || fail '/dev/sda1 is not a block device'
[ "$(cat /sys/class/block/sda/dev 2>/dev/null)" = 8:0 ] ||
  fail '/dev/sda is not 8:0'
[ "$(cat /sys/class/block/sda1/dev 2>/dev/null)" = 8:1 ] ||
  fail '/dev/sda1 is not 8:1'

disk_matches=0
for disk_path in /sys/class/block/sd?; do
  [ -e "$disk_path" ] || continue
  case "$disk_path" in
    */sda)
      [ "$disk_matches" = 0 ] || fail 'sda enumeration is ambiguous'
      disk_matches=1
      ;;
    *) fail "unexpected additional USB/SCSI disk: $disk_path" ;;
  esac
done
[ "$disk_matches" = 1 ] || fail 'sda was not enumerated'

serial_matches=0
usb_link_speed=unavailable
usb_sysfs_path=unavailable
usb_busnum=unavailable
usb_devnum=unavailable
usb_devpath=unavailable
usb_vendor=unavailable
usb_product=unavailable
for serial_file in /sys/bus/usb/devices/*/serial; do
  [ -f "$serial_file" ] || continue
  serial="$(cat "$serial_file" 2>/dev/null)" || serial=
  case "$serial" in
    "$expected_serial")
      [ "$serial_matches" = 0 ] || fail 'expected USB serial is ambiguous'
      serial_matches=1
      usb_sysfs_path="${serial_file%/serial}"
      usb_link_speed="$(cat "$usb_sysfs_path/speed" 2>/dev/null)" || usb_link_speed=unavailable
      usb_busnum="$(cat "$usb_sysfs_path/busnum" 2>/dev/null)" || usb_busnum=unavailable
      usb_devnum="$(cat "$usb_sysfs_path/devnum" 2>/dev/null)" || usb_devnum=unavailable
      usb_devpath="$(cat "$usb_sysfs_path/devpath" 2>/dev/null)" || usb_devpath=unavailable
      usb_vendor="$(cat "$usb_sysfs_path/idVendor" 2>/dev/null)" || usb_vendor=unavailable
      usb_product="$(cat "$usb_sysfs_path/idProduct" 2>/dev/null)" || usb_product=unavailable
      ;;
  esac
done
[ "$serial_matches" = 1 ] || fail 'expected USB serial not present'
block_device_path="$(readlink -f /sys/class/block/sda/device)" ||
  fail 'cannot resolve sda sysfs device'
usb_device_path="$(readlink -f "$usb_sysfs_path")" ||
  fail 'cannot resolve the USB device with the expected serial'
case "$block_device_path" in
  "$usb_device_path"/*) ;;
  *) fail 'sda is not descended from the USB device with the expected serial' ;;
esac
[ -d "$usb_device_path" ] && [ -d "$block_device_path" ] ||
  fail 'resolved USB or block device is missing'
echo 'NSLU2_USB_ENUM_OK'
echo "NSLU2_USB_SERIAL_BOUND: block=$block_device_path usb=$usb_device_path"
echo "NSLU2_USB_LINK: speed_mbps=$usb_link_speed"
for numeric_value in "$usb_busnum" "$usb_devnum"; do
  case "$numeric_value" in
    ''|*[!0-9]*) fail 'USB topology has a malformed bus or device number' ;;
  esac
done
case "$usb_link_speed" in
  ''|*[!0-9.]*) fail 'USB topology has a malformed link speed' ;;
esac
case "$usb_devpath" in
  ''|*[!0-9.-]*) fail 'USB topology has a malformed device path' ;;
esac
case "$usb_vendor:$usb_product" in
  *[!0-9a-fA-F:]*) fail 'USB topology has malformed vendor/product IDs' ;;
  :) fail 'USB topology is missing vendor/product IDs' ;;
esac
echo "NSLU2_USB_TOPOLOGY: sysfs=$usb_sysfs_path busnum=$usb_busnum devnum=$usb_devnum devpath=$usb_devpath speed_mbps=$usb_link_speed vendor=$usb_vendor product=$usb_product"

partition_matches=0
for part_path in /sys/class/block/sda[0-9]*; do
  [ -e "$part_path" ] || continue
  case "$part_path" in
    */sda1)
      [ "$(cat "$part_path/partition" 2>/dev/null)" = 1 ] ||
        fail 'sda1 partition number mismatch'
      partition_matches=$((partition_matches + 1))
      ;;
    *) fail "unexpected partition: $part_path" ;;
  esac
done
[ "$partition_matches" = 1 ] || fail 'expected exactly one partition: sda1'
echo 'NSLU2_USB_PARTITION_MAP_OK'

disk_sectors="$(cat /sys/class/block/sda/size 2>/dev/null)" || disk_sectors=unavailable
disk_removable="$(cat /sys/class/block/sda/removable 2>/dev/null)" || disk_removable=unavailable
logical_block_size="$(cat /sys/class/block/sda/queue/logical_block_size 2>/dev/null)" || logical_block_size=unavailable
physical_block_size="$(cat /sys/class/block/sda/queue/physical_block_size 2>/dev/null)" || physical_block_size=unavailable
partition_start="$(cat /sys/class/block/sda1/start 2>/dev/null)" || partition_start=unavailable
partition_sectors="$(cat /sys/class/block/sda1/size 2>/dev/null)" || partition_sectors=unavailable
for numeric_value in \
  "$disk_sectors" "$disk_removable" "$logical_block_size" \
  "$physical_block_size" "$partition_start" "$partition_sectors"; do
  case "$numeric_value" in
    ''|*[!0-9]*) fail 'disk geometry contains a malformed numeric field' ;;
  esac
done
[ "$disk_removable" = 1 ] || fail 'selected USB disk is not marked removable'
[ "$disk_sectors" -gt 0 ] || fail 'disk sector count is zero'
[ "$logical_block_size" -gt 0 ] || fail 'logical block size is zero'
[ "$physical_block_size" -gt 0 ] || fail 'physical block size is zero'
[ "$partition_start" -gt 0 ] || fail 'partition start sector is zero'
[ "$partition_sectors" -ge 16384 ] || fail 'partition is smaller than the 8 MiB read sample'
partition_end=$((partition_start + partition_sectors))
[ "$partition_end" -le "$disk_sectors" ] ||
  fail 'partition extends past the selected disk'
echo "NSLU2_USB_GEOMETRY_OK: disk_sectors_512=$disk_sectors removable=$disk_removable logical_block_bytes=$logical_block_size physical_block_bytes=$physical_block_size partition_start_512=$partition_start partition_sectors_512=$partition_sectors partition_end_512=$partition_end"

blkid_output="$(blkid /dev/sda1 2>/dev/null)" ||
  fail 'blkid could not identify /dev/sda1'
case "$blkid_output" in
  *"LABEL=\"$expected_label\""*) ;;
  *) fail 'filesystem label mismatch' ;;
esac
case "$blkid_output" in
  *"UUID=\"$expected_uuid\""*) ;;
  *) fail 'filesystem UUID mismatch' ;;
esac
case "$blkid_output" in
  *'TYPE="ext4"'*) ;;
  *) fail 'filesystem type is not ext4' ;;
esac
grep -Eq '^/dev/sda(1)? ' /proc/mounts &&
  fail '/dev/sda or /dev/sda1 is already mounted'
grep -q ' /mnt/usb ' /proc/mounts &&
  fail '/mnt/usb is already mounted'
echo 'NSLU2_USB_ID_OK'

disk_write_before="$(block_write_fingerprint /sys/class/block/sda)" ||
  fail 'could not read whole-disk write counters before inspection'
partition_write_before="$(block_write_fingerprint /sys/class/block/sda1)" ||
  fail 'could not read partition write counters before inspection'

# The v6 BusyBox readback returned 0 on armeb even with both kernel flags set.
# Keep the setters and check the effective kernel policy at each boundary.
blockdev --setro /dev/sda ||
  fail 'could not set /dev/sda read-only at the block layer'
blockdev --setro /dev/sda1 ||
  fail 'could not set /dev/sda1 read-only at the block layer'
disk_ro="$(cat /sys/class/block/sda/ro 2>/dev/null)" || disk_ro=unavailable
[ "$disk_ro" = 1 ] ||
  fail '/dev/sda block-layer read-only verification failed'
part_ro="$(cat /sys/class/block/sda1/ro 2>/dev/null)" || part_ro=unavailable
[ "$part_ro" = 1 ] ||
  fail '/dev/sda1 block-layer read-only verification failed'
echo 'NSLU2_USB_BLOCK_RO_OK'

memory_snapshot stage=before-read
read_uptime_start="$(cut -d ' ' -f 1 /proc/uptime 2>/dev/null)" || read_uptime_start=unavailable
if ! read_sample_output="$(dd if=/dev/sda1 of=/dev/null bs=65536 count=128 2>&1)"; then
  printf '%s\n' "$read_sample_output"
  fail '8 MiB block-read sample failed'
fi
read_uptime_end="$(cut -d ' ' -f 1 /proc/uptime 2>/dev/null)" || read_uptime_end=unavailable
printf '%s\n' "$read_sample_output"
printf '%s\n' "$read_sample_output" | grep -Fxq '128+0 records in' &&
  printf '%s\n' "$read_sample_output" | grep -Fxq '128+0 records out' ||
  fail 'incomplete 8 MiB block-read sample'
echo "NSLU2_USB_READ_SAMPLE_OK: bytes=8388608 uptime_start=$read_uptime_start uptime_end=$read_uptime_end"
memory_snapshot stage=after-read-before-mount

mount -t ext4 -o ro,noload /dev/sda1 /mnt/usb ||
  fail 'ro,noload mount failed'
mounted=1
mount_options="$(
  grep '^/dev/sda1 /mnt/usb ext4 ' /proc/mounts |
    head -n 1 | tr -s ' ' | cut -d ' ' -f 4
)"
case ",$mount_options," in
  *,ro,*) echo 'NSLU2_USB_MOUNT_RO_OK' ;;
  *) fail 'ro mount option is missing' ;;
esac
case ",$mount_options," in
  *,norecovery,*) ;;
  *) fail 'norecovery mount option is missing' ;;
esac
disk_ro="$(cat /sys/class/block/sda/ro 2>/dev/null)" || disk_ro=unavailable
[ "$disk_ro" = 1 ] ||
  fail '/dev/sda lost block-layer read-only state after mount'
part_ro="$(cat /sys/class/block/sda1/ro 2>/dev/null)" || part_ro=unavailable
[ "$part_ro" = 1 ] ||
  fail '/dev/sda1 lost block-layer read-only state after mount'
echo "NSLU2_USB_MOUNT_POLICY_OK: options=$mount_options"

if dmesg | grep -Fq 'orphan cleanup on readonly fs'; then
  fail 'ext4 performed orphan cleanup on a writable block device'
fi
echo 'NSLU2_USB_NO_ORPHAN_WRITE_OK'

require_clean_kernel_log
echo 'NSLU2_USB_KERNEL_ERRORS_OK'

for required in \
  /mnt/usb/sbin/init \
  /mnt/usb/sbin/procd \
  /mnt/usb/sbin/ubusd \
  /mnt/usb/sbin/netifd \
  /mnt/usb/bin/busybox \
  /mnt/usb/bin/ubus \
  /mnt/usb/lib/libc.so \
  /mnt/usb/etc/preinit \
  /mnt/usb/etc/inittab \
  /mnt/usb/etc/init.d/boot \
  /mnt/usb/etc/init.d/network \
  /mnt/usb/etc/rc.d/S10boot \
  /mnt/usb/etc/rc.d/S20network \
  /mnt/usb/lib/functions.sh \
  /mnt/usb/lib/functions/preinit.sh \
  /mnt/usb/lib/functions/system.sh \
  /mnt/usb/lib/preinit/99_10_run_init \
  /mnt/usb/lib/netifd/proto/dhcp.sh \
  /mnt/usb/lib/netifd/dhcp.script \
  /mnt/usb/lib/modules/6.12.33/modules.builtin \
  /mnt/usb/etc/apk/arch \
  /mnt/usb/lib/apk/db/installed \
  /mnt/usb/lib/firmware/NPE-B \
  /mnt/usb/bin/config_generate \
  /mnt/usb/etc/board.d/02_network \
  /mnt/usb/etc/openwrt_release; do
  [ -e "$required" ] || fail "required path missing: $required"
  ls -ld "$required"
done
[ -x /mnt/usb/sbin/init ] || fail '/sbin/init is not executable'
[ -x /mnt/usb/sbin/procd ] || fail '/sbin/procd is not executable'
[ -x /mnt/usb/sbin/ubusd ] || fail '/sbin/ubusd is not executable'
[ -x /mnt/usb/sbin/netifd ] || fail '/sbin/netifd is not executable'
[ -x /mnt/usb/bin/busybox ] || fail '/bin/busybox is not executable'
[ -x /mnt/usb/bin/ubus ] || fail '/bin/ubus is not executable'
[ -x /mnt/usb/lib/libc.so ] || fail '/lib/libc.so is not executable'
[ -x /mnt/usb/etc/preinit ] || fail '/etc/preinit is not executable'
[ -r /mnt/usb/etc/inittab ] || fail '/etc/inittab is not readable'
[ -x /mnt/usb/etc/init.d/boot ] || fail '/etc/init.d/boot is not executable'
[ -x /mnt/usb/etc/init.d/network ] || fail '/etc/init.d/network is not executable'
[ -r /mnt/usb/lib/functions.sh ] || fail '/lib/functions.sh is not readable'
[ -r /mnt/usb/lib/functions/preinit.sh ] ||
  fail '/lib/functions/preinit.sh is not readable'
[ -r /mnt/usb/lib/functions/system.sh ] ||
  fail '/lib/functions/system.sh is not readable'
[ -r /mnt/usb/lib/preinit/99_10_run_init ] ||
  fail '/lib/preinit/99_10_run_init is not readable'
[ -x /mnt/usb/lib/netifd/proto/dhcp.sh ] ||
  fail '/lib/netifd/proto/dhcp.sh is not executable'
[ -x /mnt/usb/lib/netifd/dhcp.script ] ||
  fail '/lib/netifd/dhcp.script is not executable'
[ -s /mnt/usb/lib/modules/6.12.33/modules.builtin ] ||
  fail '/lib/modules/6.12.33/modules.builtin is missing or empty'
[ -r /mnt/usb/etc/apk/arch ] || fail '/etc/apk/arch is not readable'
[ -s /mnt/usb/lib/apk/db/installed ] ||
  fail '/lib/apk/db/installed is missing or empty'
[ -s /mnt/usb/lib/firmware/NPE-B ] || fail 'NPE-B firmware is empty'
[ -x /mnt/usb/bin/config_generate ] || fail '/bin/config_generate is not executable'
[ -r /mnt/usb/etc/board.d/02_network ] ||
  fail '/etc/board.d/02_network is not readable'
[ -r /mnt/usb/etc/openwrt_release ] ||
  fail '/etc/openwrt_release is not readable'
echo 'NSLU2_USB_FILES_OK'

for elf_path in \
  /mnt/usb/bin/busybox \
  /mnt/usb/sbin/init \
  /mnt/usb/sbin/procd \
  /mnt/usb/sbin/ubusd \
  /mnt/usb/sbin/netifd \
  /mnt/usb/bin/ubus \
  /mnt/usb/lib/libc.so; do
  elf_ident="$(
    hexdump -n 6 -v -e '6/1 "%02x"' "$elf_path" 2>/dev/null
  )" || elf_ident=
  elf_machine="$(
    hexdump -s 18 -n 2 -v -e '2/1 "%02x"' "$elf_path" 2>/dev/null
  )" || elf_machine=
  [ "$elf_ident" = 7f454c460102 ] ||
    fail "OpenWrt ABI mismatch: path=$elf_path elf_ident=${elf_ident:-missing} expected=7f454c460102"
  [ "$elf_machine" = 0028 ] ||
    fail "OpenWrt ABI mismatch: path=$elf_path e_machine=${elf_machine:-missing} expected=0028"
done
echo 'NSLU2_USB_ABI_OK: machine=arm elf=32 endian=big files=busybox,init,procd,ubusd,netifd,ubus,libc'

[ -L /mnt/usb/lib/ld-musl-armeb.so.1 ] ||
  fail '/lib/ld-musl-armeb.so.1 is not a symbolic link'
loader_target="$(readlink /mnt/usb/lib/ld-musl-armeb.so.1 2>/dev/null)" ||
  loader_target=
[ "$loader_target" = libc.so ] ||
  fail "musl loader target mismatch: ${loader_target:-missing} expected=libc.so"
[ -s /mnt/usb/lib/libc.so ] || fail 'musl loader target /lib/libc.so is empty'
echo 'NSLU2_USB_LOADER_OK: ld-musl-armeb.so.1 -> libc.so'

grep -Fq '[ -z "$PREINIT" ] && exec /sbin/init' /mnt/usb/etc/preinit ||
  fail '/etc/preinit does not preserve the init entry path'
grep -Fq '::sysinit:/etc/init.d/rcS S boot' /mnt/usb/etc/inittab ||
  fail '/etc/inittab lacks the OpenWrt sysinit action'
echo 'NSLU2_USB_INIT_CHAIN_OK: init,preinit,procd,ubusd'

[ -L /mnt/usb/etc/rc.d/S10boot ] ||
  fail '/etc/rc.d/S10boot is not a symbolic link'
[ "$(readlink /mnt/usb/etc/rc.d/S10boot 2>/dev/null)" = ../init.d/boot ] ||
  fail '/etc/rc.d/S10boot target mismatch'
[ -L /mnt/usb/etc/rc.d/S20network ] ||
  fail '/etc/rc.d/S20network is not a symbolic link'
[ "$(readlink /mnt/usb/etc/rc.d/S20network 2>/dev/null)" = ../init.d/network ] ||
  fail '/etc/rc.d/S20network target mismatch'
grep -Fq '/bin/config_generate' /mnt/usb/etc/init.d/boot ||
  fail '/etc/init.d/boot does not invoke config_generate'
echo 'NSLU2_USB_SERVICE_CHAIN_OK: ubus,netifd,boot,network,dhcp'

kernel_release="$(uname -r 2>/dev/null)" || kernel_release=
[ "$kernel_release" = 6.12.33 ] ||
  fail "kernel release mismatch: ${kernel_release:-missing} expected=6.12.33"
[ -s "/mnt/usb/lib/modules/$kernel_release/modules.builtin" ] ||
  fail "module metadata missing for kernel $kernel_release"
echo "NSLU2_USB_MODULE_ABI_OK: kernel=$kernel_release"

apk_arch="$(head -n 1 /mnt/usb/etc/apk/arch 2>/dev/null)" || apk_arch=
[ "$apk_arch" = armeb_xscale ] ||
  fail "APK architecture mismatch: ${apk_arch:-missing} expected=armeb_xscale"
for package in base-files kernel procd ubusd netifd; do
  grep -Fxq "P:$package" /mnt/usb/lib/apk/db/installed ||
    fail "required APK package metadata missing: $package"
done
echo 'NSLU2_USB_PACKAGE_METADATA_OK: arch=armeb_xscale packages=base-files,kernel,procd,ubusd,netifd'

for generated in \
  /mnt/usb/etc/config/network \
  /mnt/usb/etc/config/system \
  /mnt/usb/etc/board.json; do
  [ ! -e "$generated" ] ||
    fail "pristine first-boot path already exists: $generated"
done
echo 'NSLU2_USB_PRISTINE_CONFIG_OK: network,system,board.json absent'

loader_state=verified
ca_state=absent
for ca_path in \
  /mnt/usb/etc/ssl/certs/ca-certificates.crt \
  /mnt/usb/etc/ssl/cert.pem; do
  if [ -s "$ca_path" ]; then
    ca_state=present
    break
  fi
done
libcurl_state=absent
for curl_path in \
  /mnt/usb/lib/libcurl.so* \
  /mnt/usb/usr/lib/libcurl.so*; do
  if [ -e "$curl_path" ] || [ -L "$curl_path" ]; then
    libcurl_state=present
    break
  fi
done
echo "NSLU2_USB_SERVICE_PREREQS: loader=$loader_state ca_bundle=$ca_state libcurl=$libcurl_state"

grep -Fq 'linksys,nslu2' /mnt/usb/etc/board.d/02_network ||
  fail 'OpenWrt network generator lacks linksys,nslu2'
grep -Fq 'ucidef_set_interface_lan "eth0" "dhcp"' \
  /mnt/usb/etc/board.d/02_network ||
  fail 'OpenWrt network generator does not select DHCP on eth0'
cat /mnt/usb/etc/openwrt_release
echo 'NSLU2_USB_NETWORK_CONFIG_OK'

(
  cd /mnt/usb &&
    sha256sum -c /etc/nslu2-expected-rootfs.sha256
) || fail 'pinned OpenWrt root hashes mismatch'
echo 'NSLU2_USB_HASHES_OK'

echo 'NSLU2_USB_DF_BEGIN'
df -k /mnt/usb
available_kib="$(df -k /mnt/usb | tail -n 1 | tr -s ' ' | cut -d ' ' -f 4)"
case "$available_kib" in
  ''|*[!0-9]*) fail "could not parse free space: ${available_kib:-missing}" ;;
esac
[ "$available_kib" -ge 262144 ] ||
  fail "insufficient free space: available_kib=$available_kib minimum_kib=262144"
echo "NSLU2_USB_SPACE_OK: available_kib=$available_kib"

umount /mnt/usb || fail 'unmount failed'
mounted=0
grep -q ' /mnt/usb ' /proc/mounts &&
  fail '/mnt/usb remains mounted'
disk_ro="$(cat /sys/class/block/sda/ro 2>/dev/null)" || disk_ro=unavailable
[ "$disk_ro" = 1 ] ||
  fail '/dev/sda lost block-layer read-only state after unmount'
part_ro="$(cat /sys/class/block/sda1/ro 2>/dev/null)" || part_ro=unavailable
[ "$part_ro" = 1 ] ||
  fail '/dev/sda1 lost block-layer read-only state after unmount'
sync
disk_write_after="$(block_write_fingerprint /sys/class/block/sda)" ||
  fail 'could not read whole-disk write counters after inspection'
partition_write_after="$(block_write_fingerprint /sys/class/block/sda1)" ||
  fail 'could not read partition write counters after inspection'
[ "$disk_write_after" = "$disk_write_before" ] ||
  fail "whole-disk write counters changed: before=$disk_write_before after=$disk_write_after"
[ "$partition_write_after" = "$partition_write_before" ] ||
  fail "partition write counters changed: before=$partition_write_before after=$partition_write_after"
echo "NSLU2_USB_ZERO_WRITES_OK: disk_writes_sectors=$disk_write_after partition_writes_sectors=$partition_write_after"
memory_snapshot stage=after-unmount
require_clean_kernel_log
echo 'NSLU2_USB_FINAL_KERNEL_ERRORS_OK'
trap - EXIT HUP INT TERM
echo 'NSLU2_USB_UNMOUNT_OK'
echo 'NSLU2_USB_HANDOFF_READY: schema=4 mode=readonly-preflight'
echo 'NSLU2_USB_INSPECTION_COMPLETE'
EOF
chmod 0755 "$stage/sbin/inspect-usb-readonly"
sh -n "$stage/sbin/inspect-usb-readonly"
printf 'NSLU2 RAM-only read-only USB inspection diagnostic\n' > "$stage/etc/issue.net"
sudo mknod -m 600 "$stage/dev/console" c 5 1
sudo mknod -m 666 "$stage/dev/null" c 1 3
sudo mknod -m 600 "$stage/dev/ttyS0" c 4 64
sudo mknod -m 600 "$stage/dev/sda" b 8 0
sudo mknod -m 600 "$stage/dev/sda1" b 8 1
# Modern Unix98 PTYs resolve /dev/ptmx through the mounted devpts instance.
# A static 5:2 node reached the listener on hardware but telnetd then reported
# "can't find free pty".
ln -s pts/ptmx "$stage/dev/ptmx"
test -L "$stage/dev/ptmx"
test "$(readlink "$stage/dev/ptmx")" = pts/ptmx
archive="$repo_root/out/mini-os/openwrt-2025/rootfs.tar.gz"
archive_sha=f442b9d7e7f93c39aa7ad57812ce0f42f43d81f08742f3fd4820be4c5b0eda97
printf '%s  %s\n' "$archive_sha" "$archive" | sha256sum -c -
expected_rootfs_manifest="$stage/etc/nslu2-expected-rootfs.sha256"
: > "$expected_rootfs_manifest"
for expected_path in \
  bin/busybox \
  bin/ubus \
  sbin/init \
  sbin/procd \
  sbin/ubusd \
  sbin/netifd \
  lib/libc.so \
  etc/preinit \
  etc/inittab \
  etc/init.d/boot \
  etc/init.d/network \
  lib/functions.sh \
  lib/functions/preinit.sh \
  lib/functions/system.sh \
  lib/preinit/99_10_run_init \
  lib/netifd/proto/dhcp.sh \
  lib/netifd/dhcp.script \
  lib/modules/6.12.33/modules.builtin \
  etc/apk/arch \
  lib/apk/db/installed \
  lib/firmware/NPE-B \
  bin/config_generate \
  etc/board.d/02_network \
  etc/openwrt_release; do
  archive_entry="$(
    tar -tzf "$archive" |
      awk -v path="$expected_path" \
        '$0==path || $0=="./" path { found=$0 } END { print found }'
  )"
  test -n "$archive_entry"
  expected_digest="$(tar -xOzf "$archive" "$archive_entry" | sha256sum | cut -d ' ' -f 1)"
  test "${#expected_digest}" -eq 64
  printf '%s  %s\n' "$expected_digest" "$expected_path" >> "$expected_rootfs_manifest"
done
test "$(wc -l < "$expected_rootfs_manifest")" -eq 24
firmware_entry="$(tar -tzf "$archive" | awk '$0=="./lib/firmware/NPE-B" || $0=="lib/firmware/NPE-B" { found=$0 } END { print found }')"
test -n "$firmware_entry"
tar -xOzf "$archive" "$firmware_entry" > "$stage/lib/firmware/NPE-B"
test -s "$stage/lib/firmware/NPE-B"
sha256sum "$stage/lib/firmware/NPE-B" > "$out/npe-b.sha256"
chmod 1777 "$stage/tmp"
test -x "$stage/sbin/init"
test -x "$stage/sbin/read-factory-mac"
test -x "$stage/sbin/wait-crng"
test -x "$stage/sbin/nslu2-test-ram"
test -x "$stage/sbin/nslu2-test"
test -x "$stage/sbin/nslu2-buttond"
test -x "$stage/sbin/nslu2-shutdown"
test -s "$stage/etc/nslu2-expected-rootfs.sha256"
test "$(wc -l < "$stage/etc/nslu2-expected-rootfs.sha256")" -eq 24
sh -n "$stage/sbin/nslu2-test-ram"
sh -n "$stage/sbin/nslu2-test"
sh -n "$stage/sbin/nslu2-shutdown"
NSLU2_TEST_MTD_FLAGS_SELFTEST=1 sh "$stage/sbin/nslu2-test-ram" \
  | grep -Fxq 'NSLU2_MTD_FLAGS_SELFTEST_OK'
python3 "$repo_root/scripts/validate-diagnostic-suite.py" \
  "$stage/sbin/nslu2-test-ram" "$stage/sbin/nslu2-test"
python3 "$repo_root/scripts/validate-inspection-helper.py" \
  "$stage/sbin/inspect-usb-readonly" \
  "$stage/etc/nslu2-expected-rootfs.sha256"
test "$(grep -Fc '/sbin/nslu2-test-ram' "$stage/sbin/init")" -eq 1
! grep -Fq '/sbin/nslu2-test disk' "$stage/sbin/init"
! grep -Fq '/sbin/nslu2-test all' "$stage/sbin/init"
! grep -Fq '/sbin/nslu2-test campaign' "$stage/sbin/init"
! grep -Fq '/sbin/inspect-usb-readonly' "$stage/sbin/init"
test "$(grep -Fc '/sbin/nslu2-test-ram' "$stage/sbin/nslu2-test")" -eq 1
test "$(grep -Fc '/sbin/inspect-usb-readonly' "$stage/sbin/nslu2-test")" -eq 1
grep -Fq 'disk --confirm-readonly' "$stage/sbin/nslu2-test"
grep -Fq 'all --confirm-readonly' "$stage/sbin/nslu2-test"
grep -Fq 'campaign --confirm-readonly' "$stage/sbin/nslu2-test"
grep -Fq 'NSLU2_TEST_ATTESTATION_READY: schema=1' "$stage/sbin/init"
grep -Fq 'NSLU2_TEST_REUSE: suite=ram' "$stage/sbin/nslu2-test"
grep -Fq 'NSLU2_CAMPAIGN_SUMMARY: schema=1' "$stage/sbin/nslu2-test"
grep -Fq 'NSLU2_USB_TOPOLOGY:' "$stage/sbin/inspect-usb-readonly"
grep -Fq 'NSLU2_USB_GEOMETRY_OK:' "$stage/sbin/inspect-usb-readonly"
grep -Fq 'NSLU2_USB_ZERO_WRITES_OK:' "$stage/sbin/inspect-usb-readonly"
for marker in \
  'NSLU2_TEST_BEGIN: suite=ram' \
  'NSLU2_TEST_PASS: ram.' \
  'NSLU2_TEST_FAIL: ram.' \
  'NSLU2_TEST_WARN: ram.' \
  'NSLU2_TEST_INFO: ram.' \
  'NSLU2_MTD_POLICY:' \
  'NSLU2_TEST_RESULT: suite=ram' \
  'NSLU2_TEST_COMPLETE: suite=ram' \
  'NSLU2_TEST_FAILED: suite=ram'; do
  grep -Fq "$marker" "$stage/sbin/nslu2-test-ram"
done
for forbidden_path in /dev/sd /dev/mtd; do
  ! grep -Fq "$forbidden_path" "$stage/sbin/nslu2-test-ram"
done
! grep -Fq '/sbin/inspect-usb-readonly' "$stage/sbin/nslu2-test-ram"
for forbidden_command in \
  mount umount blockdev blkid dd mknod mdev fdisk sfdisk mkfs fsck \
  flash_erase nandwrite chroot pivot_root switch_root reboot poweroff halt; do
  ! sed '/^[[:space:]]*#/d' "$stage/sbin/nslu2-test-ram" \
    | grep -Eq "^[[:space:]]*${forbidden_command}([[:space:]]|$)"
done
! grep -Fq -- '--setrw' "$stage/sbin/nslu2-test-ram"
! grep -Fq -- '--setrw' "$stage/sbin/nslu2-test"
! grep -Eq 'mount[[:space:]]+-o[[:space:]]+.*(^|,)rw(,|[[:space:]]|$)' \
  "$stage/sbin/nslu2-test"
grep -Fxq "trap 'shutdown_request halt' USR1" "$stage/sbin/init"
grep -Fxq "trap 'shutdown_request poweroff' USR2" "$stage/sbin/init"
grep -Fxq "trap 'shutdown_request reboot' TERM" "$stage/sbin/init"
grep -Fq 'umount /mnt/usb' "$stage/sbin/nslu2-shutdown"
grep -Fq '/sbin/halt -f' "$stage/sbin/nslu2-shutdown"
grep -Fq '/sbin/poweroff -f' "$stage/sbin/nslu2-shutdown"
grep -Fq '/sbin/reboot -f' "$stage/sbin/nslu2-shutdown"
! grep -Eq 'umount[[:space:]]+-(f|l)' "$stage/sbin/nslu2-shutdown"
! grep -Fq -- '--setrw' "$stage/sbin/nslu2-shutdown"
! grep -Fq '/dev/mtd' "$stage/sbin/nslu2-shutdown"
test -c "$stage/dev/console"
test -b "$stage/dev/sda"
test -b "$stage/dev/sda1"
test "$(stat -c '%t:%T' "$stage/dev/sda")" = 8:0
test "$(stat -c '%t:%T' "$stage/dev/sda1")" = 8:1
test -d "$stage/mnt/usb"
test -x "$stage/sbin/inspect-usb-readonly"

cp "$src/busybox" "$out/busybox"
cp "$src/.config" "$out/busybox.config"
tar --sort=name --mtime='@0' --owner=0 --group=0 --numeric-owner \
  -czf "$out/mini-rootfs.tar.gz" -C "$stage" .

# QEMU user mode validates the ARM big-endian binary and login script, but its
# multi-process PTY path crashes after Telnet negotiation. Build the same
# BusyBox source/config natively so CI can exercise the complete PTY-backed
# Telnet session against the exact rootfs layout and scripts.
native_src="$work/busybox-native"
mkdir -p "$native_src"
tar -xf "$work/$busybox_file" -C "$native_src" --strip-components=1
cp "$src/.config" "$native_src/.config"
(
  cd "$native_src"
  make oldconfig < <(yes '' 2>/dev/null)
  grep -Fxq 'CONFIG_FEATURE_DEVPTS=y' .config
  make -j2 busybox
)
cp "$native_src/busybox" "$out/busybox-native-pty-test"
file "$out/busybox-native-pty-test" | grep -Eq 'x86-64|x86_64'

{
  printf 'Toolchain: %s\n' "$toolchain_url"
  printf 'Toolchain SHA-256: %s\n' "$toolchain_sha"
  printf 'BusyBox source: %s\n' "$busybox_url"
  printf 'BusyBox source SHA-256: %s\n' "$busybox_sha"
  printf 'Published NSLU2 rootfs SHA-256: %s\n' "$archive_sha"
  printf 'NPE-B firmware source: %s in %s\n' "$firmware_entry" "$archive"
  cat "$out/npe-b.sha256"
  printf 'Compiler: '
  "$compiler" --version | head -n 1
  printf 'Machine: '
  "$compiler" -dumpmachine
  file "$out/busybox"
  stat -c '%n %s bytes' \
    "$out/busybox" \
    "$out/busybox-native-pty-test" \
    "$out/nslu2-buttond" \
    "$out/nslu2-buttond-native-test" \
    "$out/mini-rootfs.tar.gz"
  (cd "$out" && sha256sum \
    busybox \
    busybox-native-pty-test \
    busybox.config \
    nslu2-buttond \
    nslu2-buttond-native-test \
    mini-rootfs.tar.gz)
} > "$out/manifest.txt"
cat "$out/manifest.txt"
grep -E 'Class:|Data:|Machine:|Entry point address:' "$out/elf-header.txt"
grep -E 'Class:|Data:|Machine:|Entry point address:' \
  "$out/nslu2-buttond-elf-header.txt"
