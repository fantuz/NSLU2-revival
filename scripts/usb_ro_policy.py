"""Shared build checks for the staged and packed USB diagnostics."""


def read_flag(name, variable):
    return (f'{variable}="$(cat /sys/class/block/{name}/ro 2>/dev/null)"'
            f' || {variable}=unavailable')


def check_helper_ro(helper):
    """Require both setters and a new pair of exact checks in each phase."""
    if "--getro" in helper or helper.count("blockdev ") != 2:
        raise ValueError("Only the two blockdev setters are allowed")
    start = helper.index("NSLU2_USB_ID_OK")
    for name in ("sda", "sda1"):
        setter = f"\nblockdev --setro /dev/{name} ||\n  fail "
        start = helper.index(setter, start) + len(setter)

    windows = (
        (start, helper.index("NSLU2_USB_BLOCK_RO_OK")),
        (helper.index("NSLU2_USB_MOUNT_RO_OK"), helper.index("NSLU2_USB_MOUNT_POLICY_OK")),
        (helper.index("umount /mnt/usb"), helper.index("NSLU2_USB_ZERO_WRITES_OK")),
    )
    for name, var in (("sda", "disk_ro"), ("sda1", "part_ro")):
        guard = f'\n{read_flag(name, var)}\n[ "${var}" = 1 ] ||\n  fail '
        if helper.count(guard) != len(windows) or any(
            helper.count(guard, begin, end) != 1 for begin, end in windows
        ):
            raise ValueError(f"Missing or misplaced sysfs read-only guard for {name}")


def check_dispatcher_ro(dispatcher):
    if "blockdev" in dispatcher or "--getro" in dispatcher:
        raise ValueError("The dispatcher must use sysfs for readback")
    guard = (
        f'\n  {read_flag("sda", "disk_ro")}\n'
        f'  {read_flag("sda1", "part_ro")}\n'
        '  if [ "$disk_ro" = 1 ] && [ "$part_ro" = 1 ]; then\n'
    )
    begin = dispatcher.index("/sbin/inspect-usb-readonly")
    end = dispatcher.index("NSLU2_TEST_PASS: disk.block-readonly")
    if dispatcher.count(guard) != 1 or guard not in dispatcher[begin:end]:
        raise ValueError("Both sysfs flags must be checked after USB inspection")
