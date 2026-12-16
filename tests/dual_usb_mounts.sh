#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Disposable hosted CI only. All mounts are private and loop devices autoclear.
set -euo pipefail
if [[ $# != 0 || $EUID == 0 || ${GITHUB_ACTIONS:-} != true ||
      ${RUNNER_ENVIRONMENT:-} != github-hosted || ${RUNNER_OS:-} != Linux ]]; then
    echo 'Run without arguments as the unprivileged GitHub-hosted Linux runner.' >&2
    exit 1
fi
export LC_ALL=C
umask 077
tmp=$(mktemp -d /tmp/nslu2-copy.XXXXXXXX)
# Only the unprivileged parent cleans files, outside the private namespace.
trap 'find "$tmp" -xdev -depth -delete' EXIT
mkdir "$tmp"/{source,dest,seed,empty}
chmod 0755 "$tmp"/{seed,empty}
mkdir -m 0700 "$tmp/empty/scratch"
python3 -B tests/dual_usb_fixture.py seed "$tmp/seed"
mke2fs -q -t ext4 -E root_owner=0:0 -d "$tmp/seed" "$tmp/a.img" 32M
mke2fs -q -t ext4 -E root_owner=0:0 -d "$tmp/empty" "$tmp/b.img" 64M
before=$(sha256sum "$tmp/a.img")

sudo -n -- unshare -m --propagation private -- /bin/bash -s -- "$tmp" "${NSLU2_ROOTFS:?}" <<'ROOT'
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C
tmp=$1
archive=$2
[[ $SUDO_UID -gt 0 && $tmp =~ ^/tmp/nslu2-copy\.[a-zA-Z0-9]{8}$ && $(realpath -e "$tmp") == "$tmp" ]]
src=$tmp/source
dst=$tmp/dest
for image in "$tmp"/{a,b}.img; do [[ -f $image && ! -L $image ]]; done
for dir in "$src" "$dst"; do [[ -d $dir && ! -L $dir ]]; done

cleanup_mounts() {
    local dir
    for dir in "$dst" "$src"; do
        if mountpoint -q "$dir"; then umount "$dir"; fi
    done
}
trap cleanup_mounts EXIT

fixture() {
    setpriv --reuid "$SUDO_UID" --regid "$SUDO_GID" --clear-groups --no-new-privs \
        env -i PATH="$PATH" LC_ALL=C NSLU2_ROOTFS="$archive" \
        GITHUB_ACTIONS=true RUNNER_ENVIRONMENT=github-hosted RUNNER_OS=Linux \
        python3 -B tests/dual_usb_fixture.py "$@" </dev/null
}

check_mount() {
    local image=$1 dir=$2 ro=$3 dev options opt
    dev=$(findmnt -rno MAJ:MIN --mountpoint "$dir")
    [[ $dev =~ ^7:[0-9]+$ && $(findmnt -rno FSTYPE --mountpoint "$dir") == ext4 ]]
    [[ $(cat "/sys/dev/block/$dev/loop/backing_file") == "$image" ]]
    [[ $(cat "/sys/dev/block/$dev/ro") == "$ro" ]]
    options=,$(findmnt -rno OPTIONS --mountpoint "$dir"),
    for opt in nodev nosuid noexec; do [[ $options == *,"$opt",* ]]; done
    if [[ $ro == 1 ]]; then
        [[ $options == *,ro,* && ( $options == *,norecovery,* || $options == *,noload,* ) ]]
    else
        [[ $options == *,rw,* ]]
    fi
}

# Kernel block statistics use 512-byte sectors. Compare completed writes,
# sectors written, completed discards and sectors discarded on each loop.
io_counts() {
    local dev
    local -a counters
    dev=$(findmnt -rno MAJ:MIN --mountpoint "$1")
    read -ra counters < "/sys/dev/block/$dev/stat"
    echo "${counters[4]} ${counters[6]} ${counters[11]} ${counters[13]}"
}

detach_image() {
    local active i
    umount "$1" || return $?
    # Autoclear can be delayed briefly by udev. Never reuse a live mapping.
    for i in {1..50}; do
        active=$(losetup -j "$2")
        if [[ -z $active ]]; then return 0; fi
        sleep 0.1
    done
    echo "Loop still attached to $2" >&2
    return 1
}

mount -t ext4 -o loop,ro,noload,nodev,nosuid,noexec "$tmp/a.img" "$src"
mount -t ext4 -o loop,rw,nodev,nosuid,noexec "$tmp/b.img" "$dst"
check_mount "$tmp/a.img" "$src" 1
check_mount "$tmp/b.img" "$dst" 0
[[ $(stat -c %d "$src") != "$(stat -c %d "$dst")" ]]
[[ $(stat -c %u:%g:%a "$dst") == 0:0:755 ]]
[[ $(stat -c %u:%a "$dst/scratch") == "$SUDO_UID:700" ]]
source_io=$(io_counts "$src")
target_io=$(io_counts "$dst")
fixture copy "$src" "$dst"
sync -f "$dst"
check_mount "$tmp/a.img" "$src" 1
check_mount "$tmp/b.img" "$dst" 0
[[ $(io_counts "$src") == "$source_io" ]]
final_io=$(io_counts "$dst")
read -r writes sectors _ <<< "$target_io"
read -r final_writes final_sectors _ <<< "$final_io"
(( final_writes > writes && final_sectors > sectors ))

# Simulate an unmount failure without touching either mount. The helper
# must propagate the error before polling or attempting a new mapping.
if ( umount() { return 73; }; detach_image "$dst" "$tmp/b.img" ); then
    echo 'False success on failed unmount' >&2
    exit 1
else
    [[ $? == 73 ]]
fi
check_mount "$tmp/b.img" "$dst" 0
detach_image "$dst" "$tmp/b.img"
detach_image "$src" "$tmp/a.img"

mount -t ext4 -o loop,ro,noload,nodev,nosuid,noexec "$tmp/b.img" "$dst"
check_mount "$tmp/b.img" "$dst" 1
fixture check "$dst"
detach_image "$dst" "$tmp/b.img"
ROOT

for image in "$tmp"/{a,b}.img; do e2fsck -fn "$image"; done
[[ $(sha256sum "$tmp/a.img") == "$before" ]]
echo 'Two disposable ext4 mounts passed copy, read-only remount, fsck and source hash checks.'
