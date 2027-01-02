// Experimental bounded disk-partition reconciliation. Not production Rowfox.
// Fixed schema id,amount,region; nine-digit ASCII keys; unquoted ASCII values only.
// Literal field equality. SHA256 is evidence, not an equality oracle. Stable local inputs only.
#include <array>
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
constexpr size_t buckets=ROWFOX_BUCKETS, bucket_cap=100000, field_cap=131072, buffer_size=ROWFOX_SPILL_BUFFER, line_cap=2*field_cap+12, bucket_bytes_cap=16*1024*1024;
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
struct Row { uint32_t key;std::string_view values; };
// Read at most the declared row capacity, even when an input omits delimiters/newlines.
bool bounded_line(std::istream& in,std::vector<char>& buffer,std::string_view& line){
    in.getline(buffer.data(),static_cast<std::streamsize>(buffer.size()));
    if(in.bad()||(in.fail()&&!in.eof()))throw std::runtime_error("row exceeds bounded input or I/O failure");
    auto n=in.gcount();if(n==0&&in.eof())return false;
    if(!in.eof())--n; // getline counts the delimiter when it is consumed.
    line=std::string_view(buffer.data(),static_cast<size_t>(n));return true;
}
Row parse(std::string_view line){if(line.size()<11||line[9]!=',')throw std::runtime_error("invalid key or width");uint32_t key=0;for(size_t i=0;i<9;i++){auto c=line[i];if(c<'0'||c>'9')throw std::runtime_error("invalid key");key=10*key+(c-'0');}auto values=line.substr(10);size_t delim=values.find(',');if(delim==std::string_view::npos||values.find(',',delim+1)!=std::string_view::npos||delim>field_cap||values.size()-delim-1>field_cap)throw std::runtime_error("malformed width or oversized field");for(unsigned char c:values)if(c<32||c>126||c=='"')throw std::runtime_error("unsupported literal syntax");return {key,values};}
fs::path bucket_path(const fs::path&root,char side,size_t i){return root/(std::string(1,side)+"-"+std::to_string(i)+".csv");}
struct Split {uint64_t count=0,max_bucket=0;};
// Keep separate bounded buffers, not one file descriptor per bucket.
// The scratch directory is newly owned by this run. Open only one output at a time.
void append_buffer(const fs::path& path,const fs::path& root,std::string_view data,
                   const Limits& limits,bool newline=false){
    check_cancel();
    require_space(root,data.size()+size_t(newline),limits.reserve);
    std::ofstream out(path,std::ios::binary|std::ios::app);
    if(!out)throw std::runtime_error("cannot create or append partition");
    if(!data.empty())out.write(data.data(),static_cast<std::streamsize>(data.size()));
    if(newline)out.put('\n');
    out.close();
    if(!out)throw std::runtime_error("partition write error");
}
Split split(const fs::path&input,const fs::path&root,char side,const Limits& limits,uintmax_t& spill_written){
    static_assert(buffer_size>0,"spill buffer must be nonzero");
    std::array<uint64_t,buckets> counts{},bytes{};
    std::vector<std::string> pending(buckets);
    std::vector<fs::path> paths;
    paths.reserve(buckets);
    for(size_t i=0;i<buckets;i++){
        paths.push_back(bucket_path(root,side,i));
    }
    std::ifstream in(input,std::ios::binary);
    if(!in)throw std::runtime_error("cannot open input");
    std::vector<char> buffer(line_cap+1);
    std::string_view line;
    if(!bounded_line(in,buffer,line)||line!="id,amount,region")throw std::runtime_error("unsupported header");
    Split r;
    while(bounded_line(in,buffer,line)){
        if((r.count&4095)==0){check_cancel();require_space(root,0,limits.reserve);}
        auto x=parse(line);
        size_t b=x.key%buckets;
        auto increment=line.size()+1;
        if(increment>limits.spill-spill_written)throw std::runtime_error("spill byte budget exceeded");
        spill_written+=increment;
        bytes[b]+=increment;
        if(++counts[b]>bucket_cap||bytes[b]>limits.partition)throw std::runtime_error("partition exceeds bounded memory admission");
        ++r.count;
        auto& batch=pending[b];
        if(increment>buffer_size-batch.size()&&!batch.empty()){
            append_buffer(paths[b],root,batch,limits);
            batch.clear();
        }
        if(increment>buffer_size){
            // Oversized-but-valid rows go directly to disk without growing a bucket buffer.
            append_buffer(paths[b],root,line,limits,true);
        }else{
            if(batch.capacity()<buffer_size)batch.reserve(buffer_size);
            batch.append(line.data(),line.size());batch.push_back('\n');
        }
    }
    if(in.bad()||!r.count)throw std::runtime_error("empty or failed input");
    for(size_t i=0;i<buckets;i++){
        // Also create empty bucket files for the matching pass.
        append_buffer(paths[i],root,pending[i],limits);
        if(counts[i]>r.max_bucket)r.max_bucket=counts[i];
    }
    return r;
}
using Table=std::unordered_map<uint32_t,std::string>;
Table read_partition(const fs::path&p,const Limits&limits){std::ifstream f(p,std::ios::binary);if(!f)throw std::runtime_error("cannot read partition");if(fs::file_size(p)>limits.partition)throw std::runtime_error("partition exceeds bounded byte admission");Table m;m.reserve(bucket_cap);std::vector<char> buffer(line_cap+1);std::string_view line;while(bounded_line(f,buffer,line)){if((m.size()&4095)==0)check_cancel();auto row=parse(line);if(m.size()>=bucket_cap)throw std::runtime_error("partition exceeds bounded memory admission");if(!m.try_emplace(row.key,std::string(row.values)).second)throw std::runtime_error("duplicate key");}if(f.bad())throw std::runtime_error("partition read error");return m;}
int main(int argc,char**argv){try{if(argc<4)throw std::runtime_error("usage: executable SOURCE CANDIDATE WORKDIR [--max-spill-bytes N] [--min-free-bytes N] [--max-partition-bytes N]");std::signal(SIGINT,on_signal);std::signal(SIGTERM,on_signal);auto limits=parse_limits(argc,argv);require_descriptors();auto start=Clock::now();fs::path a=argv[1],b=argv[2];Snapshot sa(a),sb(b);auto bytes=checked_sum(checked_sum(sa.size,sb.size),2);if(bytes>limits.spill)throw std::runtime_error("spill admission budget exceeded");require_space(argv[3],bytes,limits.reserve);check_cancel();auto ha=hash_file(a),hb=hash_file(b);Temp temp(argv[3]);uintmax_t written=0;auto left=split(a,temp.path,'a',limits,written),right=split(b,temp.path,'b',limits,written);uint64_t missing=0,added=0,changed=0,matched=0,spill=0;for(auto&x:fs::directory_iterator(temp.path))spill+=x.file_size();for(size_t i=0;i<buckets;i++){check_cancel();auto x=read_partition(bucket_path(temp.path,'a',i),limits),y=read_partition(bucket_path(temp.path,'b',i),limits);for(auto&entry:x){auto it=y.find(entry.first);if(it==y.end())missing++;else{matched++;changed+=entry.second!=it->second;}}for(auto&entry:y)if(x.find(entry.first)==x.end())added++;}if(!sa.still(a)||!sb.still(b))throw std::runtime_error("changed input");if(spill!=written)throw std::runtime_error("spill size discrepancy");check_cancel();temp.cleanup();check_cancel();const bool fail=missing||added||changed;auto seconds=std::chrono::duration<double>(Clock::now()-start).count();struct rusage usage{};getrusage(RUSAGE_SELF,&usage);std::cout<<"{\"status\":\""<<(fail?"FAIL":"PASS")<<"\",\"source_rows\":"<<left.count<<",\"candidate_rows\":"<<right.count<<",\"matched_rows\":"<<matched<<",\"missing_rows\":"<<missing<<",\"added_rows\":"<<added<<",\"changed_rows\":"<<changed<<",\"source_sha256\":\""<<ha<<"\",\"candidate_sha256\":\""<<hb<<"\",\"partitions\":"<<buckets<<",\"max_partition_rows\":"<<std::max(left.max_bucket,right.max_bucket)<<",\"spill_bytes\":"<<spill<<",\"time_seconds\":"<<std::fixed<<std::setprecision(4)<<seconds<<",\"peak_rss_mib\":"<<usage.ru_maxrss/1024.0<<"}\n";return fail?1:0;}catch(const std::exception&e){std::cout<<"{\"status\":\"INVALID\"}\n";std::cerr<<e.what()<<"\n";return 2;}}

