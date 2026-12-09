#!/usr/bin/env bash
set -euo pipefail

# Experimental LED-observable USB root filesystem for the published 2025
# NSLU2 OpenWrt kernel. No existing key or device is modified here.

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
out="$repo_root/out/mini-rootfs"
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
  for option in STATIC LFS ASH SH_IS_ASH MOUNT CAT ECHO UNAME SLEEP LS DMESG SETSID; do
    sed -i "/^CONFIG_${option}=/d; /^# CONFIG_${option} is not set$/d" .config
    printf 'CONFIG_%s=y\n' "$option" >> .config
  done
  sed -i '/^CONFIG_SH_IS_NONE=/d; /^# CONFIG_SH_IS_NONE is not set$/d' .config
  make ARCH=arm CROSS_COMPILE="$prefix" oldconfig < <(yes '' 2>/dev/null)
  grep -Fxq 'CONFIG_STATIC=y' .config
  grep -Fxq 'CONFIG_LFS=y' .config
  grep -Fxq 'CONFIG_ASH=y' .config
  grep -Fxq 'CONFIG_SH_IS_ASH=y' .config
  grep -Fxq 'CONFIG_MOUNT=y' .config
  grep -Fxq 'CONFIG_CAT=y' .config
  grep -Fxq 'CONFIG_ECHO=y' .config
  grep -Fxq 'CONFIG_UNAME=y' .config
  grep -Fxq 'CONFIG_SLEEP=y' .config
  grep -Fxq 'CONFIG_LS=y' .config
  grep -Fxq 'CONFIG_DMESG=y' .config
  grep -Fxq 'CONFIG_SETSID=y' .config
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

stage="$work/rootfs"
mkdir -p "$stage/sbin" "$stage/etc" "$stage/dev" "$stage/proc" "$stage/sys" "$stage/tmp" "$stage/root"
rm -f "$stage/sbin/init"
cat > "$stage/sbin/init" <<'EOF'
#!/bin/sh
export PATH=/bin:/sbin:/usr/bin:/usr/sbin
mount -t proc proc /proc
mount -t sysfs sysfs /sys
# Signal before opening /dev/console: the visible marker must survive a
# missing console or devtmpfs. The Linux device tree defines these names.
echo none 2>/dev/null > /sys/class/leds/nslu2:red:status/trigger || :
echo 1 2>/dev/null > /sys/class/leds/nslu2:red:status/brightness || :
for led in nslu2:green:disk-1 nslu2:green:disk-2; do
  echo none 2>/dev/null > "/sys/class/leds/$led/trigger" || :
  echo 1 2>/dev/null > "/sys/class/leds/$led/brightness" || :
done
# This probe needs no persistent writes after startup; flush and try to
# remount the USB root read-only to make a later forced stop less disruptive.
mount -o remount,ro / 2>/dev/null || :
mount -t devtmpfs devtmpfs /dev 2>/dev/null || :
# Keep PID 1 alive without repeatedly spawning a shell if serial input closes.
# /dev/console is suitable for boot messages, but not an interactive tty.
exec </dev/null >/dev/console 2>&1
# Keep the accepted request out of this banner so serial feedback cannot
# accidentally open a shell. A quiet console is expected while waiting.
echo 'NSLU2_SERIAL_READY_V2: waiting for serial command'
export PS1='NSLU2# '
while :; do
  if IFS= read -r request </dev/ttyS0; then
    # This minimal BusyBox has no external '[' applet; case is an ash keyword.
    case "$request" in
      shell)
        /bin/busybox setsid /bin/sh -c 'exec /bin/sh -i </dev/ttyS0 >/dev/ttyS0 2>&1'
        echo 'NSLU2_SERIAL_READY_V2: waiting for serial command'
        ;;
      *)
        # Serial noise or reflected output must not produce an error flood.
        sleep 1
        ;;
    esac
  else
    # A disconnected or unavailable serial input must not spin or reboot.
    sleep 30
  fi
done
EOF
chmod 0755 "$stage/sbin/init"
sh -n "$stage/sbin/init"
sudo mknod -m 600 "$stage/dev/console" c 5 1
sudo mknod -m 666 "$stage/dev/null" c 1 3
sudo mknod -m 600 "$stage/dev/ttyS0" c 4 64
chmod 1777 "$stage/tmp"
test -x "$stage/sbin/init"
test -c "$stage/dev/console"

cp "$src/busybox" "$out/busybox"
cp "$src/.config" "$out/busybox.config"
tar --sort=name --mtime='@0' --owner=0 --group=0 --numeric-owner \
  -czf "$out/mini-rootfs.tar.gz" -C "$stage" .

{
  printf 'Toolchain: %s\n' "$toolchain_url"
  printf 'Toolchain SHA-256: %s\n' "$toolchain_sha"
  printf 'BusyBox source: %s\n' "$busybox_url"
  printf 'BusyBox source SHA-256: %s\n' "$busybox_sha"
  printf 'Compiler: '
  "$compiler" --version | head -n 1
  printf 'Machine: '
  "$compiler" -dumpmachine
  file "$out/busybox"
  stat -c '%n %s bytes' "$out/busybox" "$out/mini-rootfs.tar.gz"
  (cd "$out" && sha256sum busybox busybox.config mini-rootfs.tar.gz)
} > "$out/manifest.txt"
cat "$out/manifest.txt"
grep -E 'Class:|Data:|Machine:|Entry point address:' "$out/elf-header.txt"
