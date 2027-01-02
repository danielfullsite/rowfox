"""Experimental narrow array for scalar/record elements; no STL dynamic DLL."""
from pathlib import Path
import re

ARRAY = r"""
// Internal append-only array. All stored types are trivially destructible.
// new[] keeps alignment, object lifetimes and the platform allocator intact.
template<class T> class CompactArray {
    static_assert(std::is_trivially_destructible_v<T>);
    T* p_=nullptr;
    size_t n_=0,cap_=0;
    static constexpr size_t limit=static_cast<size_t>(PTRDIFF_MAX)/sizeof(T);
    void swap(CompactArray& x) noexcept {
        std::swap(p_,x.p_);std::swap(n_,x.n_);std::swap(cap_,x.cap_);
    }
    void grow(size_t need) {
        if(need<=cap_)return;
        if(need>limit)throw std::bad_alloc{};
        size_t extra=cap_/2+1;
        size_t c=cap_>limit-extra?limit:cap_+extra;
        reserve(c<need?need:c);
    }
public:
    CompactArray()=default;
    explicit CompactArray(size_t n,const T& value=T{}) {assign(n,value);}
    CompactArray(const CompactArray& x) {
        std::unique_ptr<T[]> q(x.n_?new T[x.n_]:nullptr);
        for(size_t i=0;i<x.n_;++i)q[i]=x.p_[i];
        p_=q.release();n_=cap_=x.n_;
    }
    CompactArray(CompactArray&& x) noexcept {swap(x);}
    CompactArray& operator=(const CompactArray& x) {
        if(this!=&x){CompactArray t(x);swap(t);}return *this;
    }
    CompactArray& operator=(CompactArray&& x) noexcept {
        if(this!=&x){CompactArray t(std::move(x));swap(t);}return *this;
    }
    ~CompactArray(){delete[] p_;}
    size_t size() const noexcept{return n_;}
    bool empty() const noexcept{return n_==0;}
    T* data() noexcept{return p_;}
    const T* data()const noexcept{return p_;}
    T* begin() noexcept{return p_;}
    const T* begin()const noexcept{return p_;}
    T* end() noexcept{return n_?p_+n_:p_;}
    const T* end()const noexcept{return n_?p_+n_:p_;}
    T& operator[](size_t i)noexcept{return p_[i];}
    const T& operator[](size_t i)const noexcept{return p_[i];}
    T& back()noexcept{return p_[n_-1];}
    const T& back()const noexcept{return p_[n_-1];}
    void clear()noexcept{n_=0;}
    void reserve(size_t c) {
        if(c<=cap_)return;
        if(c>limit)throw std::bad_alloc{};
        std::unique_ptr<T[]> q(new T[c]);
        if constexpr(std::is_trivially_copyable_v<T>){if(n_)std::memcpy(q.get(),p_,n_*sizeof(T));}
        else for(size_t i=0;i<n_;++i)q[i]=p_[i];
        delete[] p_;p_=q.release();cap_=c;
    }
    void assign(size_t n,T value) {
        reserve(n);
        if constexpr(std::is_integral_v<T>){
            if(value==0){if(n)std::memset(p_,0,n*sizeof(T));}
            else for(size_t i=0;i<n;++i)p_[i]=value;
        }else for(size_t i=0;i<n;++i)p_[i]=value;
        n_=n;
    }
    void push_back(T value) {
        if(n_==limit)throw std::bad_alloc{};
        grow(n_+1);p_[n_++]=std::move(value);
    }
    template<class... A> void emplace_back(A&&... args) {
        push_back(T(std::forward<A>(args)...));
    }
    // Only append from an external immutable range (the three audited callers).
    void insert(T* pos,const T* first,const T* last) {
        if(pos!=end())throw std::bad_alloc{};
        if(first==last)return;
        const size_t count=static_cast<size_t>(last-first);
        if(count>limit-n_)throw std::bad_alloc{};
        grow(n_+count);
        for(size_t i=0;i<count;++i)p_[n_+i]=first[i];
        n_+=count;
    }
    friend bool operator==(const CompactArray& a,const CompactArray& b) {
        if(a.n_!=b.n_)return false;
        for(size_t i=0;i<a.n_;++i)if(!(a[i]==b[i]))return false;
        return true;
    }
    friend bool operator!=(const CompactArray& a,const CompactArray& b){return !(a==b);}
};
"""
SLICE = r"""
static View slice(View v,size_t pos,size_t count=View::npos) {
    if(pos>v.size())throw InvalidInput{};
    const size_t remain=v.size()-pos;
    return View(pos?v.data()+pos:v.data(), count<remain?count:remain);
}
"""

def rewrite(source):
    source=Path(source);header=source.with_name("text_tables.hpp")
    s=source.read_text();t=header.read_text()
    assert s.count("using Fields = std::vector<View>;")==1
    s=s.replace("using Fields = std::vector<View>;",ARRAY+"\nusing Fields = CompactArray<View>;")
    assert s.count("struct InvalidInput {};")==1
    s=s.replace("struct InvalidInput {};","struct InvalidInput {};\n"+SLICE)
    for v in (s,t):
        assert "std::vector<" in v
    s=s.replace("std::vector<bool>","CompactArray<unsigned char>").replace("std::vector<","CompactArray<")
    t=t.replace("std::vector<","CompactArray<")
    # MSVC string_view iterators are not raw pointers even in release mode.
    old="decoded.insert(decoded.end(),piece.begin(),piece.end());"
    if t.count(old)!=1:raise ValueError("Unexpected decoded range")
    t=t.replace(old,"decoded.insert(decoded.end(),piece.data(),piece.data()+piece.size());")
    # All original substr callers use an identifier or member-qualified identifier.
    # Boundaries and clamp-to-remainder are equivalent to string_view::substr.
    pat=r"\b([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\.substr\("
    s,count_s=re.subn(pat,r"slice(\1,",s)
    t,count_t=re.subn(pat,r"slice(\1,",t)
    if count_s<10 or count_t<3 or ".substr(" in s or ".substr(" in t:
        raise ValueError("Unconverted substr caller")
    s=s.replace("#include <vector>\n","#include <cstring>\n")
    source.write_text(s);header.write_text(t)

if __name__=="__main__":
    import sys
    rewrite(sys.argv[1])
