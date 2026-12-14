"""Exercise the built guards in dash and native BusyBox using only fixtures."""

from pathlib import Path
import subprocess
import sys


# Only run the setter/check fragments and a stubbed disk dispatcher. No devices,
# mounts or real sysfs paths are exposed to these commands.
STUBS = """
fail() { echo "rejected $*"; exit 1; }
boot_id() { echo fixture; }
inspect_fixture() { return "$HELPER_RC"; }
blockdev() {
    [ "$1" = --setro ] && [ "$2" != "$BAD_SETTER" ]
}
cat() {
    case "$1" in
        flags/sda/ro) value=$DISK ;;
        flags/sda1/ro) value=$PART ;;
        *) return 1 ;;
    esac
    case "$value" in
        missing) return 1 ;;
        partial) echo 1; return 1 ;;
        *) echo "$value" ;;
    esac
}
"""


def fragments(sbin):
    helper = (sbin / "inspect-usb-readonly").read_text()
    dispatcher = (sbin / "nslu2-test").read_text()
    ranges = (
        ("before-read", "blockdev --setro /dev/sda ", "echo 'NSLU2_USB_BLOCK_RO_OK'"),
        ("mounted", "NSLU2_USB_MOUNT_RO_OK", 'echo "NSLU2_USB_MOUNT_POLICY_OK'),
        ("unmounted", "umount /mnt/usb", "\nsync\n"),
    )
    for phase, start, stop in ranges:
        begin = helper.index(start)
        if phase != "before-read":
            begin = helper.index('disk_ro="$(cat ', begin)
        yield phase, helper[begin:helper.index(stop, begin)]
    body = dispatcher[dispatcher.index("run_disk_body() {"):dispatcher.index("\nrun_disk() {")]
    yield "dispatcher", body.replace("/sbin/inspect-usb-readonly", "inspect_fixture").replace(
        "/proc/mounts", "/dev/null"
    ) + "\nrun_disk_body\n"


def check(shell, phase, fragment):
    fixture = fragment.replace("/sys/class/block/", "flags/").replace("/dev/sda", "mock-sda")
    if any(word in fixture for word in ("/sys/", "/dev/sd", "/sbin/", "\nmount ", "\numount ", "dd ")):
        raise ValueError(f"unsafe test fragment in {phase}")
    cases = [("1", "1", "", "0")]
    for bad in ("0", "missing", "partial", "", "01", "1 0", "invalid"):
        cases.extend(((bad, "1", "", "0"), ("1", bad, "", "0")))
    if phase == "before-read":
        cases.extend((("1", "1", "mock-sda", "0"), ("1", "1", "mock-sda1", "0")))
    if phase == "dispatcher":
        cases.append(("1", "1", "", "1"))
    for disk, part, setter, rc in cases:
        result = subprocess.run(
            [*shell, "-c", STUBS + fixture],
            env={"DISK": disk, "PART": part, "BAD_SETTER": setter, "HELPER_RC": rc,
                 "PATH": "/usr/bin:/bin"},
            capture_output=True, text=True, timeout=5,
        )
        expected = 0 if (disk, part, setter, rc) == cases[0] else 1
        if phase == "dispatcher":
            marker = "suite=disk status=" + ("FAIL" if expected else "PASS")
        else:
            marker = "rejected " if expected else ""
        if result.returncode != expected or marker not in result.stdout or result.stderr:
            raise AssertionError((shell, phase, disk, part, setter, rc, result))
    return len(cases)


if __name__ == "__main__":
    for command in (["dash"], [sys.argv[2], "sh"]):
        count = sum(check(command, phase, text) for phase, text in fragments(Path(sys.argv[1])))
        print(f"NSLU2_USB_RO_SELFTEST_OK shell={command[0]} cases={count}")
