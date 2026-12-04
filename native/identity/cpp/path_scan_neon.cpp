// Experimental APNC1 AArch64/Linux scanner with portable scalar fallback.
#include <cstddef>
#if defined(__aarch64__) && defined(__linux__)
#include <arm_neon.h>
#include <asm/hwcap.h>
#include <sys/auxv.h>
#endif

static int scalar(const unsigned char* p,std::size_t n) noexcept {
    for(std::size_t i=0;i<n;++i) if(p[i]<32 || p[i]==92 || p[i]==127) return 0;
    return 1;
}
extern "C" unsigned apnc_neon_scan_capabilities() noexcept {
#if defined(__aarch64__) && defined(__linux__)
    static const bool available=(getauxval(AT_HWCAP)&HWCAP_ASIMD)!=0;
    return available?1u:0u;
#else
    return 0u;
#endif
}
#if defined(__aarch64__) && defined(__linux__)
__attribute__((noinline,target("+simd")))
static int neon(const unsigned char* p,std::size_t n) noexcept {
    const auto c32=vdupq_n_u8(32),c92=vdupq_n_u8(92),c127=vdupq_n_u8(127);
    while(n>=16) {
        const auto v=vld1q_u8(p);
        const auto bad=vorrq_u8(vcltq_u8(v,c32),vorrq_u8(vceqq_u8(v,c92),vceqq_u8(v,c127)));
        if(vmaxvq_u8(bad)) return 0;
        p+=16;n-=16;
    }
    return scalar(p,n);
}
#endif
extern "C" int apnc_neon_scan(const unsigned char* p,std::size_t n,bool enable) noexcept {
#if defined(__aarch64__) && defined(__linux__)
    if(enable && n>=16 && apnc_neon_scan_capabilities()) return neon(p,n);
#else
    (void)enable;
#endif
    return scalar(p,n);
}
