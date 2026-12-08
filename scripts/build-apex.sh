#!/usr/bin/env bash
set -euo pipefail

# Experimental standalone build of OpenWrt's pinned NSLU2 APEX source.
# This produces a loader binary for inspection, not a flashable firmware image.

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source_sha=483e18aa133d5e25866570c29b124530b2d1e0d3
work_dir="${APEX_WORK_DIR:-${TMPDIR:-/tmp}/nslu2-apex-${source_sha:0:12}}"
out_dir="${repo_root}/out/apex-nslu2"

mkdir -p "$out_dir"

if [[ ! -d "$work_dir/.git" ]]; then
  git clone https://github.com/linusw/apex.git "$work_dir"
fi
git -C "$work_dir" fetch origin "$source_sha"
git -C "$work_dir" checkout --detach "$source_sha"
test "$(git -C "$work_dir" rev-parse HEAD)" = "$source_sha"
build_epoch="$(git -C "$work_dir" show -s --format=%ct HEAD)"
build_date="$(date -u --date="@$build_epoch" '+%Y.%b.%d-%R:%S')"

(
  cd "$work_dir"
  make ARCH=arm openwrt-nslu2-armeb_config
  make ARCH=arm \
    CROSS_COMPILE=arm-linux-gnueabi- \
    BUILDDATE="$build_date" \
    KBUILD_HAVE_NLS=no \
    KCFLAGS='-std=gnu17 -mbig-endian -fno-pie' \
    KAFLAGS=-mbig-endian \
    LDFLAGS=-EB \
    clean all
) 2>&1 | tee "$out_dir/build.log"

arm-linux-gnueabi-readelf -h "$work_dir/apex" > "$out_dir/elf-header.txt"
grep -Eq 'Data:.*big endian' "$out_dir/elf-header.txt"
grep -Eq 'Machine:.*ARM' "$out_dir/elf-header.txt"
test -s "$work_dir/apex.bin"
grep -Fxq 'CONFIG_MACH_NSLU2=y' "$work_dir/.config"
grep -Fxq 'CONFIG_BIGENDIAN=y' "$work_dir/.config"
grep -Fxq 'CONFIG_NOR_BANK0_LENGTH=0x00800000' "$work_dir/.config"
grep -Fxq 'CONFIG_SDRAM_BANK_LENGTH=0x02000000' "$work_dir/.config"

cp "$work_dir/apex" "$work_dir/apex.bin" "$out_dir/"
cp "$work_dir/.config" "$out_dir/apex.config"

{
  printf 'APEX source: https://github.com/linusw/apex\n'
  printf 'APEX revision: %s\n' "$source_sha"
  printf 'APEX config: openwrt-nslu2-armeb_config\n'
  printf 'Build date (source commit): %s\n' "$build_date"
  printf 'Toolchain: '
  arm-linux-gnueabi-gcc --version | head -n 1
  file "$out_dir/apex" "$out_dir/apex.bin"
  stat -c '%n %s bytes' "$out_dir/apex" "$out_dir/apex.bin"
  (cd "$out_dir" && sha256sum apex apex.bin apex.config)
} > "$out_dir/manifest.txt"

cat "$out_dir/manifest.txt"
grep -E 'Class:|Data:|Machine:|Entry point address:' "$out_dir/elf-header.txt"
