// Exact, unquoted ASCII CSV/TSV gate. All views refer to immutable Python bytes.
// Keep keys and record offsets only. Never use a digest to decide equivalence.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <algorithm>
#include <cstdint>
#include <string_view>
#include <stdexcept>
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
        bool ordered=true;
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
            if (!rows.empty() && key(rows.back())>=k) ordered=false;
            require(rows.size()<10000000);
            rows.push_back({uint32_t(k.data()-bytes.data()),uint32_t(k.size()),
                            uint32_t(s.data()-bytes.data()),uint32_t(s.size())});
        }
        require(!names.empty() && !rows.empty());
        if (!ordered) {
            std::sort(rows.begin(), rows.end(), [this](auto a,auto b){return key(a)<key(b);});
            for (size_t i=1;i<rows.size();++i) require(key(rows[i-1])!=key(rows[i]));
        }
    }
};
// For equal layouts with strictly increasing keys, merge in place. Fall
// back to indexing both original buffers on the first alignment violation.
bool lockstep(View a, View b, char sep, View key, const Fields& numeric,
              size_t& rows, size_t& changed) {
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
    return rows && a.empty() && b.empty();
}
// Conservative aligned simple-quoted/UTF-8 path. Unsupported syntax is
// delegated to Python's strict CSV reader; never guess at CSV dialects.
bool simple_utf8_lockstep(View a, View b, char sep, View key, const Fields& numeric,
                          size_t& rows, size_t& changed) {
    auto validate=[](View v) {
        // Strict scalar UTF-8 validation without allocating a decoded copy.
        // Invalid sequences fall through to the Python decoder and fail closed.
        size_t i=0;
        auto continuation=[](unsigned char c){return c>=0x80&&c<=0xbf;};
        while(i<v.size()) {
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
    auto fields=[sep](View line, Fields& out) {
        out.clear();
        for (;;) {
            View field;
            size_t end;
            if (!line.empty() && line.front()=='"') {
                auto close=line.find('"',1);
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
    if(ah!=bh)return false;
    Fields names,x,y;
    fields(ah,names);
    if(names.size()<2)return false;
    size_t id=names.size();
    std::vector<unsigned char> number(names.size());
    for(size_t j=0;j<names.size();++j) {
        if(!ascii(names[j])||blank(names[j])||std::find(names.begin(),names.begin()+j,names[j])!=names.begin()+j)return false;
        if(names[j]==key)id=j;
    }
    if(id==names.size())return false;
    for(auto n:numeric) {
        auto it=std::find(names.begin(),names.end(),n);
        if(it==names.end()||n==key)return false;
        number[it-names.begin()]=1;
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
            if (sa==sb && lockstep(View(left,la),View(right,lb),char(sa),View(id,li),nums,count,diff))
                return Py_BuildValue("(nnnni)",Py_ssize_t(count),Py_ssize_t(count),Py_ssize_t(count),Py_ssize_t(diff),0);
        } catch (Unsupported&) {
            count=diff=0;
            if (sa==sb && simple_utf8_lockstep(View(left,la),View(right,lb),char(sa),View(id,li),nums,count,diff))
                return Py_BuildValue("(nnnni)",Py_ssize_t(count),Py_ssize_t(count),Py_ssize_t(count),Py_ssize_t(diff),0);
            throw;
        }
        Table a(View(left,la),char(sa),View(id,li),nums);
        Table b(View(right,lb),char(sb),View(id,li),nums);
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
        Fields x,y;
        size_t i=0,j=0,matched=0,changed=0;
        while (i<a.rows.size() && j<b.rows.size()) {
            auto& r=a.rows[i]; auto& s=b.rows[j];
            int cmp=a.key(r).compare(b.key(s));
            if (cmp<0) {++i;continue;}
            if (cmp>0) {++j;continue;}
            ++matched; ++i; ++j;
            if (aligned && a.line(r)==b.line(s)) continue;
            a.split(a.line(r),x); b.split(b.line(s),y);
            for (auto [u,v]:common) {
                if (x[u]==y[v] || (number[u] && equal_decimal(x[u],y[v]))) continue;
                ++changed; break;
            }
        }
        return Py_BuildValue("(nnnni)",Py_ssize_t(a.rows.size()),Py_ssize_t(b.rows.size()),
                             Py_ssize_t(matched),Py_ssize_t(changed),int(schema));
    } catch (Unsupported&) { Py_RETURN_NONE; }
    catch (const std::bad_alloc&) {return PyErr_NoMemory();}
    catch (const std::exception&) {return PyErr_Format(PyExc_ValueError,"Invalid key, decimal, column, row width or size limit.");}
}
PyMethodDef methods[]={{"run",run,METH_VARARGS,"Internal keyed file comparison."},{nullptr,nullptr,0,nullptr}};
PyModuleDef mod={PyModuleDef_HEAD_INIT,"_scan",nullptr,-1,methods};
}
PyMODINIT_FUNC PyInit__scan() {return PyModule_Create(&mod);}
