#!/bin/sh

# Accept only a canonical, globally administered unicast EUI-48 address.
# mtd_get_mac_binary emits lowercase canonical text; refusing other forms
# makes a short/corrupt RedBoot read fail closed instead of being normalized.
nslu2_factory_mac_is_valid() {
	local mac="${1:-}"
	local first_octet

	case "$mac" in
	[0-9a-f][0-9a-f]:[0-9a-f][0-9a-f]:[0-9a-f][0-9a-f]:[0-9a-f][0-9a-f]:[0-9a-f][0-9a-f]:[0-9a-f][0-9a-f])
		;;
	*)
		return 1
		;;
	esac

	case "$mac" in
	00:00:00:00:00:00|ff:ff:ff:ff:ff:ff)
		return 1
		;;
	esac

	first_octet="${mac%%:*}"
	[ "$((0x$first_octet & 3))" -eq 0 ]
}

