// Synthetic fixed-width CSV generation; deterministic permutation with multiplier 7.
#include <algorithm>
#include <array>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <numeric>
#include <string>
void put(std::string&buf,uint32_t key,bool changed){char id[9];for(int j=8;j>=0;j--){id[j]='0'+key%10;key/=10;}buf.append(id,9);buf.append(changed?",101.00,MX\n":",100.00,MX\n");}
int main(int argc,char**argv){if(argc!=4)return 2;uint64_t n=std::stoull(argv[1]);if(n==0||n>999999999||std::gcd(n,uint64_t(7))!=1)return 2;std::ofstream a(argv[2],std::ios::binary),b(argv[3],std::ios::binary);if(!a||!b)return 2;a<<"id,amount,region\n";b<<"id,amount,region\n";std::string x,y;x.reserve(1<<20);y.reserve(1<<20);for(uint64_t i=0;i<n;i++){uint64_t k=(i*7)%n+1;put(x,i+1,false);put(y,k,k==n/2);if(x.size()>=(1<<20)){a.write(x.data(),x.size());b.write(y.data(),y.size());x.clear();y.clear();}}a.write(x.data(),x.size());b.write(y.data(),y.size());a.close();b.close();return a&&b?0:2;}
