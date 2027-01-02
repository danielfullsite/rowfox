// Deterministic Fisher-Yates permutation; generator memory is outside verifier RSS.
// Fixed synthetic literal CSV, nine digit IDs, one changed row.
#include <algorithm>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <random>
#include <numeric>
#include <string>
#include <vector>
uint64_t uniform_below(std::mt19937_64& rng,uint64_t bound){
    // Avoid modulo bias with unsigned rejection; reproducible across standard libraries.
    uint64_t threshold=(uint64_t(0)-bound)%bound;
    uint64_t value;
    do{value=rng();}while(value<threshold);
    return value%bound;
}
void put(std::string& out,uint32_t key,bool changed){
    char id[9];
    for(int j=8;j>=0;--j){id[j]=char('0'+key%10);key/=10;}
    out.append(id,9);
    out.append(changed?",101.00,MX\n":",100.00,MX\n");
}
int main(int argc,char**argv){
    try{
        if(argc!=5)return 2;
        uint64_t n=std::stoull(argv[1]),seed=std::stoull(argv[2]);
        if(n<2||n>100000000)return 2;
        std::vector<uint32_t> perm(n);
        std::iota(perm.begin(),perm.end(),uint32_t(1));
        std::mt19937_64 rng(seed);
        for(uint64_t i=n-1;i>0;--i)
            std::swap(perm[i],perm[uniform_below(rng,i+1)]);
        std::ofstream a(argv[3],std::ios::binary),b(argv[4],std::ios::binary);
        if(!a||!b)return 2;
        a<<"id,amount,region\n";b<<"id,amount,region\n";
        std::string x,y;x.reserve(1<<20);y.reserve(1<<20);
        uint64_t descents=0;
        for(uint64_t i=0;i<n;++i){
            if(i&&perm[i]<perm[i-1])++descents;
            put(x,uint32_t(i+1),false);put(y,perm[i],perm[i]==n/2);
            if(x.size()>=(1<<20)){
                a.write(x.data(),x.size());b.write(y.data(),y.size());
                if(!a||!b)return 2;
                x.clear();y.clear();
            }
        }
        a.write(x.data(),x.size());b.write(y.data(),y.size());a.close();b.close();
        if(!a||!b)return 2;
        std::cout<<"{\"rows\":"<<n<<",\"seed\":"<<seed<<",\"adjacent_descents\":"<<descents<<"}\n";
        return 0;
    }catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 2;}
}
