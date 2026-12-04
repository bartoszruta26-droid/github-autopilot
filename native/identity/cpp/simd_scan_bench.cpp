// Isolated AP-113.a microbenchmark; no production dispatch.
#include <immintrin.h>
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstring>
#include <string_view>
#include <iostream>
#include <vector>
#include <stdexcept>
#include <sys/mman.h>
#include <unistd.h>

extern "C" int apnc_path_bytes_ok(const unsigned char*,size_t);
using Scan=int(*)(const unsigned char*,size_t);

__attribute__((noinline)) static int scalar(const unsigned char* p,size_t n) {
    for(size_t i=0;i<n;++i) if(p[i]<32 || p[i]==92 || p[i]==127) return 0;
    return 1;
}

// No global -mavx2: only this function may emit AVX2 instructions.
__attribute__((target("avx2"),noinline))
static int avx2(const unsigned char* p,size_t n) {
    const auto zero=_mm256_setzero_si256();
    const auto c31=_mm256_set1_epi8(31), c92=_mm256_set1_epi8(92), c127=_mm256_set1_epi8(127);
    while(n>=32) {
        const auto v=_mm256_loadu_si256(reinterpret_cast<const __m256i*>(p));
        const auto low=_mm256_cmpeq_epi8(_mm256_subs_epu8(v,c31),zero);
        const auto bad=_mm256_or_si256(low,_mm256_or_si256(_mm256_cmpeq_epi8(v,c92),_mm256_cmpeq_epi8(v,c127)));
        if(_mm256_movemask_epi8(bad)) return 0;
        p+=32; n-=32;
    }
    return scalar(p,n);
}
// AVX-512 BW/F is isolated in a targeted function, never globally enabled.
__attribute__((target("avx512f,avx512bw"),noinline))
static int avx512(const unsigned char* p,size_t n) {
    const auto c32=_mm512_set1_epi8(32), c92=_mm512_set1_epi8(92), c127=_mm512_set1_epi8(127);
    while(n>=64) {
        const auto v=_mm512_loadu_si512(p);
        const auto bad=_mm512_cmp_epu8_mask(v,c32,_MM_CMPINT_LT) |
                       _mm512_cmpeq_epi8_mask(v,c92) | _mm512_cmpeq_epi8_mask(v,c127);
        if(bad) return 0;
        p+=64; n-=64;
    }
    return apnc_path_bytes_ok(p,n);
}
static bool use_avx2=false, use_avx512=false;
// Fixed predeclared experimental thresholds; not a production policy.
__attribute__((noinline)) static int adaptive(const unsigned char* p,size_t n) {
    if(use_avx512 && n>=256) return avx512(p,n);
    if(use_avx2 && n>=64) return avx2(p,n);
    return apnc_path_bytes_ok(p,n);
}
static void check(Scan fn,const unsigned char* p,size_t n) {
    if(fn(p,n)!=scalar(p,n)) throw std::runtime_error("scanner mismatch");
}
static size_t verify(Scan fn) {
    size_t cases=0;
    std::array<unsigned char,256> b{};
    for(size_t offset=0;offset<64;++offset) {
        for(size_t n=0;n<=193;++n) {
            auto* p=b.data()+offset;
            std::fill(p,p+n,static_cast<unsigned char>('x'));
            check(fn,p,n); ++cases;
            if(n) for(size_t pos:{size_t(0),n/2,n-1}) {
                for(unsigned v=0;v<256;++v) {
                    p[pos]=static_cast<unsigned char>(v);
                    check(fn,p,n); ++cases;
                }
                p[pos]='x';
            }
        }
    }
    // Guard page: any vector overread beyond the logical end faults the test.
    const long page=sysconf(_SC_PAGESIZE);
    if(page<256) throw std::runtime_error("invalid page size");
    const auto size=static_cast<size_t>(page);
    void* mapping=mmap(nullptr,2*size,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if(mapping==MAP_FAILED) throw std::runtime_error("mmap failed");
    auto* end=static_cast<unsigned char*>(mapping)+size;
    if(mprotect(end,size,PROT_NONE)!=0) {
        munmap(mapping,2*size); throw std::runtime_error("mprotect failed");
    }
    for(size_t n=0;n<=193;++n) {
        auto* p=end-n;
        std::fill(p,end,static_cast<unsigned char>('x'));
        check(fn,p,n); ++cases;
        if(n) {p[n-1]=127;check(fn,p,n);++cases;}
    }
    munmap(mapping,2*size);
    return cases;
}
static double sample(Scan fn,const unsigned char* p,size_t n,size_t loops) {
    unsigned sum=0;
    const auto start=std::chrono::steady_clock::now();
    for(size_t i=0;i<loops;++i) {
        asm volatile("" : : "g"(p) : "memory");
        sum+=static_cast<unsigned>(fn(p,n));
    }
    const auto elapsed=std::chrono::duration<double,std::nano>(std::chrono::steady_clock::now()-start).count();
    if(sum!=loops || elapsed<=0) throw std::runtime_error("invalid sample");
    return elapsed/loops;
}
// PGO training has a disjoint length set and different payload/invalid-byte mix.
// Never execute the timed benchmark or correctness corpus in the training run.
static size_t train(const std::vector<std::pair<const char*,Scan>>& variants) {
    size_t calls=0;
    for(size_t n:{size_t(19),size_t(37),size_t(79),size_t(181),size_t(509),size_t(997),size_t(3071)}) {
        std::vector<unsigned char> bytes(n+1,'q');
        auto* p=bytes.data()+1;
        for(size_t i=0;i<n;++i) p[i]=static_cast<unsigned char>('a'+i%26);
        for(size_t rep=0;rep<4096;++rep) {
            const size_t pos=(rep*131+17)%n;
            const auto prior=p[pos];
            const bool invalid=rep%9==0;
            if(invalid) p[pos]=127;
            for(auto [name,fn]:variants) {
                (void)name;
                if(fn(p,n)!=(invalid?0:1)) throw std::runtime_error("training mismatch");
                ++calls;
            }
            p[pos]=prior;
        }
    }
    return calls;
}
int main(int argc,char** argv) {
    __builtin_cpu_init();
    use_avx2=__builtin_cpu_supports("avx2");
    use_avx512=__builtin_cpu_supports("avx512f") && __builtin_cpu_supports("avx512bw");
    std::vector<std::pair<const char*,Scan>> variants{{"scalar",scalar},{"sse2_asm",apnc_path_bytes_ok}};
    if(use_avx2) variants.emplace_back("avx2_intrinsics",avx2);
    if(use_avx512) variants.emplace_back("avx512_intrinsics",avx512);
    variants.emplace_back("adaptive_experiment",adaptive);
    if(argc==2 && std::string_view(argv[1])=="--train") {
        std::cout<<"training_calls,"<<train(variants)<<"\n";
        return 0;
    }
    if(argc!=1) throw std::runtime_error("unknown benchmark mode");
    std::cout<<"avx2_available,"<<use_avx2<<"\n";
    std::cout<<"avx512bw_available,"<<use_avx512<<"\n";
    for(auto [name,fn]:variants) std::cout<<"verified,"<<name<<","<<verify(fn)<<"\n";
    std::cout<<"length,variant,sample,ns_per_call\n";
    for(size_t n:{size_t(16),size_t(32),size_t(48),size_t(63),size_t(64),size_t(65),size_t(128),size_t(256),size_t(1024),size_t(4096)}) {
        std::vector<unsigned char> bytes(n+1,'x');
        const size_t loops=std::max(size_t(2000),size_t(2000000)/n);
        for(size_t rep=0;rep<11;++rep) {
            for(size_t i=0;i<variants.size();++i) {
                auto [name,fn]=variants[(i+rep)%variants.size()];
                const auto ns=sample(fn,bytes.data()+1,n,loops);
                std::cout<<n<<","<<name<<","<<rep<<","<<ns<<"\n";
            }
        }
    }
}
