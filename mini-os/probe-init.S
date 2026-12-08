/* Freestanding Linux/ARM EABI init probe for the big-endian NSLU2.
 * Syscall numbers: Linux arch/arm/tools/syscall.tbl.
 * r7 = syscall number, r0-r2 = arguments, svc #0 enters the kernel.
 */
	.syntax unified
	.arm
	.section .text
	.global _start
	.type _start, %function

_start:
	/* fd = open("/dev/console", O_WRONLY, 0); fall back to stdout. */
	adr	r0, console_path
	mov	r1, #1
	mov	r2, #0
	mov	r7, #5
	svc	#0
	cmp	r0, #0
	movlt	r0, #1

	/* write(fd, marker, marker_end - marker); */
	adr	r1, marker
	mov	r2, #(marker_end - marker)
	mov	r7, #4
	svc	#0

wait_forever:
	/* Keep PID 1 alive without a shell, libc, or polling. */
	mov	r7, #29
	svc	#0
	b	wait_forever

	.balign 4
console_path:
	.asciz "/dev/console"
	.balign 4
marker:
	.ascii "NSLU2 mini-init: ARM big-endian userspace reached\r\n"
marker_end:
	.size _start, . - _start

