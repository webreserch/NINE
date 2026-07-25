/*
 * VRAM access wrappers: enforce a maximum bank access size.
 * Add to your include path and replace/forward existing calls to vram_hw_read/vram_hw_write
 * with vram_read/vram_write where appropriate.
 */

#ifndef VRAM_H
#define VRAM_H

#include <stdint.h>
#include <stddef.h>

#define MAX_BANK_ACCESS (4UL * 1024 * 1024) /* 4 MiB (4,194,304 bytes) */

#ifdef __cplusplus
extern "C" {
#endif

/* Return 0 on success, non-zero on error */
int vram_read(void *dest, uint32_t addr, size_t len);
int vram_write(const void *src, uint32_t addr, size_t len);

#ifdef __cplusplus
}
#endif

#endif /* VRAM_H */
