#!/usr/bin/env bash
# Opt in a separate pinned OpenWrt tree to the NSLU2 factory-MAC profile.
# This deliberately refuses a dirty tree so the reproducible baseline checkout
# cannot be silently converted in place.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
profile_root="$repo_root/profiles/factory-mac"
openwrt_dir="${1:-}"
expected_openwrt="8e9e284c88457c131d172d5bf57aa2b176affc64"

if [[ -z "$openwrt_dir" ]]; then
	echo "usage: $0 /path/to/separate/pinned-openwrt-checkout" >&2
	exit 2
fi
if [[ ! -d "$openwrt_dir/.git" ]]; then
	echo "not an OpenWrt git checkout: $openwrt_dir" >&2
	exit 2
fi

actual_openwrt="$(git -C "$openwrt_dir" rev-parse HEAD)"
if [[ "$actual_openwrt" != "$expected_openwrt" ]]; then
	echo "OpenWrt checkout is $actual_openwrt, expected $expected_openwrt" >&2
	exit 2
fi
if [[ -n "$(git -C "$openwrt_dir" status --porcelain --untracked-files=all)" ]]; then
	echo "OpenWrt checkout is not clean; use a separate clean checkout" >&2
	exit 2
fi

board_dst="$openwrt_dir/files/etc/board.d/03_nslu2_factory_mac"
helper_dst="$openwrt_dir/files/lib/functions/nslu2-factory-mac.sh"
for destination in "$board_dst" "$helper_dst"; do
	if [[ -e "$destination" || -L "$destination" ]]; then
		echo "refusing to replace existing overlay path: $destination" >&2
		exit 2
	fi
done

git -C "$openwrt_dir" apply --check "$profile_root/openwrt-kernel.patch"
git -C "$openwrt_dir" apply "$profile_root/openwrt-kernel.patch"

install -D -m 0755 +	"$profile_root/files/etc/board.d/03_nslu2_factory_mac" "$board_dst"
install -D -m 0644 +	"$profile_root/files/lib/functions/nslu2-factory-mac.sh" "$helper_dst"

echo "Applied optional NSLU2 factory-MAC profile to $openwrt_dir"
echo "The checkout is intentionally dirty; do not use it for the baseline build."

