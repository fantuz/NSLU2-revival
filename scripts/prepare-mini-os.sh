#!/usr/bin/env bash
set -euo pipefail

# Fetch and inspect published NSLU2 test inputs. This script does not flash or
# boot a device. Outputs under out/ are intentionally excluded from Git.

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
kind="${1:-}"

fetch() {
  curl --fail --location --retry 3 --silent --show-error --output "$2" "$1"
}

case "$kind" in
  netbsd)
    base=https://cdn.netbsd.org/pub/NetBSD/NetBSD-10.2/evbarm-earmv5eb/binary/kernel
    out="$repo_root/out/mini-os/netbsd-10.2"
    mkdir -p "$out"
    fetch "$base/SHA512" "$out/SHA512"
    fetch "$base/netbsd-NSLU2.bin.gz" "$out/netbsd-NSLU2.bin.gz"
    expected="$(awk '$1 == "SHA512" && $2 == "(netbsd-NSLU2.bin.gz)" && $3 == "=" { print $4; exit }' "$out/SHA512")"
    [[ "$expected" =~ ^[0-9a-fA-F]{128}$ ]] || { echo 'Missing NetBSD release checksum' >&2; exit 1; }
    printf '%s  %s\n' "$expected" "$out/netbsd-NSLU2.bin.gz" | sha512sum -c -
    gzip -dc "$out/netbsd-NSLU2.bin.gz" > "$out/netbsd-NSLU2.bin"
    test -s "$out/netbsd-NSLU2.bin"
    {
      printf 'Source: %s\n' "$base/netbsd-NSLU2.bin.gz"
      printf 'Release checksum: %s\n' "$expected"
      stat -c '%n %s bytes' "$out/netbsd-NSLU2.bin.gz" "$out/netbsd-NSLU2.bin"
      (cd "$out" && sha256sum netbsd-NSLU2.bin.gz netbsd-NSLU2.bin)
      file "$out/netbsd-NSLU2.bin"
    } > "$out/manifest.txt"
    cat "$out/manifest.txt"
    ;;
  openwrt)
    base=https://dflund.se/~triad/krad/linksys-nslu2
    slug_sha=6ffeea6a003e522200170da4e431cf1009d3b0d2
    out="$repo_root/out/mini-os/openwrt-2025"
    mkdir -p "$out"
    fetch "$base/openwrt-ixp4xx-generic-linksys_nslu2-squashfs-factory.bin" "$out/factory.bin"
    fetch "$base/openwrt-ixp4xx-generic-linksys_nslu2-rootfs.tar.gz" "$out/rootfs.tar.gz"
    fetch "https://raw.githubusercontent.com/openwrt/openwrt/$slug_sha/scripts/slugimage.pl" "$out/slugimage.pl"
    perl -c "$out/slugimage.pl"
    # slugimage also emits default RedBoot/SysConf/Trailer files; keep all of
    # them in the ignored output directory, never in the repository root.
    (
      cd "$out"
      perl ./slugimage.pl -u -i factory.bin \
        -L apex-from-factory.bin -k openwrt-raw-kernel.bin
    )
    test -s "$out/apex-from-factory.bin"
    test -s "$out/openwrt-raw-kernel.bin"
    gzip -t "$out/rootfs.tar.gz"
    {
      printf 'Published image and rootfs: %s/\n' "$base"
      printf 'Unpack tool: OpenWrt %s scripts/slugimage.pl\n' "$slug_sha"
      stat -c '%n %s bytes' "$out/factory.bin" "$out/rootfs.tar.gz" "$out/apex-from-factory.bin" "$out/openwrt-raw-kernel.bin"
      (cd "$out" && sha256sum factory.bin rootfs.tar.gz slugimage.pl apex-from-factory.bin openwrt-raw-kernel.bin)
      file "$out/apex-from-factory.bin" "$out/openwrt-raw-kernel.bin"
    } > "$out/manifest.txt"
    cat "$out/manifest.txt"
    ;;
  *)
    echo 'Usage: bash scripts/prepare-mini-os.sh netbsd|openwrt' >&2
    exit 2
    ;;
esac
