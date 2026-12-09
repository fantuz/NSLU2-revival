#!/bin/sh
set -eu

repo_root="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
. "$repo_root/profiles/factory-mac/files/lib/functions/nslu2-factory-mac.sh"

expect_valid() {
	nslu2_factory_mac_is_valid "$1" || {
		echo "expected valid factory MAC: $1" >&2
		exit 1
	}
}

expect_invalid() {
	if nslu2_factory_mac_is_valid "$1"; then
		echo "expected invalid factory MAC: $1" >&2
		exit 1
	fi
}

expect_valid "00:14:bf:62:ce:c2"
expect_valid "04:00:00:00:00:01"

expect_invalid ""
expect_invalid "00:14:bf:62:ce"
expect_invalid "00:14:bf:62:ce:c2:00"
expect_invalid "00-14-bf-62-ce-c2"
expect_invalid "00:14:BF:62:CE:C2"
expect_invalid "00:00:00:00:00:00"
expect_invalid "ff:ff:ff:ff:ff:ff"
expect_invalid "01:14:bf:62:ce:c2"
expect_invalid "02:14:bf:62:ce:c2"
expect_invalid "03:14:bf:62:ce:c2"
expect_invalid "gg:14:bf:62:ce:c2"

echo "NSLU2 factory-MAC validation cases passed"

