#!/usr/bin/env bash
set -euo pipefail

repo_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
out_dir=${1:-"$repo_root/out/probe-init"}
mkdir -p "$out_dir"

cross_prefix=${CROSS_COMPILE:-arm-linux-gnueabi-}
cc="${cross_prefix}gcc"
readelf="${cross_prefix}readelf"
command -v "$cc" >/dev/null
command -v "$readelf" >/dev/null
command -v python3 >/dev/null

"$cc" \
  -mbig-endian -march=armv5te -mfloat-abi=soft \
  -nostdlib -static -no-pie \
  -Wl,-EB -Wl,--build-id=none -Wl,-e,_start \
  -o "$out_dir/init" "$repo_root/mini-os/probe-init.S"

"$readelf" -h "$out_dir/init" > "$out_dir/elf-header.txt"
"$readelf" -l "$out_dir/init" > "$out_dir/elf-program-headers.txt"
"$readelf" -d "$out_dir/init" > "$out_dir/elf-dynamic.txt"
grep -q 'Data:.*big endian' "$out_dir/elf-header.txt"
grep -q 'Machine:.*ARM' "$out_dir/elf-header.txt"
grep -q 'Type:.*EXEC' "$out_dir/elf-header.txt"
grep -q 'Version5 EABI' "$out_dir/elf-header.txt"
if grep -Eq 'INTERP|DYNAMIC' "$out_dir/elf-program-headers.txt"; then
  echo 'Unexpected ELF interpreter or dynamic segment' >&2
  exit 1
fi
if grep -q NEEDED "$out_dir/elf-dynamic.txt"; then
  echo 'Unexpected shared-library dependency' >&2
  exit 1
fi

# tarfile can describe /dev/console without creating a device on the host.
PROBE_OUT_DIR="$out_dir" python3 - <<'PY'
import os
from pathlib import Path
import tarfile

out = Path(os.environ["PROBE_OUT_DIR"])
with tarfile.open(out / "rootfs.tar", "w", format=tarfile.USTAR_FORMAT) as archive:
    for path in ("dev/", "sbin/"):
        entry = tarfile.TarInfo(path)
        entry.type = tarfile.DIRTYPE
        entry.mode = 0o755
        entry.uid = entry.gid = entry.mtime = 0
        archive.addfile(entry)

    binary = out / "init"
    entry = tarfile.TarInfo("sbin/init")
    entry.size = binary.stat().st_size
    entry.mode = 0o755
    entry.uid = entry.gid = entry.mtime = 0
    with binary.open("rb") as stream:
        archive.addfile(entry, stream)

    entry = tarfile.TarInfo("dev/console")
    entry.type = tarfile.CHRTYPE
    entry.devmajor = 5
    entry.devminor = 1
    entry.mode = 0o600
    entry.uid = entry.gid = entry.mtime = 0
    archive.addfile(entry)

with tarfile.open(out / "rootfs.tar", "r") as archive:
    assert archive.getnames() == ["dev", "sbin", "sbin/init", "dev/console"]
    console = archive.getmember("dev/console")
    assert console.ischr() and (console.devmajor, console.devminor) == (5, 1)
    init = archive.getmember("sbin/init")
    assert init.isfile() and init.mode == 0o755
PY

tar -tvf "$out_dir/rootfs.tar" > "$out_dir/tar-list.txt"
grep -q 'dev/console' "$out_dir/tar-list.txt"
grep -q 'sbin/init' "$out_dir/tar-list.txt"
{
  printf 'Source: mini-os/probe-init.S\n'
  printf 'Compiler: %s\n' "$("$cc" --version | head -n 1)"
  printf 'Build flags: -mbig-endian -march=armv5te -mfloat-abi=soft -nostdlib -static -no-pie -Wl,-EB\n'
  (cd "$out_dir" && sha256sum init rootfs.tar)
  cat "$out_dir/elf-header.txt"
  cat "$out_dir/tar-list.txt"
} > "$out_dir/manifest.txt"
cat "$out_dir/manifest.txt"

