#ifndef APNC_ABI_H
#define APNC_ABI_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#define APNC_NOEXCEPT noexcept
#else
#define APNC_NOEXCEPT
#endif
/* ABI v1. Valid disjoint caller-owned buffers; written aligned and valid.
   No pointers retained. On error, written=0 and output untouched.
   0 success, 2 invalid frame, 3 invalid arguments/internal, 4 capacity.
   reuse: 0 or 1. Input and output capacity at most 1 MiB. */
uint32_t apnc_abi_version(void) APNC_NOEXCEPT;
int32_t apnc_canonicalize(const uint8_t* input,size_t len,uint8_t* output,
                          size_t capacity,size_t* written,uint32_t reuse) APNC_NOEXCEPT;
#ifdef __cplusplus
}
#endif
#endif
