#!/usr/bin/env bash
# Reproduce the pinned, untrimmed OpenWrt 6.18.66 NSLU2 kernel baseline.
# The only boot artifact emitted is a raw RAM/TFTP candidate. Never flash it.
set -euo pipefail
umask 022

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
lock_file="$repo_root/kernel/openwrt-6.18.66/source.lock"
seed_file="$repo_root/kernel/openwrt-6.18.66/openwrt.seed.config"
work_dir="${1:-$repo_root/.work/openwrt-6.18.66}"
out_dir="${2:-$repo_root/out/openwrt-6.18-baseline}"
jobs="${JOBS:-2}"

if [[ -L "$out_dir" ]]; then
    echo "Output path must not be a symbolic link: $out_dir" >&2
    exit 2
fi
if [[ -e "$out_dir" ]]; then
    [[ -d "$out_dir" ]] || { echo "Output path is not a directory: $out_dir" >&2; exit 2; }
    if find "$out_dir" -mindepth 1 -print -quit | grep -q .; then
        echo "Output directory is not empty; refusing to mix stale artifacts: $out_dir" >&2
        exit 2
    fi
fi

for command in git make python3 sha256sum fdtget cksum; do
    command -v "$command" >/dev/null || {
        echo "Missing required command: $command" >&2
        exit 2
    }
done

# The lock is maintained in this repository and contains only literal values.
# shellcheck disable=SC1090
source "$lock_file"

required_lock_values=(
    OPENWRT_REPOSITORY OPENWRT_COMMIT OPENWRT_KERNEL_PATCHVER
    OPENWRT_KERNEL_VERSION OPENWRT_KERNEL_SHA256 OPENWRT_GCC_VERSION
    OPENWRT_KERNEL_BUILD_USER OPENWRT_KERNEL_BUILD_HOST
    OPENWRT_TARGET OPENWRT_SUBTARGET OPENWRT_DEVICE
)
for name in "${required_lock_values[@]}"; do
    [[ -n "${!name:-}" ]] || { echo "source.lock omits $name" >&2; exit 2; }
done
[[ "$OPENWRT_COMMIT" =~ ^[0-9a-f]{40}$ ]] || { echo "Invalid OpenWrt commit" >&2; exit 2; }
[[ "$OPENWRT_KERNEL_SHA256" =~ ^[0-9a-f]{64}$ ]] || { echo "Invalid kernel hash" >&2; exit 2; }
[[ "$OPENWRT_TARGET/$OPENWRT_SUBTARGET/$OPENWRT_DEVICE" == "ixp4xx/generic/linksys_nslu2" ]] || {
    echo "This script packages only ixp4xx/generic/linksys_nslu2" >&2
    exit 2
}
[[ "$OPENWRT_KERNEL_BUILD_USER" =~ ^[A-Za-z0-9._-]+$ ]] || {
    echo "Invalid pinned kernel build user" >&2
    exit 2
}
[[ "$OPENWRT_KERNEL_BUILD_HOST" =~ ^[A-Za-z0-9._-]+$ ]] || {
    echo "Invalid pinned kernel build host" >&2
    exit 2
}
export KBUILD_BUILD_USER="$OPENWRT_KERNEL_BUILD_USER"
export KBUILD_BUILD_HOST="$OPENWRT_KERNEL_BUILD_HOST"

if [[ ! -e "$work_dir" ]]; then
    mkdir -p "$work_dir"
    git -C "$work_dir" init
    git -C "$work_dir" remote add origin "$OPENWRT_REPOSITORY"
    git -C "$work_dir" fetch --depth=1 origin "$OPENWRT_COMMIT"
    git -C "$work_dir" checkout --detach FETCH_HEAD
elif [[ -d "$work_dir/.git" ]]; then
    actual_commit="$(git -C "$work_dir" rev-parse HEAD)"
    [[ "$actual_commit" == "$OPENWRT_COMMIT" ]] || {
        echo "Existing work tree is $actual_commit, expected $OPENWRT_COMMIT" >&2
        exit 2
    }
    [[ -z "$(git -C "$work_dir" status --porcelain --untracked-files=all)" ]] || {
        echo "Existing OpenWrt work tree has changes or untracked files; refusing to build it" >&2
        exit 2
    }
else
    echo "Work path exists but is not an OpenWrt git checkout: $work_dir" >&2
    exit 2
fi

kernel_release_suffix="${OPENWRT_KERNEL_VERSION#"$OPENWRT_KERNEL_PATCHVER"}"
[[ "$(git -C "$work_dir" rev-parse HEAD)" == "$OPENWRT_COMMIT" ]]
require_source_line() {
    local expected="$1" path="$2" label="$3"
    grep -Fqx "$expected" "$path" || {
        echo "Pinned-source assertion failed ($label): expected exact line: $expected" >&2
        exit 3
    }
}
require_source_text() {
    local expected="$1" path="$2" label="$3"
    grep -Fq "$expected" "$path" || {
        echo "Pinned-source assertion failed ($label): expected text: $expected" >&2
        exit 3
    }
}
require_source_line "KERNEL_PATCHVER:=$OPENWRT_KERNEL_PATCHVER" \
    "$work_dir/target/linux/ixp4xx/Makefile" "ixp4xx kernel series"
require_source_line "LINUX_VERSION-$OPENWRT_KERNEL_PATCHVER = $kernel_release_suffix" \
    "$work_dir/target/linux/generic/kernel-$OPENWRT_KERNEL_PATCHVER" "kernel version"
require_source_line "LINUX_KERNEL_HASH-$OPENWRT_KERNEL_VERSION = $OPENWRT_KERNEL_SHA256" \
    "$work_dir/target/linux/generic/kernel-$OPENWRT_KERNEL_PATCHVER" "kernel tarball SHA-256"
require_source_text "default \"$OPENWRT_GCC_VERSION\"" \
    "$work_dir/toolchain/gcc/Config.version" "default GCC version"
require_source_text 'define Device/linksys_nslu2' \
    "$work_dir/target/linux/ixp4xx/image/Makefile" "NSLU2 profile"
require_source_text 'KERNEL := kernel-bin | append-dtb' \
    "$work_dir/target/linux/ixp4xx/image/Makefile" "appended-DTB pipeline"

cp "$seed_file" "$work_dir/.config"
make -C "$work_dir" defconfig

assert_config() {
    grep -Fqx "$1" "$work_dir/.config" || {
        echo "OpenWrt effective config assertion failed: $1" >&2
        exit 3
    }
}
assert_config 'CONFIG_TARGET_ixp4xx=y'
assert_config 'CONFIG_TARGET_ixp4xx_generic=y'
assert_config 'CONFIG_TARGET_ixp4xx_generic_DEVICE_linksys_nslu2=y'
assert_config 'CONFIG_TARGET_BOARD="ixp4xx"'
assert_config 'CONFIG_TARGET_SUBTARGET="generic"'
assert_config 'CONFIG_TARGET_PROFILE="DEVICE_linksys_nslu2"'
assert_config "CONFIG_KERNEL_BUILD_USER=\"$OPENWRT_KERNEL_BUILD_USER\""
assert_config "CONFIG_KERNEL_BUILD_DOMAIN=\"$OPENWRT_KERNEL_BUILD_HOST\""

make -C "$work_dir" -j"$jobs" download
make -C "$work_dir" -j"$jobs" BUILD_LOG=1 tools/install
make -C "$work_dir" -j"$jobs" BUILD_LOG=1 toolchain/install
make -C "$work_dir" -j"$jobs" BUILD_LOG=1 V=s target/linux/compile

mapfile -t kernel_dirs < <(find "$work_dir/build_dir" -type d \
    -path "*/linux-ixp4xx_generic/linux-$OPENWRT_KERNEL_VERSION" -print)
[[ "${#kernel_dirs[@]}" -eq 1 ]] || {
    printf 'Expected one Linux build tree, found: %s\n' "${kernel_dirs[*]:-none}" >&2
    exit 4
}
kernel_dir="${kernel_dirs[0]}"
zimage="$kernel_dir/arch/arm/boot/zImage"
dtb="$kernel_dir/arch/arm/boot/dts/intel/ixp/intel-ixp42x-linksys-nslu2.dtb"
kernel_config="$kernel_dir/.config"
compiler_header="$kernel_dir/include/generated/compile.h"
kernel_release_file="$kernel_dir/include/config/kernel.release"
for path in "$zimage" "$dtb" "$kernel_config" "$compiler_header" "$kernel_release_file"; do
    [[ -s "$path" ]] || { echo "Missing build output: $path" >&2; exit 4; }
done
[[ "$(cat "$kernel_release_file")" == "$OPENWRT_KERNEL_VERSION" ]] || {
    echo "Built kernel release differs from pinned $OPENWRT_KERNEL_VERSION" >&2
    exit 4
}

mkdir -p "$out_dir/config"
cp "$lock_file" "$out_dir/source.lock"
cp "$seed_file" "$out_dir/config/openwrt.seed.config"
cp "$work_dir/.config" "$out_dir/config/openwrt.effective.config"
cp "$kernel_config" "$out_dir/config/kernel.effective.config"
cp "$work_dir/target/linux/ixp4xx/config-$OPENWRT_KERNEL_PATCHVER" \
    "$out_dir/config/openwrt.ixp4xx.config-$OPENWRT_KERNEL_PATCHVER"
(cd "$work_dir" && ./scripts/diffconfig.sh) > "$out_dir/config/openwrt.diffconfig"
git -C "$work_dir" show -s --format=fuller "$OPENWRT_COMMIT" > "$out_dir/openwrt-source-commit.txt"

python3 "$repo_root/scripts/package-openwrt-kernel.py" \
    --zimage "$zimage" \
    --dtb "$dtb" \
    --kernel-config "$kernel_config" \
    --compiler-header "$compiler_header" \
    --kernel-release "$kernel_release_file" \
    --source-lock "$lock_file" \
    --out-dir "$out_dir" \
    --kernel-version "$OPENWRT_KERNEL_VERSION" \
    --gcc-version "$OPENWRT_GCC_VERSION" \
    --build-user "$OPENWRT_KERNEL_BUILD_USER" \
    --build-host "$OPENWRT_KERNEL_BUILD_HOST" \
    --openwrt-commit "$OPENWRT_COMMIT"

(cd "$out_dir" && sha256sum -c sha256.txt)
echo "Built a RAM/TFTP-only NSLU2 candidate in $out_dir"
echo "Do not flash nslu2-openwrt-$OPENWRT_KERNEL_VERSION-raw-kernel.bin."
