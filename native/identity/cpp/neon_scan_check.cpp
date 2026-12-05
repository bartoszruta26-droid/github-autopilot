// Independent oracle, alignment and guard-page checks for both dispatch modes.
#include <algorithm>
#include <array>
#include <cstddef>
#include <iostream>
#include <stdexcept>
#include <sys/mman.h>
#include <unistd.h>
extern "C" int apnc_neon_scan(const unsigned char*,std::size_t,bool) noexcept;
extern "C" unsigned apnc_neon_scan_capabilities() noexcept;
static void check(const unsigned char* p,std::size_t n,bool enabled) {
    bool expected=true;
    for(std::size_t i=0;i<n;++i) if(p[i]<32 || p[i]==92 || p[i]==127) expected=false;
    if(apnc_neon_scan(p,n,enabled)!=int(expected)) throw std::runtime_error("scanner mismatch");
}
int main() {
    std::cout<<"neonAvailable,"<<apnc_neon_scan_capabilities()<<"\n";
    const long page=sysconf(_SC_PAGESIZE);
    if(page<256) throw std::runtime_error("invalid page size");
    const auto size=static_cast<std::size_t>(page);
    void* mapping=mmap(nullptr,2*size,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if(mapping==MAP_FAILED) throw std::runtime_error("mmap failed");
    auto* end=static_cast<unsigned char*>(mapping)+size;
    if(mprotect(end,size,PROT_NONE)!=0) {
        munmap(mapping,2*size);throw std::runtime_error("mprotect failed");
    }
    for(bool enabled:{false,true}) {
        std::size_t cases=0;
        std::array<unsigned char,96> b{};
        for(std::size_t offset=0;offset<16;++offset) for(std::size_t n=0;n<=65;++n) {
            auto* p=b.data()+offset;
            std::fill(p,p+n,static_cast<unsigned char>('x'));
            check(p,n,enabled);++cases;
            if(n) for(std::size_t pos:{std::size_t(0),n/2,n-1}) {
                for(unsigned v=0;v<256;++v) {
                    p[pos]=static_cast<unsigned char>(v);check(p,n,enabled);++cases;
                }
                p[pos]='x';
            }
        }
        for(std::size_t n=0;n<=65;++n) {
            auto* p=end-n;
            std::fill(p,end,static_cast<unsigned char>('x'));
            check(p,n,enabled);++cases;
            if(n) {p[n-1]=127;check(p,n,enabled);++cases;}
        }
        std::cout<<"verified,"<<enabled<<","<<cases<<"\n";
    }
    munmap(mapping,2*size);
}
