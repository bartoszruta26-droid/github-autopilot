// Experimental APNC1 kernel; no host or repository authorization.
#include "../apnc_abi.h"
#include <cstring>
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <iterator>
#include <string>
#include <string_view>
#include <unordered_set>
using std::string;
using std::string_view;
constexpr string_view magic="APNC1\n";
constexpr size_t max_input=1024*1024, max_rows=10000;
#if defined(AP_USE_ADAPTIVE)
#ifndef AP_SCAN_CEILING
#error "Explicit experimental SIMD ceiling required"
#endif
static_assert(AP_SCAN_CEILING==128 || AP_SCAN_CEILING==256 || AP_SCAN_CEILING==512);
extern "C" int apnc_adaptive_scan(const unsigned char*,size_t,unsigned) noexcept;
#elif defined(AP_USE_NEON)
extern "C" int apnc_neon_scan(const unsigned char*,size_t,bool) noexcept;
#elif defined(AP_USE_ASM)
extern "C" int apnc_path_bytes_ok(const unsigned char*,size_t);
#endif

static bool path_bytes_ok(string_view s) {
#if defined(AP_USE_ADAPTIVE)
    return apnc_adaptive_scan(reinterpret_cast<const unsigned char*>(s.data()),s.size(),AP_SCAN_CEILING)==1;
#elif defined(AP_USE_NEON)
    return apnc_neon_scan(reinterpret_cast<const unsigned char*>(s.data()),s.size(),true)==1;
#elif defined(AP_USE_ASM)
    return apnc_path_bytes_ok(reinterpret_cast<const unsigned char*>(s.data()),s.size())==1;
#else
    for(unsigned char c:s) if(c<32 || c==127 || c==92) return false;
    return true;
#endif
}
static bool component(string_view s) { return !s.empty() && s!="." && s!=".."; }
static bool components(string_view s) {
    for(;;) {
        auto n=s.find('/');
        if(!component(s.substr(0,n))) return false;
        if(n==s.npos) return true;
        s.remove_prefix(n+1);
    }
}
static bool utf8(string_view s) {
    for(size_t i=0;i<s.size();) {
        auto a=static_cast<unsigned char>(s[i++]);
        if(a<0x80) continue;
        size_t n; unsigned cp,minimum;
        if(a>=0xc2 && a<=0xdf) {n=1;cp=a&31;minimum=0x80;}
        else if(a>=0xe0 && a<=0xef) {n=2;cp=a&15;minimum=0x800;}
        else if(a>=0xf0 && a<=0xf4) {n=3;cp=a&7;minimum=0x10000;}
        else return false;
        if(n>s.size()-i) return false;
        while(n--) {
            auto b=static_cast<unsigned char>(s[i++]);
            if((b&0xc0)!=0x80) return false;
            cp=(cp<<6)|(b&63);
        }
        if(cp<minimum || cp>0x10ffff || (cp>=0xd800 && cp<=0xdfff)) return false;
    }
    return true;
}
static bool repo_char(unsigned char c) {
    return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='_'||c=='.'||c=='-'||c=='/';
}
static bool sha_char(unsigned char c) { return (c>='0'&&c<='9')||(c>='a'&&c<='f'); }

__attribute__((noinline)) static bool canonicalize(string_view frame,string& out,bool reuse=true) {
    if(frame.size()>max_input || !frame.starts_with(magic)) return false;
    auto body=frame.substr(magic.size());
    if((!body.empty()&&body.back()!='\n')||std::count(body.begin(),body.end(),'\n')>static_cast<long>(max_rows)) return false;
    out=magic;
    std::unordered_set<string_view> raw;
    std::unordered_set<string> seen;
    while(!body.empty()) {
        auto e=body.find('\n');
        auto line=body.substr(0,e);
        body.remove_prefix(e+1);
        if(reuse && raw.contains(line)) continue;
        auto t=line.find('\t');
        if(t==line.npos) return false;
        auto u=line.find('\t',t+1);
        if(u==line.npos || line.find('\t',u+1)!=line.npos) return false;
        auto repo=line.substr(0,t), sha=line.substr(t+1,u-t-1), path=line.substr(u+1);
        auto slash=repo.find('/');
        if(slash==repo.npos || repo.find('/',slash+1)!=repo.npos ||
           !component(repo.substr(0,slash))||!component(repo.substr(slash+1))||
           !std::all_of(repo.begin(),repo.end(),repo_char)||
           sha.size()!=40||!std::all_of(sha.begin(),sha.end(),sha_char)||
           !path_bytes_ok(path)||!components(path)||!utf8(path)) return false;
        if(reuse) raw.insert(line);
        string key(line);
        for(size_t i=0;i<repo.size();++i) if(key[i]>='A'&&key[i]<='Z') key[i]+=32;
        if(seen.insert(key).second) {out+=key;out+='\n';}
    }
    return true;
}
extern "C" uint32_t apnc_abi_version() noexcept { return 1; }
extern "C" int32_t apnc_canonicalize(const uint8_t* input,size_t len,uint8_t* output,
                                    size_t capacity,size_t* written,uint32_t reuse) noexcept {
    if(!written) return 3;
    *written=0;
    if(!input||!output||len>max_input||capacity>max_input||reuse>1) return 3;
    try {
        string result;
        if(!canonicalize(string_view(reinterpret_cast<const char*>(input),len),result,reuse==1)) return 2;
        if(result.size()>capacity) return 4;
        std::memcpy(output,result.data(),result.size());
        *written=result.size();
        return 0;
    } catch(...) {return 3;}
}
#ifndef AP_FFI_ONLY
int main(int argc,char** argv) {
    size_t loops=0;
    if(argc!=1) {
        if(argc!=3||string_view(argv[1])!="--kernel") return 2;
        char* end=nullptr;
        auto n=std::strtoul(argv[2],&end,10);
        if(end==argv[2]||*end||n<1||n>1000) return 2;
        loops=n;
    }
    string input; input.reserve(4096);
    std::ios::sync_with_stdio(false);
    char block[8192];
    while(input.size()<=max_input && std::cin) {
        auto n=std::min(sizeof block,max_input+1-input.size());
        std::cin.read(block,static_cast<std::streamsize>(n));
        input.append(block,static_cast<size_t>(std::cin.gcount()));
    }
    if(std::cin.bad()) return 3;
    string out;
    if(!canonicalize(input,out)) {std::cerr<<"APNC1 invalid frame\n";return 2;}
    if(loops) {
        auto start=std::chrono::steady_clock::now();
        for(size_t i=0;i<loops;++i) {
            string value;
            if(!canonicalize(input,value)||value!=out) return 2;
            // Keep the result observable without timing any I/O.
            asm volatile("" : : "g"(value.data()) : "memory");
        }
        auto elapsed=std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-start).count();
        std::cerr<<elapsed<<"\n";
    }
    std::cout.write(out.data(),static_cast<std::streamsize>(out.size()));
    return std::cout?0:3;
}

#endif
