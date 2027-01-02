#include <algorithm>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <numeric>
#include <random>
#include <vector>
#include <string>
#include <stdexcept>
using namespace std;
string rec(uint32_t i,bool right){
 char id[16];snprintf(id,sizeof id,"%09u",i);
 return string(i%2?"é":"A")+","+id+","+(right&&i%97==0?"y":i%100==0?"\"q,\n\"\"é\"\"\"":"x");
}
int main(int argc,char**argv){try{
 uint32_t n=stoul(argv[2]);bool generate=string(argv[1])=="gen";
 vector<uint32_t> ids;if(generate){ids.resize(n);iota(ids.begin(),ids.end(),0);}
 for(int side=0;side<2;++side){
  if(generate){ofstream out(argv[3+side],ios::binary);out<<"region,id,value\n";if(side)shuffle(ids.begin(),ids.end(),mt19937(1401));for(auto i:ids)out<<rec(i,side)<<'\n';if(!out)throw runtime_error("write");}
  else {ifstream in(argv[3+side],ios::binary);string a,b;getline(in,a);if(a!="region,id,value")throw runtime_error("header");vector<bool> seen(n);uint64_t count=0;while(getline(in,a)){auto c=a.find(',');auto d=a.find(',',c+1);if(c==string::npos||d==string::npos)throw runtime_error("columns");uint64_t i=stoull(a.substr(c+1,d-c-1));if(i>=n||seen[i])throw runtime_error("key");seen[i]=true;if(i%100==0&&!(side&&i%97==0)){if(!getline(in,b))throw runtime_error("multiline");a+='\n'+b;}if(a!=rec(i,side))throw runtime_error("record");++count;}if(count!=n)throw runtime_error("count");}
 }cout<<(generate?"generated":"oracle verified")<<" "<<n<<" per side\n";
 }catch(exception&e){cerr<<e.what()<<'\n';return 1;}}
