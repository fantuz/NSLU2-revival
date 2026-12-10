// SPDX-License-Identifier: GPL-2.0-only
/*
 * Minimal NSLU2 front-power-button listener for the RAM-only diagnostics.
 *
 * Prefer the standard Linux input-event interface when a future kernel
 * exposes the device-tree gpio-keys node.  The pinned OpenWrt kernel has no
 * input stack, so its conservative fallback polls only GPIO line 5 through
 * the legacy sysfs ABI.  The rear reset button (GPIO 12) is never touched.
 *
 * A validated press asks PID 1 to run the common, fail-closed poweroff path.
 * This program never invokes a reboot syscall and never accesses flash.
 */

#define _POSIX_C_SOURCE 200809L

#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <linux/input.h>
#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <time.h>
#include <unistd.h>

#define ARRAY_SIZE(array) (sizeof(array) / sizeof((array)[0]))
#define BITS_PER_ULONG (sizeof(unsigned long) * 8U)
#define BIT_WORD(bit) ((unsigned int)(bit) / BITS_PER_ULONG)
#define BIT_MASK(bit) (1UL << ((unsigned int)(bit) % BITS_PER_ULONG))
#define KEY_WORDS ((KEY_MAX / BITS_PER_ULONG) + 1U)
#define MAX_EVDEV_SOURCES 64
#define NSLU2_POWER_GPIO_OFFSET 5

struct press_latch {
	bool armed;
	bool fired;
};

struct evdev_source {
	int fd;
	struct press_latch latch;
};

static int console_fd = -1;

static void write_log_bytes(int fd, const char *data, size_t length)
{
	while (length > 0) {
		ssize_t written = write(fd, data, length);

		if (written < 0 && errno == EINTR)
			continue;
		if (written <= 0)
			return;
		data += (size_t)written;
		length -= (size_t)written;
	}
}

static void log_line(const char *line)
{
	size_t length = strlen(line);
	int fd = console_fd >= 0 ? console_fd : STDERR_FILENO;

	write_log_bytes(fd, line, length);
	write_log_bytes(fd, "\n", 1);
}

static void latch_init(struct press_latch *latch, bool initially_pressed)
{
	latch->armed = !initially_pressed;
	latch->fired = false;
}

static bool latch_step(struct press_latch *latch, int value)
{
	if (latch->fired)
		return false;

	if (value == 0) {
		latch->armed = true;
		return false;
	}

	if (value == 1 && latch->armed) {
		latch->armed = false;
		latch->fired = true;
		return true;
	}

	/* Ignore autorepeat (2) and all malformed values. */
	return false;
}

static bool bit_is_set(const unsigned long *bits, unsigned int bit)
{
	return (bits[BIT_WORD(bit)] & BIT_MASK(bit)) != 0;
}

static int request_poweroff(void)
{
	log_line("NSLU2_BUTTON_POWER_REQUEST");
	if (kill(1, SIGUSR2) == 0)
		return 0;

	log_line("NSLU2_BUTTON_SIGNAL_FAILED");
	return -1;
}

static void close_evdev_sources(struct evdev_source *sources, size_t count)
{
	size_t index;

	for (index = 0; index < count; ++index) {
		if (sources[index].fd >= 0)
			(void)close(sources[index].fd);
		sources[index].fd = -1;
	}
}

/*
 * Return 1 after a power request, 0 when no usable evdev source remains, and
 * -1 on a fatal error after a press.  Returning 0 permits the GPIO fallback.
 */
static int run_evdev(void)
{
	struct evdev_source sources[MAX_EVDEV_SOURCES];
	struct pollfd pollfds[MAX_EVDEV_SOURCES];
	size_t count = 0;
	unsigned int event_number;

	for (event_number = 0;
	     event_number < MAX_EVDEV_SOURCES && count < ARRAY_SIZE(sources);
	     ++event_number) {
		char path[64];
		unsigned long key_bits[KEY_WORDS];
		unsigned long key_state[KEY_WORDS];
		int fd;

		if (snprintf(path, sizeof(path), "/dev/input/event%u",
		             event_number) >= (int)sizeof(path))
			continue;
		fd = open(path, O_RDONLY | O_NONBLOCK | O_CLOEXEC);
		if (fd < 0)
			continue;

		memset(key_bits, 0, sizeof(key_bits));
		if (ioctl(fd, EVIOCGBIT(EV_KEY, sizeof(key_bits)), key_bits) < 0 ||
		    !bit_is_set(key_bits, KEY_POWER)) {
			(void)close(fd);
			continue;
		}

		memset(key_state, 0, sizeof(key_state));
		if (ioctl(fd, EVIOCGKEY(sizeof(key_state)), key_state) < 0) {
			/* Without the initial state, a held key cannot be made safe. */
			(void)close(fd);
			continue;
		}

		sources[count].fd = fd;
		latch_init(&sources[count].latch,
		           bit_is_set(key_state, KEY_POWER));
		++count;
	}

	if (count == 0)
		return 0;

	log_line("NSLU2_BUTTON_BACKEND: evdev");
	for (;;) {
		size_t active = 0;
		size_t index;
		int ready;

		for (index = 0; index < count; ++index) {
			pollfds[index].fd = sources[index].fd;
			pollfds[index].events = sources[index].fd >= 0 ? POLLIN : 0;
			pollfds[index].revents = 0;
			if (sources[index].fd >= 0)
				++active;
		}
		if (active == 0) {
			close_evdev_sources(sources, count);
			return 0;
		}

		ready = poll(pollfds, (nfds_t)count, -1);
		if (ready < 0) {
			if (errno == EINTR)
				continue;
			close_evdev_sources(sources, count);
			return 0;
		}

		for (index = 0; index < count; ++index) {
			struct input_event events[16];
			ssize_t bytes;
			size_t event_index;

			if (sources[index].fd < 0)
				continue;
			if ((pollfds[index].revents & (POLLERR | POLLHUP | POLLNVAL)) != 0) {
				(void)close(sources[index].fd);
				sources[index].fd = -1;
				continue;
			}
			if ((pollfds[index].revents & POLLIN) == 0)
				continue;

			bytes = read(sources[index].fd, events, sizeof(events));
			if (bytes < 0) {
				if (errno == EAGAIN || errno == EINTR)
					continue;
				(void)close(sources[index].fd);
				sources[index].fd = -1;
				continue;
			}
			if (bytes == 0 || bytes % (ssize_t)sizeof(events[0]) != 0) {
				(void)close(sources[index].fd);
				sources[index].fd = -1;
				continue;
			}

			for (event_index = 0;
			     event_index < (size_t)bytes / sizeof(events[0]);
			     ++event_index) {
				if (events[event_index].type != EV_KEY ||
				    events[event_index].code != KEY_POWER)
					continue;
				if (latch_step(&sources[index].latch,
				               events[event_index].value)) {
					int result = request_poweroff();

					close_evdev_sources(sources, count);
					return result == 0 ? 1 : -1;
				}
			}
		}
	}
}

static int read_int_file(const char *path, int *value)
{
	char buffer[32];
	char *end;
	long parsed;
	ssize_t length;
	int fd = open(path, O_RDONLY | O_CLOEXEC);

	if (fd < 0)
		return -1;
	length = read(fd, buffer, sizeof(buffer) - 1);
	(void)close(fd);
	if (length <= 0)
		return -1;
	buffer[length] = '\0';
	errno = 0;
	parsed = strtol(buffer, &end, 10);
	if (errno != 0 || end == buffer || parsed < INT_MIN || parsed > INT_MAX)
		return -1;
	while (*end == ' ' || *end == '\t' || *end == '\r' || *end == '\n')
		++end;
	if (*end != '\0')
		return -1;
	*value = (int)parsed;
	return 0;
}

static int write_text_file(const char *path, const char *text)
{
	size_t length = strlen(text);
	ssize_t written;
	int fd = open(path, O_WRONLY | O_CLOEXEC);

	if (fd < 0)
		return -1;
	written = write(fd, text, length);
	(void)close(fd);
	return written == (ssize_t)length ? 0 : -1;
}

static int find_safe_gpiochip(char *chip_path, size_t chip_path_size)
{
	DIR *directory;
	struct dirent *entry;
	int matches = 0;
	char selected[PATH_MAX];

	directory = opendir("/sys/class/gpio");
	if (directory == NULL)
		return -1;
	selected[0] = '\0';
	while ((entry = readdir(directory)) != NULL) {
		char candidate[PATH_MAX];
		char base_path[PATH_MAX];
		char ngpio_path[PATH_MAX];
		int base;
		int ngpio;

		if (strncmp(entry->d_name, "gpiochip", 8) != 0)
			continue;
		if (snprintf(candidate, sizeof(candidate), "/sys/class/gpio/%s",
		             entry->d_name) >= (int)sizeof(candidate) ||
		    snprintf(base_path, sizeof(base_path), "%s/base", candidate) >=
		            (int)sizeof(base_path) ||
		    snprintf(ngpio_path, sizeof(ngpio_path), "%s/ngpio", candidate) >=
		            (int)sizeof(ngpio_path))
			continue;
		if (read_int_file(base_path, &base) != 0 ||
		    read_int_file(ngpio_path, &ngpio) != 0)
			continue;
		if (base != 0 || ngpio <= NSLU2_POWER_GPIO_OFFSET)
			continue;
		++matches;
		(void)snprintf(selected, sizeof(selected), "%s", candidate);
	}
	(void)closedir(directory);

	if (matches != 1 || selected[0] == '\0')
		return -1;
	if (snprintf(chip_path, chip_path_size, "%s", selected) >=
	    (int)chip_path_size)
		return -1;
	return 0;
}

static int read_gpio_value(int fd, int *value)
{
	char byte;
	ssize_t length;

	if (lseek(fd, 0, SEEK_SET) < 0)
		return -1;
	length = read(fd, &byte, 1);
	if (length != 1 || (byte != '0' && byte != '1'))
		return -1;
	*value = byte == '1' ? 1 : 0;
	return 0;
}

static void short_pause(void)
{
	const struct timespec delay = { .tv_sec = 0, .tv_nsec = 200000000L };

	(void)nanosleep(&delay, NULL);
}

static int wait_for_gpio_directory(const char *path)
{
	unsigned int attempt;

	for (attempt = 0; attempt < 25; ++attempt) {
		struct stat status;

		if (stat(path, &status) == 0 && S_ISDIR(status.st_mode))
			return 0;
		short_pause();
	}
	return -1;
}

/* Return 1 after a power request, or 0 when the safe GPIO path is absent. */
static int run_gpio_sysfs(void)
{
	char chip_path[PATH_MAX];
	char gpio_path[PATH_MAX];
	char direction_path[PATH_MAX];
	char value_path[PATH_MAX];
	char direction[16];
	struct press_latch latch;
	bool exported_here = false;
	bool armed_logged;
	int value_fd = -1;
	int value;
	int result = 0;

	if (find_safe_gpiochip(chip_path, sizeof(chip_path)) != 0)
		return 0;
	/* The selected chip is deliberately constrained to global base zero. */
	if (snprintf(gpio_path, sizeof(gpio_path),
	             "/sys/class/gpio/gpio%d", NSLU2_POWER_GPIO_OFFSET) >=
	    (int)sizeof(gpio_path) ||
	    snprintf(direction_path, sizeof(direction_path), "%s/direction",
	             gpio_path) >= (int)sizeof(direction_path) ||
	    snprintf(value_path, sizeof(value_path), "%s/value", gpio_path) >=
	             (int)sizeof(value_path))
		return 0;

	if (access(gpio_path, F_OK) != 0) {
		if (write_text_file("/sys/class/gpio/export", "5\n") != 0 ||
		    wait_for_gpio_directory(gpio_path) != 0)
			return 0;
		exported_here = true;
	}

	if (exported_here) {
		if (write_text_file(direction_path, "in\n") != 0)
			goto cleanup;
	} else {
		int fd = open(direction_path, O_RDONLY | O_CLOEXEC);
		ssize_t length;

		if (fd < 0)
			goto cleanup;
		length = read(fd, direction, sizeof(direction) - 1);
		(void)close(fd);
		if (length <= 0)
			goto cleanup;
		direction[length] = '\0';
		while (length > 0 &&
		       (direction[length - 1] == ' ' || direction[length - 1] == '\t' ||
		        direction[length - 1] == '\r' || direction[length - 1] == '\n'))
			direction[--length] = '\0';
		if (strcmp(direction, "in") != 0)
			goto cleanup;
	}

	value_fd = open(value_path, O_RDONLY | O_CLOEXEC);
	if (value_fd < 0 || read_gpio_value(value_fd, &value) != 0)
		goto cleanup;
	latch_init(&latch, value != 0);
	armed_logged = latch.armed;
	log_line("NSLU2_BUTTON_BACKEND: gpio-sysfs gpio=5");
	if (armed_logged)
		log_line("NSLU2_BUTTON_ARMED");

	for (;;) {
		bool was_armed = latch.armed;

		short_pause();
		if (read_gpio_value(value_fd, &value) != 0)
			break;
		if (latch_step(&latch, value)) {
			result = request_poweroff() == 0 ? 1 : -1;
			break;
		}
		if (!was_armed && latch.armed && !armed_logged) {
			log_line("NSLU2_BUTTON_ARMED");
			armed_logged = true;
		}
	}

cleanup:
	if (value_fd >= 0)
		(void)close(value_fd);
	if (exported_here)
		(void)write_text_file("/sys/class/gpio/unexport", "5\n");
	return result;
}

static int self_test(void)
{
	struct press_latch latch;

	/* Normal startup: the first press fires, release/repeat never refire. */
	latch_init(&latch, false);
	if (!latch.armed || latch_step(&latch, 2) ||
	    !latch_step(&latch, 1) || latch_step(&latch, 0) ||
	    latch_step(&latch, 1))
		return 1;

	/* Held at startup: require a release followed by a new press. */
	latch_init(&latch, true);
	if (latch.armed || latch_step(&latch, 1) || latch_step(&latch, 2) ||
	    latch_step(&latch, 0) || !latch.armed ||
	    !latch_step(&latch, 1) || latch_step(&latch, 1))
		return 1;

	(void)puts("NSLU2_BUTTON_SELFTEST_OK");
	return 0;
}

int main(int argc, char **argv)
{
	int result;

	if (argc == 2 && strcmp(argv[1], "--self-test") == 0)
		return self_test();
	if (argc != 1) {
		(void)fprintf(stderr, "usage: %s [--self-test]\n", argv[0]);
		return 2;
	}

	console_fd = open("/dev/console", O_WRONLY | O_NOCTTY | O_CLOEXEC);
	result = run_evdev();
	if (result == 0)
		result = run_gpio_sysfs();
	if (result == 0)
		log_line("NSLU2_BUTTON_UNAVAILABLE");
	if (console_fd >= 0)
		(void)close(console_fd);
	return result < 0 ? 1 : 0;
}

