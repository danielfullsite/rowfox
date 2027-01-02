// Independent fixed-fixture oracle, not Rowfox. Reads both complete files.
// Candidate uniqueness uses one bit per expected key; generator has no shared code.
#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string_view>
#include <vector>

struct Proof {uint64_t rows=0,descents=0,changed=0;};
Proof verify(const char* path,uint64_t n,bool candidate){
    std::ifstream input(path,std::ios::binary);
    if(!input)throw std::runtime_error("open failed");
    char header[17];
    if(!input.read(header,sizeof header)||std::string_view(header,sizeof header)!="id,amount,region\n")
        throw std::runtime_error("header mismatch");
    std::vector<uint8_t> seen(candidate?size_t((n+7)/8):0);
    char line[20];Proof proof;uint32_t previous=0;
    while(input.read(line,sizeof line)){
        if(proof.rows>=n)throw std::runtime_error("extra record");
        uint32_t key=0;
        for(int i=0;i<9;++i){
            if(line[i]<'0'||line[i]>'9')throw std::runtime_error("not a numeric key");
            key=key*10+uint32_t(line[i]-'0');
        }
        if(key<1||key>n)throw std::runtime_error("out of range");
        if(candidate){
            uint64_t bit=uint64_t(key)-1;
            uint8_t mask=uint8_t(1u<<(bit%8));
            if(seen[bit/8]&mask)throw std::runtime_error("duplicate key");
            seen[bit/8]|=mask;
        }else if(key!=proof.rows+1)throw std::runtime_error("source order");
        bool changed=candidate&&key==n/2;
        if(std::string_view(line+9,11)!=(changed?",101.00,MX\n":",100.00,MX\n"))
            throw std::runtime_error("unexpected literal record");
        if(proof.rows&&key<previous)++proof.descents;
        previous=key;++proof.rows;proof.changed+=changed;
    }
    if(input.bad()||input.gcount()!=0||!input.eof()||proof.rows!=n)
        throw std::runtime_error("truncated or invalid length");
    return proof;
}
int main(int argc,char**argv){
    try{
        if(argc!=4)return 2;
        uint64_t n=std::stoull(argv[1]);
        if(n<2||n>100000000)return 2;
        auto a=verify(argv[2],n,false),b=verify(argv[3],n,true);
        std::cout<<"{\"source_rows\":"<<a.rows<<",\"candidate_rows\":"<<b.rows
                 <<",\"candidate_descents\":"<<b.descents<<",\"changed\":"<<b.changed<<"}\n";
        return 0;
    }catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 2;}
}
