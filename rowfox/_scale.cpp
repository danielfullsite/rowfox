#define PY_SSIZE_T_CLEAN
#include <Python.h>
// Experimental opt-in native partitioned CSV worker. Invoked only in an isolated process.
// Same key and column sets, UTF-8 quoted CSV, composite keys, exact text only.
// Literal field equality. SHA256 is evidence, not an equality oracle. Stable local inputs only.
#include <array>
#include <algorithm>
#include <map>
#include <queue>
#include <set>
#include <cstring>
#include <chrono>
#include <csignal>
#include <charconv>
#include <limits>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <memory>
#include <openssl/evp.h>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <sys/resource.h>
#include <unordered_map>
#include <vector>
#include <cstdlib>
namespace fs=std::filesystem;
#ifndef ROWFOX_BUCKETS
#define ROWFOX_BUCKETS 256
#endif
#ifndef ROWFOX_SPILL_BUFFER
#define ROWFOX_SPILL_BUFFER 65536
#endif
constexpr size_t buckets=ROWFOX_BUCKETS, bucket_cap=100000, field_cap=131072, buffer_size=ROWFOX_SPILL_BUFFER, line_cap=1024*1024, bucket_bytes_cap=32*1024*1024;
using Clock=std::chrono::steady_clock;
// The handler only sets a flag; all I/O and cleanup happen in normal control flow.
volatile std::sig_atomic_t interrupted=0;
void on_signal(int) noexcept { interrupted=1; }
void check_cancel(){if(interrupted)throw std::runtime_error("cancelled");}
struct Limits {uintmax_t spill=8ULL*1024*1024*1024, reserve=256ULL*1024*1024, partition= bucket_bytes_cap;};
uintmax_t parse_bytes(std::string_view value){uintmax_t n=0;auto r=std::from_chars(value.data(),value.data()+value.size(),n);if(value.empty()||r.ec!=std::errc{}||r.ptr!=value.data()+value.size())throw std::runtime_error("invalid byte budget");return n;}
Limits parse_limits(int argc,char**argv){Limits l;for(int i=4;i<argc;i+=2){if(i+1>=argc)throw std::runtime_error("missing budget value");std::string_view opt=argv[i];auto n=parse_bytes(argv[i+1]);if(opt=="--max-spill-bytes")l.spill=n;else if(opt=="--min-free-bytes")l.reserve=n;else if(opt=="--max-partition-bytes")l.partition=n;else throw std::runtime_error("unknown budget option");}if(!l.spill||!l.partition||l.partition>bucket_bytes_cap)throw std::runtime_error("invalid configured resource budget");return l;}
void require_space(const fs::path& root,uintmax_t bytes,uintmax_t reserve){auto avail=fs::space(root).available;if(avail==uintmax_t(-1)||bytes>avail||reserve>avail-bytes)throw std::runtime_error("insufficient free scratch space");}
void require_descriptors(){struct rlimit lim{};if(getrlimit(RLIMIT_NOFILE,&lim)!=0)throw std::runtime_error("cannot read descriptor budget");if(lim.rlim_cur==RLIM_INFINITY)return;uintmax_t used=24;std::error_code ec;auto fdpath=fs::path("/proc/self/fd");if(fs::is_directory(fdpath,ec)){used=0;for(fs::directory_iterator it(fdpath,ec),end;!ec&&it!=end;it.increment(ec))++used;if(ec)used=24;}const uintmax_t required=std::max<uintmax_t>(32,used+8);if(lim.rlim_cur<required)throw std::runtime_error("insufficient file descriptor budget before spill");}
uintmax_t checked_sum(uintmax_t a,uintmax_t b){if(b>std::numeric_limits<uintmax_t>::max()-a)throw std::runtime_error("size overflow");return a+b;}

struct Temp { fs::path path; explicit Temp(const fs::path& root){auto s=(root/"rowfox-spill-XXXXXX").string(); std::vector<char> m(s.begin(),s.end());m.push_back(0);if(!::mkdtemp(m.data()))throw std::runtime_error("cannot create scratch directory");path=m.data();} void cleanup(){std::error_code e;fs::remove_all(path,e);if(e)throw std::runtime_error("spill cleanup failed");path.clear();} ~Temp(){if(!path.empty()){std::error_code e;fs::remove_all(path,e);}} };
struct Snapshot { uintmax_t size; fs::file_time_type mtime; explicit Snapshot(const fs::path&p):size(fs::file_size(p)),mtime(fs::last_write_time(p)){} bool still(const fs::path&p)const{return size==fs::file_size(p)&&mtime==fs::last_write_time(p);} };
std::string hash_file(const fs::path&p){std::ifstream f(p,std::ios::binary);if(!f)throw std::runtime_error("cannot read input");std::unique_ptr<EVP_MD_CTX,decltype(&EVP_MD_CTX_free)> c(EVP_MD_CTX_new(),EVP_MD_CTX_free);if(!c||EVP_DigestInit_ex(c.get(),EVP_sha256(),nullptr)!=1)throw std::runtime_error("SHA256 init failed");std::vector<char> buf(1<<20);while(f){check_cancel();f.read(buf.data(),buf.size());auto count=f.gcount();if(count&&EVP_DigestUpdate(c.get(),buf.data(),count)!=1)throw std::runtime_error("SHA256 update failed");}if(f.bad())throw std::runtime_error("input I/O error");unsigned char out[EVP_MAX_MD_SIZE];unsigned len=0;if(EVP_DigestFinal_ex(c.get(),out,&len)!=1)throw std::runtime_error("SHA256 finish failed");std::ostringstream o;o<<std::hex<<std::setfill('0');for(unsigned i=0;i<len;i++)o<<std::setw(2)<<unsigned(out[i]);return o.str();}
using Fields=std::vector<std::string>;
using View=std::string_view;
bool blank_utf8(View v){
    bool nonblank=false;
    for(size_t i=0;i<v.size();){
        unsigned char c=v[i++];uint32_t cp=c;size_t n=0;unsigned char lo=0x80,hi=0xbf;
        if(c>=0xc2&&c<=0xdf){n=1;cp=c&31;}else if(c>=0xe0&&c<=0xef){n=2;cp=c&15;if(c==0xe0)lo=0xa0;if(c==0xed)hi=0x9f;}
        else if(c>=0xf0&&c<=0xf4){n=3;cp=c&7;if(c==0xf0)lo=0x90;if(c==0xf4)hi=0x8f;}
        else if(c>=128)throw std::runtime_error("invalid UTF-8");
        if(n>v.size()-i)throw std::runtime_error("truncated UTF-8");
        for(size_t j=0;j<n;++j){unsigned char d=v[i++];if(d<(j?0x80:lo)||d>(j?0xbf:hi))throw std::runtime_error("invalid UTF-8");cp=(cp<<6)|(d&63);}
        bool space=(cp>=9&&cp<=13)||(cp>=0x1c&&cp<=0x20)||cp==0x85||cp==0xa0||cp==0x1680||(cp>=0x2000&&cp<=0x200a)||cp==0x2028||cp==0x2029||cp==0x202f||cp==0x205f||cp==0x3000;
        nonblank|=!space;
    }
    return !nonblank;
}
struct Reader{
    std::ifstream in;
    std::vector<char> buf;
    std::string raw;
    Fields fields;
    explicit Reader(const fs::path&p,bool strip_bom=false):in(p,std::ios::binary),buf(line_cap+1){
        if(!in)throw std::runtime_error("cannot open input");
        if(strip_bom){
            char prefix[3];in.read(prefix,3);
            if(in.gcount()!=3||std::memcmp(prefix,"\xef\xbb\xbf",3)!=0){in.clear();in.seekg(0);if(!in)throw std::runtime_error("cannot rewind input");}
        }
    }
    bool next(){
        raw.clear();fields.clear();std::string field;enum State{Start,Plain,Quoted,Closed};State state=Start;
        bool any=false;
        for(;;){
            in.getline(buf.data(),std::streamsize(buf.size()));
            if(in.bad()||(in.fail()&&!in.eof()))throw std::runtime_error("physical line bound or I/O failure");
            size_t n=size_t(in.gcount());bool newline=!in.eof();
            if(!n&&!newline){if(!any)return false;throw std::runtime_error("unterminated quoted row");}
            if(newline)--n;
            if(raw.size()+n+size_t(newline)>line_cap)throw std::runtime_error("logical row bound exceeded");
            raw.append(buf.data(),n);if(newline)raw+='\n';
            any=true;
            // CRLF is a record terminator outside quotes; retain CR inside quotes.
            for(size_t i=0;i<n;++i){
                char c=buf[i];
                if(state==Quoted){if(c=='"')state=Closed;else field+=c;}
                else if(state==Closed){
                    if(c=='"'){field+='"';state=Quoted;}
                    else if(c==','){fields.push_back(std::move(field));field.clear();state=Start;}
                    else if(c=='\r'&&i+1==n&&newline){}
                    else throw std::runtime_error("invalid quoted field boundary");
                }else if(c==','){fields.push_back(std::move(field));field.clear();state=Start;}
                else if(c=='\r'&&i+1==n&&newline){}
                else if(c=='\r')throw std::runtime_error("unsupported bare CR");
                else if(c=='"'&&state==Start)state=Quoted;
                else{field+=c;state=Plain;}
                if(field.size()>field_cap||fields.size()>=1000)throw std::runtime_error("field/column bound exceeded");
            }
            if(state==Quoted){if(!newline)throw std::runtime_error("unterminated quoted field");field+='\n';continue;}
            fields.push_back(std::move(field));
            for(const auto&f:fields)blank_utf8(f);
            if(raw.empty()||raw=="\n"||raw=="\r\n")throw std::runtime_error("blank record");
            return true;
        }
    }
};
struct Schema{Fields names;std::vector<size_t> keys;};
Schema header(Reader& r,const Fields& keynames){
    if(!r.next())throw std::runtime_error("missing header");
    auto names=r.fields;
    std::set<std::string> unique;
    for(auto& f:names)if(blank_utf8(f)||!unique.insert(f).second)throw std::runtime_error("invalid header");
    Schema schema{names,{}};
    for(auto& k:keynames){auto p=std::find(names.begin(),names.end(),k);if(p==names.end())throw std::runtime_error("missing key");schema.keys.push_back(size_t(p-names.begin()));}
    if(names.size()<=schema.keys.size())throw std::runtime_error("no value fields");
    return schema;
}
std::string key_for(const Fields& row,const Schema&s){
    if(row.size()!=s.names.size())throw std::runtime_error("row width mismatch");
    std::string key;
    for(auto i:s.keys){
        const auto& v=row[i];if(blank_utf8(v))throw std::runtime_error("blank key");
        uint32_t n=uint32_t(v.size());for(int j=0;j<4;++j)key+=char(n>>(8*j));key+=v;
    }
    return key;
}
Fields key_parts(const Fields& row,const Schema&s){Fields out;for(auto i:s.keys)out.push_back(row[i]);return out;}
uint64_t hash_key(View s){uint64_t h=14695981039346656037ULL;for(unsigned char c:s){h^=c;h*=1099511628211ULL;}return h;}
fs::path bucket_path(const fs::path&root,char side,size_t i){return root/(std::string(1,side)+"-"+std::to_string(i)+".csv");}
void append_buffer(const fs::path& path,const fs::path& root,View data,const Limits& limits){
    check_cancel();require_space(root,data.size(),limits.reserve);
    std::ofstream out(path,std::ios::binary|std::ios::app);
    if(!out)throw std::runtime_error("cannot open spill");
    out.write(data.data(),std::streamsize(data.size()));out.close();if(!out)throw std::runtime_error("spill write failed");
}
struct Split{uint64_t count=0,max_bucket=0;Schema schema;};
Split split(const fs::path&input,const fs::path&root,char side,const Limits& limits,uintmax_t& written,const Fields&keys){
    Reader r(input,true);Split result;result.schema=header(r,keys);
    std::array<uint64_t,buckets> counts{},bytes{};std::vector<std::string> pending(buckets);std::vector<fs::path> paths;
    for(size_t i=0;i<buckets;++i)paths.push_back(bucket_path(root,side,i));
    while(r.next()){
        if((result.count&4095)==0){check_cancel();require_space(root,0,limits.reserve);}
        if(result.count>=100000000)throw std::runtime_error("row admission exceeded");
        auto key=key_for(r.fields,result.schema);size_t b=hash_key(key)%buckets;
        if(r.raw.back()!='\n')r.raw+='\n';
        size_t n=r.raw.size();if(n>limits.spill-written)throw std::runtime_error("spill budget exceeded");written+=n;bytes[b]+=n;
        if(++counts[b]>bucket_cap||bytes[b]>limits.partition)throw std::runtime_error("partition admission exceeded");
        ++result.count;auto& batch=pending[b];
        if(n>buffer_size-batch.size()&&!batch.empty()){append_buffer(paths[b],root,batch,limits);batch.clear();}
        if(n>buffer_size)append_buffer(paths[b],root,r.raw,limits);
        else{if(batch.capacity()<buffer_size)batch.reserve(buffer_size);batch+=r.raw;}
    }
    if(!result.count)throw std::runtime_error("empty dataset");
    for(size_t i=0;i<buckets;++i){append_buffer(paths[i],root,pending[i],limits);result.max_bucket=std::max(result.max_bucket,counts[i]);}
    return result;
}
using Table=std::unordered_map<std::string,Fields>;
Table read_partition(const fs::path&p,const Schema&s,const Limits& limits){
    if(fs::file_size(p)>limits.partition)throw std::runtime_error("partition admission exceeded");
    Reader r(p);Table t;t.reserve(bucket_cap);
    while(r.next()){if((t.size()&4095)==0)check_cancel();if(t.size()>=bucket_cap)throw std::runtime_error("partition row bound");
        auto k=key_for(r.fields,s);if(!t.try_emplace(std::move(k),r.fields).second)throw std::runtime_error("duplicate key");}
    return t;
}
std::string quote(View v){std::string s="\"";const char* hex="0123456789abcdef";for(unsigned char c:v){if(c=='"'||c=='\\'){s+='\\';s+=char(c);}else if(c<32){s+="\\u00";s+=hex[c>>4];s+=hex[c&15];}else s+=char(c);}return s+'"';}
#include "scale_decimal.hpp"
struct Finding{int kind;Fields key;size_t column=0;std::string before,after;};
bool operator<(const Finding&a,const Finding&b){if(a.kind!=b.kind)return a.kind<b.kind;if(a.key!=b.key)return a.key<b.key;return a.column<b.column;}
size_t finding_bytes(const Finding& f){
    size_t n=f.before.size()+f.after.size()+256;
    for(const auto& k:f.key)n+=k.size()+32;
    return n;
}
void retain(std::priority_queue<Finding>& h,Finding f,size_t& retained_bytes){
    if(h.size()==5000&&!(f<h.top()))return;
    if(h.size()==5000){retained_bytes-=finding_bytes(h.top());h.pop();}
    auto n=finding_bytes(f);
    if(n>16ULL*1024*1024-retained_bytes)throw std::runtime_error("finding memory budget exceeded");
    retained_bytes+=n;h.push(std::move(f));
}
void row_json(std::ostream&o,const Fields& k){if(k.size()==1)o<<quote(k[0]);else{ o<<'[';for(size_t i=0;i<k.size();++i){if(i)o<<',';o<<quote(k[i]);}o<<']';}}
static int scale_main(int argc,char**argv){try{
    interrupted=0;
    if(argc<8)throw std::runtime_error("usage: source candidate scratch key-count numeric-count tolerance keys... numeric-fields...");
    std::signal(SIGINT,on_signal);std::signal(SIGTERM,on_signal);require_descriptors();Limits limits;
    limits.spill=8ULL*1024*1024*1024;limits.partition=bucket_bytes_cap;
    const auto nk=parse_bytes(argv[4]),nn=parse_bytes(argv[5]);
    if(nk<1||nk>8||nn>1000||uintmax_t(argc)!=7+nk+nn)throw std::runtime_error("invalid argument counts");
    const auto tolerance=FixedDecimal::parse(argv[6]);
    if(tolerance.negative)throw std::runtime_error("negative tolerance");
    Fields keys,numeric;
    for(size_t i=0;i<nk;++i){View key(argv[7+i]);if(blank_utf8(key)||std::find(keys.begin(),keys.end(),key)!=keys.end())throw std::runtime_error("invalid keys");keys.emplace_back(key);}
    for(size_t i=0;i<nn;++i){View field(argv[7+nk+i]);if(blank_utf8(field)||std::find(keys.begin(),keys.end(),field)!=keys.end()||std::find(numeric.begin(),numeric.end(),field)!=numeric.end())throw std::runtime_error("invalid numeric columns");numeric.emplace_back(field);}
    auto start=Clock::now();fs::path a=argv[1],b=argv[2];Snapshot sa(a),sb(b);
    auto bytes=checked_sum(checked_sum(sa.size,sb.size),2);if(bytes>limits.spill)throw std::runtime_error("spill admission budget exceeded");require_space(argv[3],bytes,limits.reserve);
    auto ah=hash_file(a),bh=hash_file(b);Temp temp(argv[3]);uintmax_t written=0;
    auto x=split(a,temp.path,'a',limits,written,keys),y=split(b,temp.path,'b',limits,written,keys);
    std::vector<size_t> nl,nr;
    std::vector<int> num_at_left(x.schema.names.size(),-1);
    auto column=[](const Schema& s,const std::string& name){
        auto p=std::find(s.names.begin(),s.names.end(),name);
        return p==s.names.end()?s.names.size():size_t(p-s.names.begin());
    };
    for(size_t i=0;i<numeric.size();++i){
        size_t l=column(x.schema,numeric[i]),r=column(y.schema,numeric[i]);
        if(l==x.schema.names.size()||r==y.schema.names.size())throw std::runtime_error("numeric column missing");
        nl.push_back(l);nr.push_back(r);num_at_left[l]=int(i);
    }
    std::vector<std::pair<size_t,size_t>> common;
    std::vector<FixedDecimal> sum_a(nn),sum_b(nn);
    uint64_t mc=0,ac=0,matched=0,changed=0,cc=0,sc=0;std::priority_queue<Finding> findings;size_t retained_bytes=0;
    for(size_t l=0;l<x.schema.names.size();++l){
        const auto& name=x.schema.names[l];size_t r=column(y.schema,name);
        if(r==y.schema.names.size()){++sc;retain(findings,{0,{},l},retained_bytes);}
        else if(std::find(x.schema.keys.begin(),x.schema.keys.end(),l)==x.schema.keys.end())common.push_back({l,r});
    }
    for(size_t r=0;r<y.schema.names.size();++r)if(column(x.schema,y.schema.names[r])==x.schema.names.size()){
        ++sc;retain(findings,{1,{},r},retained_bytes);
    }
    if(common.empty())throw std::runtime_error("no shared value columns");
    for(size_t i=0;i<buckets;++i){
        check_cancel();auto left=read_partition(bucket_path(temp.path,'a',i),x.schema,limits),right=read_partition(bucket_path(temp.path,'b',i),y.schema,limits);
        for(auto& [key,row]:left){
            auto it=right.find(key);
            if(it==right.end()){
                for(size_t j=0;j<nn;++j)sum_a[j].add(FixedDecimal::parse(row[nl[j]]));
                ++mc;retain(findings,{2,key_parts(row,x.schema)},retained_bytes);continue;
            }
            ++matched;bool difference=false;
            for(auto [l,r]:common){
                const auto& va=row[l];const auto& vb=it->second[r];bool bad=va!=vb;
                int pos=num_at_left[l];
                if(pos>=0){
                    auto da=FixedDecimal::parse(va);auto db=bad?FixedDecimal::parse(vb):da;
                    sum_a[pos].add(da);sum_b[pos].add(db);bad=da.differs(db,tolerance);
                }
                if(bad){difference=true;++cc;retain(findings,{4,key_parts(row,x.schema),l,va,vb},retained_bytes);}
            }
            changed+=difference;
        }
        for(auto& [key,row]:right)if(left.find(key)==left.end()){
            for(size_t j=0;j<nn;++j)sum_b[j].add(FixedDecimal::parse(row[nr[j]]));
            ++ac;retain(findings,{3,key_parts(row,y.schema)},retained_bytes);
        }
    }
    if(!sa.still(a)||!sb.still(b)||ah!=hash_file(a)||bh!=hash_file(b))throw std::runtime_error("input changed");
    uintmax_t spill=0;for(auto&f:fs::directory_iterator(temp.path))spill+=f.file_size();if(spill!=written)throw std::runtime_error("spill discrepancy");temp.cleanup();check_cancel();
    std::vector<Finding> sorted;while(!findings.empty()){sorted.push_back(findings.top());findings.pop();}std::reverse(sorted.begin(),sorted.end());
    auto total=mc+ac+cc+sc;auto seconds=std::chrono::duration<double>(Clock::now()-start).count();struct rusage usage{};getrusage(RUSAGE_SELF,&usage);
    std::cout<<"{\"status\":\""<<(total?"FAIL":"PASS")<<"\",\"source_rows\":"<<x.count<<",\"candidate_rows\":"<<y.count<<",\"matched_rows\":"<<matched<<",\"missing_rows\":"<<mc<<",\"added_rows\":"<<ac<<",\"changed_rows\":"<<changed<<",\"findings_total\":"<<total<<",\"source_sha256\":\""<<ah<<"\",\"candidate_sha256\":\""<<bh<<"\",\"spill_bytes\":"<<spill<<",\"max_partition_rows\":"<<std::max(x.max_bucket,y.max_bucket)<<",\"time_seconds\":"<<seconds<<",\"peak_rss_mib\":"<<usage.ru_maxrss/1024.0<<",\"findings\":[";
    for(size_t i=0;i<sorted.size();++i){
        const auto& f=sorted[i];if(i)std::cout<<',';
        std::cout<<"{\"code\":\"" << (f.kind==0?"MISSING_COLUMN":f.kind==1?"ADDED_COLUMN":f.kind==2?"MISSING_ROW":f.kind==3?"ADDED_ROW":"CHANGED_CELL")<<"\"";
        if(f.kind<2)std::cout<<",\"field\":"<<quote((f.kind==0?x.schema.names:y.schema.names)[f.column]);
        else{std::cout<<",\"row\":";row_json(std::cout,f.key);
            if(f.kind==4)std::cout<<",\"field\":"<<quote(x.schema.names[f.column])<<",\"expected\":"<<quote(f.before)<<",\"actual\":"<<quote(f.after);}
        std::cout<<'}';
    }
    std::cout<<"],\"numeric_totals\":[";
    for(size_t j=0;j<nn;++j){
        if(j)std::cout<<',';
        std::cout<<"{\"field\":"<<quote(numeric[j])<<",\"source_scaled\":"<<quote(sum_a[j].scaled_integer())<<",\"candidate_scaled\":"<<quote(sum_b[j].scaled_integer())
            <<",\"source_frac\":"<<sum_a[j].frac<<",\"candidate_frac\":"<<sum_b[j].frac<<",\"equal\":"<<(sum_a[j].equal(sum_b[j])?"true":"false")<<'}';
    }
    std::cout<<"]}\n";return total?1:0;
}catch(const std::exception&e){std::cout<<"{\"status\":\"INVALID\"}\n";std::cerr<<e.what()<<'\n';return 2;}}

// Private worker entry. The caller is an isolated, resource-limited child.
static PyObject* run_worker(PyObject*,PyObject* arg){
    if(!PyList_CheckExact(arg)||PyList_Size(arg)<7||PyList_Size(arg)>1014){
        PyErr_SetString(PyExc_ValueError,"invalid worker arguments");return nullptr;
    }
    try{
        std::vector<std::string> storage{"rowfox-scale-worker"};
        for(Py_ssize_t i=0;i<PyList_Size(arg);++i){
            Py_ssize_t len=0;const char* v=PyUnicode_AsUTF8AndSize(PyList_GetItem(arg,i),&len);
            if(!v)return nullptr;
            if(std::memchr(v,0,size_t(len))){PyErr_SetString(PyExc_ValueError,"NUL worker argument");return nullptr;}
            storage.emplace_back(v,len);
        }
        std::vector<char*> args;for(auto& v:storage)args.push_back(v.data());
        const int code=scale_main(int(args.size()),args.data());
        std::cout.flush();std::cerr.flush();
        return PyLong_FromLong(code);
    }catch(const std::bad_alloc&){return PyErr_NoMemory();}
}
static PyMethodDef methods[]={{"run_worker",run_worker,METH_O,"Private process worker."},{nullptr,nullptr,0,nullptr}};
static struct PyModuleDef module={PyModuleDef_HEAD_INIT,"_scale",nullptr,-1,methods};
PyMODINIT_FUNC PyInit__scale(){return PyModule_Create(&module);}
