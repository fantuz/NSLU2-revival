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

(
  cd "$work_dir"
  make ARCH=arm openwrt-nslu2-armeb_config
  make ARCH=arm \
    CROSS_COMPILE=arm-linux-gnueabi- \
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

cp "$work_dir/apex" "$work_dir/apex.bin" "$work_dir/.config" "$out_dir/"

{
  printf 'APEX source: https://github.com/linusw/apex\n'
  printf 'APEX revision: %s\n' "$source_sha"
  printf 'APEX config: openwrt-nslu2-armeb_config\n'
  printf 'Toolchain: '
  arm-linux-gnueabi-gcc --version | head -n 1
  file "$out_dir/apex" "$out_dir/apex.bin"
  stat -c '%n %s bytes' "$out_dir/apex" "$out_dir/apex.bin"
  (cd "$out_dir" && sha256sum apex apex.bin .config)
} > "$out_dir/manifest.txt"

cat "$out_dir/manifest.txt"
