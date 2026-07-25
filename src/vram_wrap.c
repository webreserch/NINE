/*
 * VRAM wrapper implementation that splits transfers into MAX_BANK_ACCESS chunks.
 *
 * NOTE: This file calls `vram_hw_read` and `vram_hw_write` which must exist in your codebase.
 * If your lower-level functions are named differently, rename the externs below or adapt calls.
 */

#include "vram.h"
#include <stdint.h>
#include <stddef.h>
#include <errno.h>

/* Replace these extern declarations with your actual lower-level VRAM access functions. */
/* They should perform a single contiguous transfer of up to whatever the hardware supports. */
extern int vram_hw_read(void *dest, uint32_t addr, size_t len);  /* 0 => success */
extern int vram_hw_write(const void *src, uint32_t addr, size_t len);

int vram_read(void *dest, uint32_t addr, size_t len)
{
    if (!dest && len) return EINVAL;
    uint8_t *out = (uint8_t*)dest;
    size_t remaining = len;
    uint32_t cur = addr;

    while (remaining) {
        size_t chunk = remaining > MAX_BANK_ACCESS ? MAX_BANK_ACCESS : remaining;
        int rc = vram_hw_read(out, cur, chunk);
        if (rc) return rc ? rc : EIO;
        remaining -= chunk;
        out += chunk;
        cur += (uint32_t)chunk;
    }
    return 0;
}

int vram_write(const void *src, uint32_t addr, size_t len)
{
    if (!src && len) return EINVAL;
    const uint8_t *in = (const uint8_t*)src;
    size_t remaining = len;
    uint32_t cur = addr;

    while (remaining) {
        size_t chunk = remaining > MAX_BANK_ACCESS ? MAX_BANK_ACCESS : remaining;
        int rc = vram_hw_write(in, cur, chunk);
        if (rc) return rc ? rc : EIO;
        remaining -= chunk;
        in += chunk;
        cur += (uint32_t)chunk;
    }
    return 0;
}
