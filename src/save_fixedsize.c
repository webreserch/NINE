/*
 * Save helper that enforces a fixed save-file size of 16 MiB.
 * Behavior:
 *  - If input data length > 16 MiB: truncate to 16 MiB (write first 16 MiB).
 *  - If input data length < 16 MiB: pad the file with zeros up to 16 MiB.
 */

#include <stdint.h>
#include <stddef.h>
#include <unistd.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <errno.h>

#define SAVE_FILE_SIZE (16UL * 1024 * 1024) /* 16 MiB */

int save_program_file_fixed(const char *path, const void *data, size_t len)
{
    if (!path) return EINVAL;

    int fd = open(path, O_CREAT | O_TRUNC | O_WRONLY, 0644);
    if (fd < 0) return -1; /* errno set by open */

    /* Write up to SAVE_FILE_SIZE bytes from data */
    size_t to_write = len > SAVE_FILE_SIZE ? SAVE_FILE_SIZE : len;
    const uint8_t *p = (const uint8_t*)data;
    while (to_write > 0) {
        ssize_t n = write(fd, p, to_write);
        if (n < 0) { close(fd); return -1; }
        to_write -= (size_t)n;
        p += n;
    }

    /* If input was smaller, pad with zeros to exactly SAVE_FILE_SIZE */
    if (len < SAVE_FILE_SIZE) {
        size_t pad = SAVE_FILE_SIZE - len;
        const size_t ZBUF = 4096;
        static const uint8_t zero[ZBUF] = {0};
        while (pad) {
            size_t n = pad > ZBUF ? ZBUF : pad;
            ssize_t w = write(fd, zero, n);
            if (w < 0) { close(fd); return -1; }
            pad -= (size_t)w;
        }
    }

    fsync(fd);
    close(fd);
    return 0;
}
