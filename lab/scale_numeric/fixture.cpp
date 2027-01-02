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
static string record(uint32_t i,bool right){
 char id[16];snprintf(id,sizeof id,"%09u",i);
 const string region=i%2?"é":"A";
 if(right)return string(i%97==0?"2":i%100==0?"-0.010":"1")+","+id+","+region+",y";
 return region+","+id+","+(i%100==0?"-0.01":"1")+",x";
}
int main(int argc,char**argv){try{
 if(argc!=5)throw runtime_error("usage: fixture gen|verify n source candidate");
 uint32_t n=stoul(argv[2]);if(!n||n>100000000)throw runtime_error("rows");
 bool generate=string(argv[1])=="gen";if(!generate&&string(argv[1])!="verify")throw runtime_error("mode");
 vector<uint32_t> ids;if(generate){ids.resize(n);iota(ids.begin(),ids.end(),0);}
 for(int side=0;side<2;++side){
  const string header=side?"amount,id,region,newfield":"region,id,amount,obsolete";
  if(generate){ofstream out(argv[3+side],ios::binary);out<<header<<'\n';if(side)shuffle(ids.begin(),ids.end(),mt19937(1401));for(auto i:ids)out<<record(i,side)<<'\n';if(!out)throw runtime_error("write");}
  else {ifstream in(argv[3+side],ios::binary);string a;getline(in,a);if(a!=header)throw runtime_error("header");vector<bool> seen(n);uint64_t count=0;while(getline(in,a)){auto c=a.find(',');auto d=a.find(',',c+1);if(c==string::npos||d==string::npos)throw runtime_error("columns");uint64_t i=stoull(a.substr(c+1,d-c-1));if(i>=n||seen[i])throw runtime_error("key");seen[i]=true;if(a!=record(i,side))throw runtime_error("record");++count;}if(count!=n)throw runtime_error("count");}
 }cout<<(generate?"generated":"oracle verified")<<" "<<n<<" per side\n";
 }catch(exception&e){cerr<<e.what()<<'\n';return 1;}}
