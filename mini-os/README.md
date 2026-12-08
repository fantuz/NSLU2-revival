# Freestanding userspace probe

This is a minimal **Linux userspace** test, not a bootloader or a complete distribution. It starts as `/sbin/init`, opens `/dev/console` (falling back to inherited stdout), writes one marker, and blocks forever. It has no libc, shell, network tools, or runtime shared libraries.

`build.sh` cross-compiles for ARMv5TE big endian on a Linux host with `gcc-arm-linux-gnueabi`, then checks the ELF architecture, endianness, EABI version, executable type, and absence of a dynamic loader. It creates `rootfs.tar` with normalized ownership and timestamps, containing `/sbin/init` and the `/dev/console` character device (major 5, minor 1). The [GitHub Actions workflow](../.github/workflows/build-mini-os.yml) runs the same build.

To prepare an **experimental** USB key, create a single ext4 partition and extract `rootfs.tar` as root while preserving ownership, permissions, and device nodes. Keep the surviving original NSLU2 key untouched. This test still needs a compatible **big-endian NSLU2 kernel** whose USB storage and ext4 drivers are built in, with root boot arguments pointing to the USB partition. It cannot boot by itself. A serial log showing `NSLU2 mini-init: ARM big-endian userspace reached` would prove that the kernel mounted the USB root filesystem and executed PID 1; it would not prove Ethernet or other userspace functions.

The syscall numbers and ABI convention come from the [Linux ARM syscall table](https://github.com/torvalds/linux/blob/master/arch/arm/tools/syscall.tbl) and the [Linux syscall manual](https://man7.org/linux/man-pages/man2/syscall.2.html).
