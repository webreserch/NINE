#ifndef VRAM_SANDBOX_H
#define VRAM_SANDBOX_H

#include <stdint.h>
#include <stddef.h>

#define SANDBOX_MIN_ID 2
#define SANDBOX_MAX_ID 5
#define SANDBOX_SIZE (16UL * 1024 * 1024) /* 16 MiB */

/* Return 0 on success, -1 on error (errno set) */
int sandbox_read(int sid, void *dest, uint32_t offset, size_t len);
int sandbox_write(int sid, const void *src, uint32_t offset, size_t len);
int sandbox_save(int sid, const char *path);
int sandbox_load(int sid, const char *path);

#endif /* VRAM_SANDBOX_H */
