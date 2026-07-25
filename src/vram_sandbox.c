/*
 * Per-sandbox backing storage (each sandbox is 16 MiB).
 * Enforces sandbox IDs 2..5. ID 1 is blocked (no read or write).
 * Per-call transfer limit enforced via MAX_BANK_ACCESS in vram.h
 */

#include "vram_sandbox.h"
#include "vram.h"
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <stdio.h>

/* Declaration of save helper implemented in save_fixedsize.c */
int save_program_file_fixed(const char *path, const void *data, size_t len);

static uint8_t *sandboxes[6] = { NULL };

static int ensure_sandbox(int sid)
{
    if (sid < 0 || sid >= 6) { errno = EINVAL; return -1; }
    if (sandboxes[sid]) return 0;
    sandboxes[sid] = malloc(SANDBOX_SIZE);
    if (!sandboxes[sid]) { errno = ENOMEM; return -1; }
    memset(sandboxes[sid], 0, SANDBOX_SIZE);
    return 0;
}

int sandbox_read(int sid, void *dest, uint32_t offset, size_t len)
{
    if (sid == 1) { errno = EACCES; return -1; }
    if (sid < SANDBOX_MIN_ID || sid > SANDBOX_MAX_ID) { errno = EINVAL; return -1; }
    if (len == 0) return 0;
    if (len > MAX_BANK_ACCESS) { errno = EINVAL; return -1; }
    if ((uint64_t)offset + (uint64_t)len > (uint64_t)SANDBOX_SIZE) { errno = EFBIG; return -1; }
    if (ensure_sandbox(sid) != 0) return -1;
    memcpy(dest, sandboxes[sid] + offset, len);
    return 0;
}

int sandbox_write(int sid, const void *src, uint32_t offset, size_t len)
{
    if (sid == 1) { errno = EACCES; return -1; }
    if (sid < SANDBOX_MIN_ID || sid > SANDBOX_MAX_ID) { errno = EINVAL; return -1; }
    if (len == 0) return 0;
    if (len > MAX_BANK_ACCESS) { errno = EINVAL; return -1; }
    if ((uint64_t)offset + (uint64_t)len > (uint64_t)SANDBOX_SIZE) { errno = EFBIG; return -1; }
    if (ensure_sandbox(sid) != 0) return -1;
    memcpy(sandboxes[sid] + offset, src, len);
    return 0;
}

int sandbox_save(int sid, const char *path)
{
    if (sid == 1) { errno = EACCES; return -1; }
    if (sid < SANDBOX_MIN_ID || sid > SANDBOX_MAX_ID) { errno = EINVAL; return -1; }
    if (ensure_sandbox(sid) != 0) return -1;
    /* save_program_file_fixed will pad/truncate to exactly 16 MiB */
    return save_program_file_fixed(path, sandboxes[sid], SANDBOX_SIZE);
}

int sandbox_load(int sid, const char *path)
{
    if (sid == 1) { errno = EACCES; return -1; }
    if (sid < SANDBOX_MIN_ID || sid > SANDBOX_MAX_ID) { errno = EINVAL; return -1; }
    if (ensure_sandbox(sid) != 0) return -1;

    /* Read file up to SANDBOX_SIZE bytes. If file shorter, pad rest with zeros. */
    FILE *f = fopen(path, "rb");
    if (!f) return -1;
    size_t r = fread(sandboxes[sid], 1, SANDBOX_SIZE, f);
    if (r < SANDBOX_SIZE) memset(sandboxes[sid] + r, 0, SANDBOX_SIZE - r);
    fclose(f);
    return 0;
}
