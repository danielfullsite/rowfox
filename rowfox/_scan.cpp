// Exact, unquoted ASCII CSV/TSV gate. All views refer to immutable Python bytes.
// Keep keys and record offsets only. Never use a digest to decide equivalence.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <algorithm>
#include <deque>
#if defined(__SSE2__) || defined(_M_X64)
#include <emmintrin.h>
#endif
#include <cstdint>
#include <functional>
#include <future>
#include <thread>
#include <utility>
#include <string_view>
#include <string>
#include <stdexcept>
#include <type_traits>
#include <vector>
using View = std::string_view;
using Fields = std::vector<View>;
namespace {
struct Unsupported {};
void require(bool ok) { if (!ok) throw std::invalid_argument("Invalid CSV"); }
bool blank(View s) { return s.find_first_not_of(" \t\r\n\v\f\x1c\x1d\x1e\x1f")==View::npos; }
bool digit(char c) { return c >= '0' && c <= '9'; }
View canonical(View v) {
    bool neg = !v.empty() && v.front()=='-';
    if (neg || (!v.empty() && v.front()=='+')) v.remove_prefix(1);
    size_t i=0;
    while (i<v.size() && digit(v[i])) ++i;
    require(i>0 && i<=60);
    if (i<v.size()) {
        require(v[i]=='.' && i+1<v.size() && v.size()-i-1<=30);
        for (size_t j=i+1; j<v.size(); ++j) require(digit(v[j]));
        while (v.back()=='0') v.remove_suffix(1);
        if (v.back()=='.') v.remove_suffix(1);
    }
    // Sign is compared separately except for zero.
    while (!v.empty() && v.front()=='0') v.remove_prefix(1);
    return v;
}
bool equal_decimal(View a, View b) {
    auto x=canonical(a), y=canonical(b);
    return x==y && (x.empty() || (a.front()=='-')==(b.front()=='-'));
}
struct Record { uint32_t key, length, start, size; };
struct Table {
    View bytes;
    char sep;
    Fields names;
    std::vector<Record> rows;
    std::vector<size_t> numbers;
    size_t id;
    bool ordered=true;
    View key(const Record& r) const { return bytes.substr(r.key,r.length); }
    View line(const Record& r) const { return bytes.substr(r.start,r.size); }
    void split(View s, Fields& out) const {
        out.clear();
        while (true) {
            auto n=s.find(sep);
            auto field=s.substr(0,n);
            require(field.size()<=131072 && out.size()<1000);
            out.push_back(field);
            if (n==View::npos) break;
            s.remove_prefix(n+1);
        }
    }
    size_t locate(View s) const {
        return std::find(names.begin(),names.end(),s)-names.begin();
    }
    Table(View data, char delim, View keyname, const Fields& numeric):bytes(data),sep(delim) {
        require(data.size()<=512u*1024*1024);
        if (data.substr(0,3)=="\xef\xbb\xbf") data.remove_prefix(3);
        if (data.find('"')!=View::npos) throw Unsupported{};
        for (unsigned char c:data) if (c>=128) throw Unsupported{};
        Fields cells;
        bool descending=true;
        while (!data.empty()) {
            auto n=data.find('\n');
            View s=data.substr(0,n);
            if (!s.empty() && s.back()=='\r') s.remove_suffix(1);
            if (s.find('\r')!=View::npos) throw Unsupported{};
            require(!s.empty());
            data.remove_prefix(n==View::npos ? data.size() : n+1);
            if (names.empty()) {
                split(s,names);
                for (size_t i=0;i<names.size();++i)
                    require(!blank(names[i]) && locate(names[i])==i);
                id=locate(keyname);
                require(id<names.size());
                for (auto name:numeric) {
                    auto pos=locate(name);
                    require(pos<names.size() && pos!=id);
                    numbers.push_back(pos);
                }
                continue;
            }
            split(s,cells);
            require(cells.size()==names.size() && !blank(cells[id]));
            for (auto j:numbers) canonical(cells[j]);
            View k=cells[id];
            if (!rows.empty()) {
                auto previous=key(rows.back());
                if(previous>=k)ordered=false;
                if(previous<=k)descending=false;
            }
            require(rows.size()<10000000);
            rows.push_back({uint32_t(k.data()-bytes.data()),uint32_t(k.size()),
                            uint32_t(s.data()-bytes.data()),uint32_t(s.size())});
        }
        require(!names.empty() && !rows.empty());
        if(!ordered && descending){std::reverse(rows.begin(),rows.end());ordered=true;}
    }
    void sort_and_validate() {
        if(!ordered) {
            std::sort(rows.begin(),rows.end(),[this](auto a,auto b){return key(a)<key(b);});
            for(size_t i=1;i<rows.size();++i)require(key(rows[i-1])!=key(rows[i]));
            ordered=true;
        }
    }
};
// A bounded, exact flat index for disorder. Hashes locate candidates only;
// full original key bytes are always compared. Poor probe distributions fall
// back to the deterministic sorted path rather than weaken or hang a check.
struct FlatKeys {
    const Table& table;
    std::vector<uint32_t> slots;
    size_t mask=0;
    explicit FlatKeys(const Table& t):table(t){}
    size_t bucket(View k)const{return std::hash<View>{}(k)&mask;}
    bool build() {
        size_t capacity=1;
        while(capacity<table.rows.size()*2)capacity*=2;
        if(capacity>(size_t(1)<<23))return false;
        slots.assign(capacity,0);mask=capacity-1;
        for(size_t i=0;i<table.rows.size();++i) {
            View k=table.key(table.rows[i]);size_t p=bucket(k);bool placed=false;
            for(unsigned probes=0;probes<128;++probes,p=(p+1)&mask) {
                uint32_t entry=slots[p];
                if(!entry){slots[p]=uint32_t(i+1);placed=true;break;}
                require(table.key(table.rows[entry-1])!=k);
            }
            if(!placed)return false;
        }
        return true;
    }
    // -1: absent. -2: bounded probe exceeded, caller must sort/retry.
    int64_t find(View k)const {
        size_t p=bucket(k);
        for(unsigned probes=0;probes<128;++probes,p=(p+1)&mask) {
            uint32_t entry=slots[p];
            if(!entry)return -1;
            if(table.key(table.rows[entry-1])==k)return int64_t(entry-1);
        }
        return -2;
    }
};
// For equal layouts with strictly increasing keys, merge in place. Fall
// back to indexing both original buffers on the first alignment violation.
bool lockstep(View a, View b, char sep, View key, const Fields& numeric,
              size_t& rows, size_t& changed, size_t& outputs, size_t& matches) {
    auto next = [](View& data) {
        auto n=data.find('\n');
        View s=data.substr(0,n);
        data.remove_prefix(n==View::npos ? data.size() : n+1);
        if (!s.empty() && s.back()=='\r') s.remove_suffix(1);
        if (s.find('\r')!=View::npos) throw Unsupported{};
        require(!s.empty());
        return s;
    };
    auto check = [](View& data) {
        if (data.substr(0,3)=="\xef\xbb\xbf") data.remove_prefix(3);
        if (data.find('"')!=View::npos) throw Unsupported{};
        // Unsigned OR allows vectorization without relying on platform SIMD.
        unsigned char high=0;
        for (unsigned char c:data) high|=c;
        if (high>=128) throw Unsupported{};
    };
    check(a); check(b);
    auto header=next(a);
    if (header!=next(b)) return false;
    Fields names,x,y;
    auto fields = [sep](View s, Fields& out) {
        out.clear();
        for (;;) {
            auto n=s.find(sep);
            View part=s.substr(0,n);
            require(part.size()<=131072 && out.size()<1000);
            out.push_back(part);
            if (n==View::npos) return;
            s.remove_prefix(n+1);
        }
    };
    fields(header,names);
    require(names.size()>1);
    size_t id=names.size();
    std::vector<unsigned char> number(names.size());
    for (size_t j=0;j<names.size();++j) {
        require(!blank(names[j]) && std::find(names.begin(),names.begin()+j,names[j])==names.begin()+j);
        if (names[j]==key) id=j;
    }
    require(id<names.size());
    for (auto n:numeric) {
        auto pos=std::find(names.begin(),names.end(),n);
        require(pos!=names.end() && n!=key);
        number[pos-names.begin()]=1;
    }
    View previous;
    while (!a.empty() && !b.empty()) {
        auto left=next(a),right=next(b);
        // For short unquoted lines the whole line fits within a field's
        // limit. An identical line needs only width and key validation.
        if (!id && numeric.empty() && left.size()<=131072 && left==right) {
            auto first=left.find(sep);
            require(first!=View::npos);
            View k=left.substr(0,first);
            require(!blank(k));
            if(previous>=k)return false;
            previous=k;
            size_t width=2;
            for(size_t at=first+1;(at=left.find(sep,at))!=View::npos;++at)++width;
            require(width==names.size() && ++rows<=10000000);
            continue;
        }
        fields(left,x);
        require(x.size()==names.size() && !blank(x[id]));
        if (previous>=x[id]) return false;
        previous=x[id];
        require(++rows<=10000000);
        if (left==right) {
            for (size_t j=0;j<x.size();++j) if (number[j]) canonical(x[j]);
        } else {
            fields(right,y);
            require(y.size()==names.size());
            if (x[id]!=y[id]) return false;
            bool difference=false;
            for (size_t j=0;j<x.size();++j) {
                bool same=number[j] ? equal_decimal(x[j],y[j]) : x[j]==y[j];
                difference |= !same;
            }
            changed+=difference;
        }
    }
    // Appended or removed tails need no second full scan when every
    // remaining key is strictly greater than the last matched key.
    if (!rows) return false;
    outputs=matches=rows;
    View& tail=a.empty()?b:a;
    size_t& count=a.empty()?outputs:rows;
    while(!tail.empty()) {
        fields(next(tail),x);
        require(x.size()==names.size() && !blank(x[id]));
        if(previous>=x[id])return false;
        previous=x[id];
        require(++count<=10000000);
        for(size_t j=0;j<x.size();++j)if(number[j])canonical(x[j]);
    }
    return true;
}
// Conservative single-line quoted/UTF-8 path. Unsupported syntax is
// delegated to Python's strict CSV reader; never guess at CSV dialects.
bool utf8_compare(View a, View b, char sep, View key, const Fields& numeric,
                          size_t& rows, size_t& changed, size_t& outputs, size_t& matches) {
    auto validate=[](View v) {
        // Strict scalar UTF-8 validation without allocating a decoded copy.
        // Invalid sequences fall through to the Python decoder and fail closed.
        size_t i=0;
        auto continuation=[](unsigned char c){return c>=0x80&&c<=0xbf;};
        while(i<v.size()) {
#if defined(__SSE2__) || defined(_M_X64)
            while(v.size()-i>=16) {
                auto chunk=_mm_loadu_si128(reinterpret_cast<const __m128i*>(v.data()+i));
                if(_mm_movemask_epi8(chunk))break;
                i+=16;
            }
            if(i==v.size())break;
#endif
            unsigned char c=v[i++];
            if(c<=0x7f)continue;
            size_t extra=0;unsigned char low=0x80,high=0xbf;
            if(c>=0xc2&&c<=0xdf)extra=1;
            else if(c>=0xe0&&c<=0xef) {
                extra=2;
                if(c==0xe0)low=0xa0;
                if(c==0xed)high=0x9f;
            } else if(c>=0xf0&&c<=0xf4) {
                extra=3;
                if(c==0xf0)low=0x90;
                if(c==0xf4)high=0x8f;
            } else throw Unsupported{};
            if(v.size()-i<extra)throw Unsupported{};
            unsigned char first=v[i++];
            if(first<low||first>high)throw Unsupported{};
            for(size_t j=1;j<extra;++j)
                if(!continuation(static_cast<unsigned char>(v[i++])))throw Unsupported{};
        }
    };
    validate(a);validate(b);
    if (a.substr(0,3)=="\xef\xbb\xbf") a.remove_prefix(3);
    if (b.substr(0,3)=="\xef\xbb\xbf") b.remove_prefix(3);
    auto next=[](View& rest) {
        auto n=rest.find('\n');View line=rest.substr(0,n);
        rest.remove_prefix(n==View::npos?rest.size():n+1);
        if (!line.empty() && line.back()=='\r')line.remove_suffix(1);
        if (line.empty() || line.find('\r')!=View::npos)throw Unsupported{};
        return line;
    };
    auto fields=[sep,&numeric](View line, Fields& out) {
        out.clear();
        for (;;) {
            View field;
            size_t end;
            if (!line.empty() && line.front()=='"') {
                auto close=line.find('"',1);
                // Retain doubled quotes in place. Unquoted fields containing
                // quotes fall back, so the encoding is injective for accepted cells.
                while (numeric.empty() && close!=View::npos && close+1<line.size() && line[close+1]=='"')
                    close=line.find('"',close+2);
                if (close==View::npos || (close+1<line.size() && line[close+1]!=sep))throw Unsupported{};
                field=line.substr(1,close-1);end=close+1;
            } else {
                end=line.find(sep);
                field=line.substr(0,end);
                if (field.find('"')!=View::npos)throw Unsupported{};
            }
            if (field.size()>131072 || out.size()>=1000)throw Unsupported{};
            out.push_back(field);
            if (end==View::npos || end==line.size())return;
            line.remove_prefix(end+1);
        }
    };
    auto ascii=[](View v){for(unsigned char c:v)if(c>=128)return false;return true;};
    if(a.empty()||b.empty())return false;
    View ah=next(a),bh=next(b);
    Fields names,x,y;
    fields(ah,names);
    fields(bh,y);
    if (names!=y) return false;
    if(names.size()<2)return false;
    size_t id=names.size();
    std::vector<unsigned char> number(names.size());
    for(size_t j=0;j<names.size();++j) {
        if(names[j].find('"')!=View::npos||!ascii(names[j])||blank(names[j])||std::find(names.begin(),names.begin()+j,names[j])!=names.begin()+j)return false;
        if(names[j]==key)id=j;
    }
    if(id==names.size())return false;
    for(auto n:numeric) {
        auto it=std::find(names.begin(),names.end(),n);
        if(it==names.end()||n==key)return false;
        number[it-names.begin()]=1;
    }
    if (numeric.empty()) {
        // Text-only exports may be in any order, with additions and removals.
        // Store views into the two live Python byte buffers, never copies.
        using Entry=std::pair<View,View>;
        // Keep source order for the common case of a mostly unchanged
        // export. A candidate can reuse a validated line only in full.
        std::vector<Entry> entries;
        Fields cells;
        auto extract=[&](View line) {
            fields(line,cells);
            if(cells.size()!=names.size() || !ascii(cells[id]) || blank(cells[id]) ||
               cells[id].find('"')!=View::npos) throw Unsupported{};
            return cells[id];
        };
        // Bounded common shape: first key unquoted, plain fields followed
        // by at most one final quoted field. Every other shape is parsed in full.
        auto source_key=[&](View line) -> View {
            if (!id && line.size()<=131072 && !line.empty() && line.front()!='"') {
                auto quote=line.find('"');
                auto prefix=line.substr(0,quote);
                bool shape=quote==View::npos ||
                    (quote>0 && line[quote-1]==sep && quote+1<line.size() &&
                     line.back()=='"' && line.find('"',quote+1)==line.size()-1);
                if (shape) {
                    auto first=prefix.find(sep);
                    size_t n=0,i=0;
#if defined(__SSE2__) || defined(_M_X64)
                    const auto target=_mm_set1_epi8(sep);
                    for (;prefix.size()-i>=16;i+=16) {
                        auto chunk=_mm_loadu_si128(reinterpret_cast<const __m128i*>(prefix.data()+i));
                        unsigned m=unsigned(_mm_movemask_epi8(_mm_cmpeq_epi8(chunk,target)));
                        // Portable population count on a 16-bit mask.
                        m -= (m>>1)&0x5555u;
                        m = (m&0x3333u)+((m>>2)&0x3333u);
                        m = (m+(m>>4))&0x0f0fu;
                        n += (m+(m>>8))&0x1fu;
                    }
#endif
                    for (;i<prefix.size();++i) n+=prefix[i]==sep;
                    if (first!=View::npos && n+1==names.size()) {
                        auto k=prefix.substr(0,first);
                        if (ascii(k) && !blank(k)) return k;
                    }
                }
            }
            return extract(line);
        };
        while(!a.empty()) {
            auto line=next(a);
            if((entries.size()+1)*names.size()>8000000)throw Unsupported{};
            entries.emplace_back(source_key(line),line);
        }
        rows=entries.size();
        if(!rows || b.empty())throw Unsupported{};
        // Mark source entries on first match. Check candidate-only
        // keys separately so even a tiny source can accept many additions.
        Fields additions;
        size_t capacity=1;
        while(capacity<2*rows)capacity*=2;
        std::vector<uint32_t> slots(capacity);
        std::vector<unsigned char> seen(rows);
        auto locate=[&](View k)->uint32_t& {
            size_t pos=std::hash<View>{}(k)&(capacity-1);
            for(unsigned probe=0;probe<128;++probe,pos=(pos+1)&(capacity-1)) {
                auto& slot=slots[pos];
                if(!slot || entries[slot-1].first==k)return slot;
            }
            throw Unsupported{};
        };
        for(size_t i=0;i<rows;++i) {
            auto& slot=locate(entries[i].first);
            require(!slot);
            slot=uint32_t(i+1);
        }
        size_t cursor=0;
        while(!b.empty()) {
            auto line=next(b);
            if(++outputs*names.size()>8000000)throw Unsupported{};
            size_t pos=cursor;
            if(pos>=rows || entries[pos].second!=line) {
                auto k=extract(line);
                auto& slot=locate(k);
                if(!slot) {
                    additions.push_back(k);
                    continue;
                }
                pos=slot-1;
                require(pos<rows && !seen[pos]);
                fields(entries[pos].second,x);
                changed+=x!=cells;
            }
            require(!seen[pos]);
            seen[pos]=1;
            cursor=pos+1;
            ++matches;
        }
        std::sort(additions.begin(),additions.end());
        require(std::adjacent_find(additions.begin(),additions.end())==additions.end());
        return true;
    }
    View previous;
    while(!a.empty()&&!b.empty()) {
        auto left=next(a),right=next(b);
        fields(left,x);
        if(x.size()!=names.size()||!ascii(x[id])||blank(x[id])||previous>=x[id])return false;
        previous=x[id];
        // Preserve the portable cell limit in this new pathway.
        if(++rows>10000000 || rows*names.size()>8000000)return false;
        if(left==right) {
            for(size_t j=0;j<x.size();++j)if(number[j])canonical(x[j]);
        } else {
            fields(right,y);
            if(y.size()!=names.size()||x[id]!=y[id])return false;
            bool difference=false;
            for(size_t j=0;j<x.size();++j)
                difference|=!(number[j]?equal_decimal(x[j],y[j]):x[j]==y[j]);
            changed+=difference;
        }
    }
    matches=outputs=rows;
    return rows && a.empty()&&b.empty();
}
PyObject* run(PyObject*, PyObject* args) {
    const char *left,*right,*id;
    Py_ssize_t la,lb,li;
    int sa,sb;
    PyObject* numeric;
    if (!PyArg_ParseTuple(args,"y#y#iis#O!",&left,&la,&right,&lb,&sa,&sb,&id,&li,&PyTuple_Type,&numeric))
        return nullptr;
    try {
        Fields nums;
        for (Py_ssize_t i=0;i<PyTuple_GET_SIZE(numeric);++i) {
            Py_ssize_t n;
            auto p=PyUnicode_AsUTF8AndSize(PyTuple_GET_ITEM(numeric,i),&n);
            if (!p) return nullptr;
            nums.emplace_back(p,n);
        }
        size_t count=0,diff=0;
        try {
            size_t outputs=0,matches=0;
            if (sa==sb && lockstep(View(left,la),View(right,lb),char(sa),View(id,li),nums,count,diff,outputs,matches))
                return Py_BuildValue("(nnnni)",Py_ssize_t(count),Py_ssize_t(outputs),Py_ssize_t(matches),Py_ssize_t(diff),0);
        } catch (Unsupported&) {
            count=diff=0;
            size_t outputs=0,matches=0;
            if (sa==sb && utf8_compare(View(left,la),View(right,lb),char(sa),View(id,li),nums,count,diff,outputs,matches))
                return Py_BuildValue("(nnnni)",Py_ssize_t(count),Py_ssize_t(outputs),Py_ssize_t(matches),Py_ssize_t(diff),0);
            throw;
        }
        auto pair=[&](){
            if(la+lb>=16*1024*1024 && std::thread::hardware_concurrency()>1) {
                auto left_job=std::async(std::launch::async,[&](){return Table(View(left,la),char(sa),View(id,li),nums);});
                Table right_table(View(right,lb),char(sb),View(id,li),nums);
                return std::pair<Table,Table>{left_job.get(),std::move(right_table)};
            }
            return std::pair<Table,Table>{Table(View(left,la),char(sa),View(id,li),nums),Table(View(right,lb),char(sb),View(id,li),nums)};
        }();
        auto& a=pair.first;auto& b=pair.second;
        std::vector<std::pair<size_t,size_t>> common;
        std::vector<bool> number(a.names.size(),false);
        for (auto i:a.numbers) number[i]=true;
        for (size_t i=0;i<a.names.size();++i) {
            auto j=b.locate(a.names[i]);
            if (i!=a.id && j<b.names.size()) common.emplace_back(i,j);
        }
        require(!common.empty());
        bool schema=common.size()+1!=a.names.size() || a.names.size()!=b.names.size();
        bool aligned=a.names==b.names && sa==sb;
        auto differs=[&](const Record& r,const Record& s,Fields& x,Fields& y) {
            if(aligned && a.line(r)==b.line(s))return false;
            a.split(a.line(r),x);b.split(b.line(s),y);
            for(auto [u,v]:common)
                if(x[u]!=y[v] && !(number[u]&&equal_decimal(x[u],y[v])))return true;
            return false;
        };
        size_t matched=0,changed=0;
        bool hash_done=false;
        if(!a.ordered||!b.ordered) {
            // Ordered source keys are already strictly unique. Otherwise build
            // an independent source index to validate every key, even absent ones.
            FlatKeys ai(a),bi(b);
            if((a.ordered||ai.build())&&bi.build()) {
                struct Counts {size_t matched=0,changed=0;bool ok=true;};
                auto scan=[&](size_t start,size_t end){
                    Counts c;Fields x,y;
                    for(size_t i=start;i<end;++i) {
                        const auto& r=a.rows[i];
                        int64_t j=bi.find(a.key(r));
                        if(j==-2){c.ok=false;break;}
                        if(j>=0){++c.matched;c.changed+=differs(r,b.rows[size_t(j)],x,y);}
                    }
                    return c;
                };
                unsigned workers=(a.rows.size()>=200000)?std::min(4u,std::max(1u,std::thread::hardware_concurrency())):1;
                std::vector<std::future<Counts>> jobs;
                for(unsigned n=1;n<workers;++n)
                    jobs.emplace_back(std::async(std::launch::async,scan,a.rows.size()*n/workers,a.rows.size()*(n+1)/workers));
                auto first=scan(0,a.rows.size()/workers);
                hash_done=first.ok;matched=first.matched;changed=first.changed;
                for(auto& job:jobs){auto c=job.get();hash_done&=c.ok;matched+=c.matched;changed+=c.changed;}
            }
        }
        if(!hash_done) {
            matched=changed=0;
            a.sort_and_validate();b.sort_and_validate();
            size_t i=0,j=0;Fields x,y;
            while(i<a.rows.size() && j<b.rows.size()) {
                auto& r=a.rows[i];auto& s=b.rows[j];
                int cmp=a.key(r).compare(b.key(s));
                if(cmp<0){++i;continue;}
                if(cmp>0){++j;continue;}
                ++matched;++i;++j;changed+=differs(r,s,x,y);
            }
        }
        return Py_BuildValue("(nnnni)",Py_ssize_t(a.rows.size()),Py_ssize_t(b.rows.size()),
                             Py_ssize_t(matched),Py_ssize_t(changed),int(schema));
    } catch (Unsupported&) { Py_RETURN_NONE; }
    catch (const std::bad_alloc&) {return PyErr_NoMemory();}
    catch (const std::exception&) {return PyErr_Format(PyExc_ValueError,"Invalid key, decimal, column, row width or size limit.");}
}
// Strict scalar UTF-8 preflight for the indexed simple-quoted path.
bool ascii_only(View v){unsigned char high=0;for(unsigned char c:v)high|=c;return high<128;}
void strict_utf8(View v){
    size_t i=0;
    auto continuation=[](unsigned char c){return c>=0x80&&c<=0xbf;};
    while(i<v.size()){
#if defined(__SSE2__) || defined(_M_X64)
        while(v.size()-i>=16) {
            auto chunk=_mm_loadu_si128(reinterpret_cast<const __m128i*>(v.data()+i));
            if(_mm_movemask_epi8(chunk))break;
            i+=16;
        }
        if(i==v.size())break;
#endif
        unsigned char c=v[i++];if(c<=0x7f)continue;
        size_t extra=0;unsigned char low=0x80,high=0xbf;
        if(c>=0xc2&&c<=0xdf)extra=1;
        else if(c>=0xe0&&c<=0xef){extra=2;if(c==0xe0)low=0xa0;if(c==0xed)high=0x9f;}
        else if(c>=0xf0&&c<=0xf4){extra=3;if(c==0xf0)low=0x90;if(c==0xf4)high=0x8f;}
        else throw Unsupported{};
        if(v.size()-i<extra)throw Unsupported{};
        unsigned char first=v[i++];if(first<low||first>high)throw Unsupported{};
        for(size_t n=1;n<extra;++n)if(!continuation(static_cast<unsigned char>(v[i++])))throw Unsupported{};
    }
}
// Native composite and disordered simple-quoted keys. Key views retain exact boundaries;
// neither concatenated strings nor hashes are accepted as proof of equality.
struct Part { uint32_t offset, length; };
struct MultiRecord { uint32_t start, size; size_t hash; };
struct MultiTable {
    View bytes; char sep;
    Fields names;
    std::vector<size_t> ids,numbers;
    std::vector<MultiRecord> rows;
    std::vector<Part> parts;
    bool ordered=true, simple_text=false;
    size_t width() const {return ids.size();}
    View key(size_t row,size_t i) const {
        const auto& p=parts[row*width()+i];
        return bytes.substr(p.offset,p.length);
    }
    View line(size_t row) const {const auto& r=rows[row];return bytes.substr(r.start,r.size);}
    int cmp(size_t a,const MultiTable& other,size_t b) const {
        for(size_t i=0;i<width();++i){int c=key(a,i).compare(other.key(b,i));if(c)return c;}
        return 0;
    }
    void split(View s, Fields& out) const {
        out.clear();
        if(!simple_text){
            for(;;) {
                auto n=s.find(sep);auto f=s.substr(0,n);
                require(f.size()<=131072&&out.size()<1000);out.push_back(f);
                if(n==View::npos)return;
                s.remove_prefix(n+1);
            }
        }
        // A simple quoted field is a view into the bytes between its
        // opening and closing quotes. Escaped quotes, embedded newlines
        // and ambiguous syntax always delegate to the portable parser.
        for(;;){
            View field;size_t end;
            if(!s.empty()&&s.front()=='"'){
                auto close=s.find('"',1);
                if(close==View::npos||(close+1<s.size()&&s[close+1]!=sep))throw Unsupported{};
                field=s.substr(1,close-1);end=close+1;
            }else{
                end=s.find(sep);field=s.substr(0,end);
                if(field.find('"')!=View::npos)throw Unsupported{};
            }
            // Non-ASCII character counts may be smaller than byte counts:
            // defer borderline sizes rather than rejecting a valid file.
            if(field.size()>131072||out.size()>=1000)throw Unsupported{};
            out.push_back(field);
            if(end==View::npos||end==s.size())return;
            s.remove_prefix(end+1);
        }
    }
    size_t locate(View s) const {return std::find(names.begin(),names.end(),s)-names.begin();}
    bool is_key(size_t i) const {return std::find(ids.begin(),ids.end(),i)!=ids.end();}
    MultiTable(View data,char delim,const Fields& keynames,const Fields& numeric):bytes(data),sep(delim) {
        require(data.size()<=512u*1024*1024);
        if(data.substr(0,3)=="\xef\xbb\xbf")data.remove_prefix(3);
        bool ascii=ascii_only(data);
        simple_text=!ascii||data.find('"')!=View::npos;
        if(!ascii)strict_utf8(data);
        Fields cells;
        while(!data.empty()){
            auto n=data.find('\n');View s=data.substr(0,n);
            data.remove_prefix(n==View::npos?data.size():n+1);
            if(!s.empty()&&s.back()=='\r')s.remove_suffix(1);
            if(s.find('\r')!=View::npos)throw Unsupported{};
            require(!s.empty());
            if(names.empty()){
                split(s,names);
                for(size_t i=0;i<names.size();++i){
                    if(simple_text&&!ascii_only(names[i]))throw Unsupported{};
                    require(!blank(names[i])&&locate(names[i])==i);
                }
                for(auto k:keynames){size_t i=locate(k);require(i<names.size()&&!is_key(i));ids.push_back(i);}
                for(auto k:numeric){size_t i=locate(k);require(i<names.size()&&!is_key(i));numbers.push_back(i);}
                continue;
            }
            split(s,cells);require(cells.size()==names.size()&&rows.size()<10000000&&(rows.size()+1)*ids.size()<=40000000);
            for(auto i:numbers)canonical(cells[i]);
            size_t hash=0x9e3779b9u;
            for(auto i:ids){
                View k=cells[i];if(simple_text&&!ascii_only(k))throw Unsupported{};
                require(!blank(k));
                // The input views remain immutable while indexed. Mix
                // component hashes and lengths but always compare full tuples.
                size_t x=std::hash<View>{}(k);
                hash^=x+size_t(0x9e3779b9u)+(hash<<6)+(hash>>2);
                parts.push_back({uint32_t(k.data()-bytes.data()),uint32_t(k.size())});
            }
            size_t i=rows.size();
            if(i&&ordered&&cmp(i-1,*this,i)>=0)ordered=false;
            rows.push_back({uint32_t(s.data()-bytes.data()),uint32_t(s.size()),hash});
        }
        require(!names.empty()&&!rows.empty());
    }
    std::vector<uint32_t> order() const {
        std::vector<uint32_t> out(rows.size());
        for(size_t i=0;i<out.size();++i)out[i]=uint32_t(i);
        if(!ordered){
            std::sort(out.begin(),out.end(),[this](auto i,auto j){return cmp(i,*this,j)<0;});
            for(size_t i=1;i<out.size();++i)require(cmp(out[i-1],*this,out[i])!=0);
        }
        return out;
    }
};
struct MultiIndex {
    const MultiTable& table;
    std::vector<uint32_t> slots;size_t mask=0;
    explicit MultiIndex(const MultiTable& t):table(t){}
    bool build(){
        size_t cap=1;while(cap<table.rows.size()*2)cap*=2;
        if(cap>(size_t(1)<<23))return false;
        slots.assign(cap,0);mask=cap-1;
        for(size_t i=0;i<table.rows.size();++i){
            size_t p=table.rows[i].hash&mask;bool placed=false;
            for(unsigned probes=0;probes<128;++probes,p=(p+1)&mask){
                auto entry=slots[p];
                if(!entry){slots[p]=uint32_t(i+1);placed=true;break;}
                if(table.rows[entry-1].hash==table.rows[i].hash)require(table.cmp(entry-1,table,i)!=0);
            }
            if(!placed)return false;
        }
        return true;
    }
    int64_t find(const MultiTable& from,size_t row)const{
        size_t hash=from.rows[row].hash,p=hash&mask;
        for(unsigned probes=0;probes<128;++probes,p=(p+1)&mask){
            auto entry=slots[p];if(!entry)return -1;
            if(table.rows[entry-1].hash==hash&&from.cmp(row,table,entry-1)==0)return int64_t(entry-1);
        }
        return -2;
    }
};
PyObject* run_multi(PyObject*,PyObject* args){
    const char *left,*right;Py_ssize_t la,lb;int sa,sb;PyObject *keys,*numeric;
    if(!PyArg_ParseTuple(args,"y#y#iiO!O!",&left,&la,&right,&lb,&sa,&sb,&PyTuple_Type,&keys,&PyTuple_Type,&numeric))return nullptr;
    try{
        Fields names,nums;
        auto load=[](PyObject* tuple,Fields& out){
            for(Py_ssize_t i=0;i<PyTuple_GET_SIZE(tuple);++i){Py_ssize_t n;auto p=PyUnicode_AsUTF8AndSize(PyTuple_GET_ITEM(tuple,i),&n);if(!p)return false;out.emplace_back(p,n);}return true;
        };
        if(!load(keys,names)||!load(numeric,nums))return nullptr;
        require(names.size()>=1&&names.size()<=8);
        auto pair=[&](){
            if(la+lb>=16*1024*1024&&std::thread::hardware_concurrency()>1){
                auto job=std::async(std::launch::async,[&](){return MultiTable(View(left,la),char(sa),names,nums);});
                MultiTable b(View(right,lb),char(sb),names,nums);
                return std::pair<MultiTable,MultiTable>{job.get(),std::move(b)};
            }
            return std::pair<MultiTable,MultiTable>{MultiTable(View(left,la),char(sa),names,nums),MultiTable(View(right,lb),char(sb),names,nums)};
        }();
        auto& a=pair.first;auto& b=pair.second;
        std::vector<std::pair<size_t,size_t>> common;std::vector<bool> number(a.names.size(),false);
        for(auto i:a.numbers)number[i]=true;
        for(size_t i=0;i<a.names.size();++i){auto j=b.locate(a.names[i]);if(!a.is_key(i)&&j<b.names.size())common.emplace_back(i,j);}
        require(!common.empty());
        bool schema=common.size()+a.width()!=a.names.size()||a.names.size()!=b.names.size();
        bool aligned=a.names==b.names&&sa==sb;
        auto differs=[&](size_t i,size_t j,Fields& x,Fields& y){
            if(aligned&&a.line(i)==b.line(j))return false;
            a.split(a.line(i),x);b.split(b.line(j),y);
            for(auto [u,v]:common)if(x[u]!=y[v]&&!(number[u]&&equal_decimal(x[u],y[v])))return true;
            return false;
        };
        size_t matched=0,changed=0;bool hash_done=false;
        if(!a.ordered||!b.ordered){
            MultiIndex ai(a),bi(b);
            if((a.ordered||ai.build())&&bi.build()){
                struct Counts{size_t matched=0,changed=0;bool ok=true;};
                auto scan=[&](size_t start,size_t end){
                    Counts c;Fields x,y;
                    for(size_t i=start;i<end;++i){auto j=bi.find(a,i);if(j==-2){c.ok=false;break;}if(j>=0){++c.matched;c.changed+=differs(i,size_t(j),x,y);}}return c;
                };
                unsigned workers=(a.rows.size()>=200000)?std::min(4u,std::max(1u,std::thread::hardware_concurrency())):1;
                std::vector<std::future<Counts>> jobs;
                for(unsigned n=1;n<workers;++n)jobs.emplace_back(std::async(std::launch::async,scan,a.rows.size()*n/workers,a.rows.size()*(n+1)/workers));
                auto first=scan(0,a.rows.size()/workers);hash_done=first.ok;matched=first.matched;changed=first.changed;
                for(auto& job:jobs){auto c=job.get();hash_done&=c.ok;matched+=c.matched;changed+=c.changed;}
            }
        }
        if(!hash_done){
            matched=changed=0;auto ao=a.order(),bo=b.order();size_t i=0,j=0;Fields x,y;
            while(i<ao.size()&&j<bo.size()){
                auto u=ao[i],v=bo[j];int c=a.cmp(u,b,v);
                if(c<0){++i;continue;}if(c>0){++j;continue;}
                ++matched;changed+=differs(u,v,x,y);++i;++j;
            }
        }
        return Py_BuildValue("(nnnni)",Py_ssize_t(a.rows.size()),Py_ssize_t(b.rows.size()),Py_ssize_t(matched),Py_ssize_t(changed),int(schema));
    }catch(Unsupported&){Py_RETURN_NONE;}
    catch(const std::bad_alloc&){return PyErr_NoMemory();}
    catch(const std::exception&){return PyErr_Format(PyExc_ValueError,"Invalid key, decimal, column, row width or size limit.");}
}
#ifdef ROWFOX_ESCAPE_REPORT_MODULE
#include "canonical_escape_tables.hpp"
PyMethodDef methods[]={{"json_canonical_escape_changes",json_canonical_escape_changes,METH_VARARGS,"Internal exact canonical JSON escape fallback."},{nullptr,nullptr,0,nullptr}};
PyModuleDef mod={PyModuleDef_HEAD_INIT,"_escapescan",nullptr,-1,methods};
#else
#include "text_tables.hpp"
PyMethodDef methods[]={{"inline_changes",inline_changes,METH_VARARGS,"Exact inline worksheet differences."},{"json_changes",json_changes,METH_VARARGS,"Internal exact JSON differences."},{"json_report_changes",json_report_changes,METH_VARARGS,"Internal bounded JSON report differences."},{"json_pair",json_pair,METH_VARARGS,"Internal paired JSON reader."},{"text_table",text_table,METH_VARARGS,"Internal text-only table reader."},{"run",run,METH_VARARGS,"Internal keyed file comparison."},{"run_multi",run_multi,METH_VARARGS,"Internal composite keyed file comparison."},{nullptr,nullptr,0,nullptr}};
PyModuleDef mod={PyModuleDef_HEAD_INIT,"_scan",nullptr,-1,methods};
#endif
}
#ifdef ROWFOX_ESCAPE_REPORT_MODULE
PyMODINIT_FUNC PyInit__escapescan() {return PyModule_Create(&mod);}
#else
PyMODINIT_FUNC PyInit__scan() {return PyModule_Create(&mod);}
#endif
