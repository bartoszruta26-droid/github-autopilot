// Experimental x86-64 APNC1 scanner. Compile baseline ISA; target wide functions only.
#include <immintrin.h>
#include <cstddef>
extern "C" int apnc_path_bytes_ok(const unsigned char*,size_t);

__attribute__((target("avx2"),noinline))
static int scan256(const unsigned char* p,size_t n) noexcept {
    const auto zero=_mm256_setzero_si256();
    const auto c31=_mm256_set1_epi8(31),c92=_mm256_set1_epi8(92),c127=_mm256_set1_epi8(127);
    while(n>=32) {
        const auto v=_mm256_loadu_si256(reinterpret_cast<const __m256i*>(p));
        const auto low=_mm256_cmpeq_epi8(_mm256_subs_epu8(v,c31),zero);
        const auto bad=_mm256_or_si256(low,_mm256_or_si256(_mm256_cmpeq_epi8(v,c92),_mm256_cmpeq_epi8(v,c127)));
        if(_mm256_movemask_epi8(bad)) return 0;
        p+=32;n-=32;
    }
    return apnc_path_bytes_ok(p,n);
}
__attribute__((target("avx512f,avx512bw"),noinline))
static int scan512(const unsigned char* p,size_t n) noexcept {
    const auto c32=_mm512_set1_epi8(32),c92=_mm512_set1_epi8(92),c127=_mm512_set1_epi8(127);
    while(n>=64) {
        const auto v=_mm512_loadu_si512(p);
        if(_mm512_cmp_epu8_mask(v,c32,_MM_CMPINT_LT) |
           _mm512_cmpeq_epi8_mask(v,c92) | _mm512_cmpeq_epi8_mask(v,c127)) return 0;
        p+=64;n-=64;
    }
    return apnc_path_bytes_ok(p,n);
}
struct Capabilities {bool avx2;bool avx512;};
static const Capabilities& capabilities() noexcept {
    // Function-local initialization is synchronized by C++.
    static const Capabilities caps=[] {
        __builtin_cpu_init();
        return Capabilities{bool(__builtin_cpu_supports("avx2")),
            bool(__builtin_cpu_supports("avx512f") && __builtin_cpu_supports("avx512bw"))};
    }();
    return caps;
}
// Thresholds are experimental, not an accepted production policy.
// ceiling permits exercising fallback on capable hardware; never forces unsupported ISA.
extern "C" int apnc_adaptive_scan(const unsigned char* p,size_t n,unsigned ceiling) noexcept {
    const auto& c=capabilities();
    if(ceiling>=512 && c.avx512 && n>=256) return scan512(p,n);
    if(ceiling>=256 && c.avx2 && n>=64) return scan256(p,n);
    return apnc_path_bytes_ok(p,n);
}
extern "C" unsigned apnc_experimental_scan_capabilities() noexcept {
    const auto& c=capabilities();
    return 1u | (c.avx2?2u:0u) | (c.avx512?4u:0u);
}
