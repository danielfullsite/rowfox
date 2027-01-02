// Large quote-free CSV with a leading key: locate rows and fields using
// bounded byte searches. Full raw equality is the only sharing criterion.
static bool parse_plain_report(TableViewsT<false>& t,View input,View id,char delim,size_t limit,const TableViewsT<false>* source) {
    auto nonblank=[](View s) {
        if(ascii_only(s))return !blank(s);
        Owned val(text_value(s,false));Owned trim(PyObject_CallMethod(val.p,"strip",nullptr));
        return PyUnicode_GET_LENGTH(trim.p)!=0;
    };
    auto next_line=[&](){
        const size_t lf=input.find('\n');
        const size_t end=lf==View::npos?input.size():lf+1;
        View raw=input.substr(0,end);input.remove_prefix(end);
        View line=raw;
        if(!line.empty()&&line.back()=='\n'){
            line.remove_suffix(1);if(!line.empty()&&line.back()=='\r')line.remove_suffix(1);
        }
        if(line.empty()||line.find('\r')!=View::npos)throw Unsupported{};
        return std::pair<View,View>{raw,line};
    };
    auto fields=[&](View line,auto emit){
        size_t col=0;
        while(true){
            auto next=line.find(delim);View v=line.substr(0,next);
            if(v.size()>limit||col>=1000)throw Unsupported{};
            emit(col++,v);
            if(next==View::npos)break;line.remove_prefix(next+1);
        }
        return col;
    };
    auto header=next_line();
    fields(header.second,[&](size_t,View v){
        if(!nonblank(v)||std::find(t.keys.begin(),t.keys.end(),v)!=t.keys.end())throw Unsupported{};
        t.keys.push_back(v);
    });
    if(t.keys.size()<2||t.keys[0]!=id||(source&&t.keys!=source->keys))throw Unsupported{};
    auto estimate=std::min<size_t>(50000,input.size()/(t.keys.size()+1));
    if(source)estimate=std::min(estimate,source->records.size()+1024);
    t.records.reserve(estimate);t.cells.reserve(std::min<size_t>(1000000,estimate*t.keys.size()));
    if(!source)t.spans.reserve(estimate);
    bool sorted=true;
    TableViewsT<false>::RankIndex index(source);
    auto lookup=[&](View key){
        if(!index.attempted)index.build();
        if(index.slots.empty())return index.binary(key);
        size_t pos=std::hash<View>{}(key)&(index.slots.size()-1);
        for(size_t n=0;n<=32;++n){
            auto rank=index.slots[pos];if(rank==UINT32_MAX)return UINT32_MAX;
            if(source->records[rank].key==key)return rank;
            pos=(pos+1)&(index.slots.size()-1);
        }
        return index.binary(key);
    };
    while(!input.empty()){
        if(t.records.size()>=50000||(t.records.size()+1)*t.keys.size()>1000000)throw Unsupported{};
        auto row=next_line();View raw=row.first,line=row.second,key=line.substr(0,line.find(delim));
        if(key.size()>limit||!nonblank(key))throw Unsupported{};
        if(!t.records.empty()&&key<=t.records.back().key)sorted=false;
        uint32_t rank=UINT32_MAX;
        if(source){
            const size_t n=t.records.size();
            if(n<source->spans.size()&&raw==source->spans[n]){
                const size_t at=n*t.keys.size();t.records.push_back({source->cells[at],at,true});continue;
            }
            if(source->records.size()>=4096){
                rank=lookup(key);
                if(rank!=UINT32_MAX){
                    const auto at=source->records[rank].offset;
                    if(raw==source->spans[at/t.keys.size()]){
                        t.records.push_back({source->cells[at],at,true,rank});continue;
                    }
                }
            }
        }
        const size_t at=t.cells.size();
        if(fields(line,[&](size_t c,View v){if(c>=t.keys.size())throw Unsupported{};t.cells.push_back(v);})!=t.keys.size())throw Unsupported{};
        t.records.push_back({key,at,false,rank});
        if(!source)t.spans.push_back(raw);
    }
    if(t.records.empty())throw Unsupported{};
    if(!sorted&&source&&source->records.size()>=4096){
        using R=TableViewsT<false>::Record;
        std::vector<uint32_t> matched(source->records.size(),UINT32_MAX);std::vector<R> unknown;
        for(size_t i=0;i<t.records.size();++i){
            auto rank=t.records[i].rank;if(rank==UINT32_MAX)rank=lookup(t.records[i].key);
            if(rank==UINT32_MAX)unknown.push_back(t.records[i]);
            else{if(matched[rank]!=UINT32_MAX)return false;matched[rank]=uint32_t(i);}
        }
        std::sort(unknown.begin(),unknown.end(),[](const R&a,const R&b){return a.key<b.key;});
        for(size_t i=1;i<unknown.size();++i)if(unknown[i-1].key==unknown[i].key)return false;
        std::vector<R> ordered;ordered.reserve(t.records.size());size_t u=0;
        for(auto rank:matched)if(rank!=UINT32_MAX){
            const auto& r=t.records[rank];while(u<unknown.size()&&unknown[u].key<r.key)ordered.push_back(unknown[u++]);
            ordered.push_back(r);
        }
        while(u<unknown.size())ordered.push_back(unknown[u++]);t.records.swap(ordered);
    }else if(!sorted)std::sort(t.records.begin(),t.records.end(),[](const auto&a,const auto&b){return a.key<b.key;});
    for(size_t i=1;i<t.records.size();++i)if(t.records[i-1].key==t.records[i].key)return false;
    return true;
}
// Exact subset of Python csv.reader(strict=True, newline="").
// Unsupported shapes (including oversized fields) return to the reference.
static bool parse_csv_report(TableViewsT<false>& t,View input,View id,char delim,size_t limit,const TableViewsT<false>* source=nullptr) {
    strict_utf8(input);
#if PY_VERSION_HEX < 0x030b0000
    // CPython 3.10 csv.reader rejects NUL. Let the reference decide.
    if(input.find(char(0))!=View::npos)throw Unsupported{};
#endif
    if(input.substr(0,3)=="\xef\xbb\xbf")input.remove_prefix(3);
    if(input.empty())throw Unsupported{};
    if(delim==','&&input.size()>=65536&&input.find('"')==View::npos){
        try{TableViewsT<false> plain;bool unique=parse_plain_report(plain,input,id,delim,limit,source);t=std::move(plain);return unique;}
        catch(const Unsupported&){/* fall back to the original grammar */}
    }
    size_t key_col=1000;
    bool sorted=true;
    TableViewsT<false>::RankIndex rank_index(source);
    auto lookup=[&](View key){
        if(!rank_index.attempted)rank_index.build();
        if(rank_index.slots.empty())return rank_index.binary(key);
        size_t pos=std::hash<View>{}(key)&(rank_index.slots.size()-1);
        for(size_t probes=0;probes<=32;++probes){
            auto rank=rank_index.slots[pos];
            if(rank==UINT32_MAX)return UINT32_MAX;
            if(source->records[rank].key==key)return rank;
            pos=(pos+1)&(rank_index.slots.size()-1);
        }
        return rank_index.binary(key);
    };
    auto nonblank=[](View s) {
        if(ascii_only(s))return !blank(s);
        Owned val(text_value(s,false));
        Owned trim(PyObject_CallMethod(val.p,"strip",nullptr));
        return PyUnicode_GET_LENGTH(trim.p)!=0;
    };
    auto field=[&]()->View {
        View value;
        if(!input.empty()&&input.front()=='"') {
            input.remove_prefix(1);
            const char* start=input.data();
            bool doubled=false;
            while(true) {
                auto i=input.find('"');
                if(i==View::npos)throw Unsupported{};
                input.remove_prefix(i+1);
                if(!input.empty()&&input.front()=='"'){doubled=true;input.remove_prefix(1);continue;}
                value=View(start,input.data()-start-1);
                break;
            }
            if(doubled){
                t.decoded.emplace_back();
                auto& decoded=t.decoded.back();
                for(size_t i=0;i<value.size();++i){
                    decoded+=value[i];
                    if(value[i]=='"'){if(i+1>=value.size()||value[++i]!='"')throw Unsupported{};}
                }
                value=decoded;
            }
            if(!input.empty()&&input.front()!=delim&&input.front()!='\r'&&input.front()!='\n')throw Unsupported{};
        } else {
            size_t n=0;
#if defined(__SSE2__) || defined(_M_X64)
            while(input.size()-n>=16){
                auto chunk=_mm_loadu_si128(reinterpret_cast<const __m128i*>(input.data()+n));
                auto stop=_mm_or_si128(_mm_cmpeq_epi8(chunk,_mm_set1_epi8(delim)),
                                      _mm_cmpeq_epi8(chunk,_mm_set1_epi8(34)));
                stop=_mm_or_si128(stop,_mm_or_si128(_mm_cmpeq_epi8(chunk,_mm_set1_epi8(13)),
                                                  _mm_cmpeq_epi8(chunk,_mm_set1_epi8(10))));
                unsigned mask=unsigned(_mm_movemask_epi8(stop));
                if(!mask){n+=16;continue;}
#if defined(__GNUC__)
                n+=__builtin_ctz(mask);
#else
                while(!(mask&1)){mask>>=1;++n;}
#endif
                break;
            }
#endif
            while(n<input.size()&&input[n]!=delim&&input[n]!='\r'&&input[n]!='\n'){
                if(input[n]=='"')throw Unsupported{};
                ++n;
            }
            value=input.substr(0,n);input.remove_prefix(n);
        }
        if(value.size()>limit)throw Unsupported{};
        return value;
    };
    bool header=true;
    while(!input.empty()){
        if(input.front()=='\r'||input.front()=='\n')throw Unsupported{};
        if(!header&&(t.records.size()>=50000||t.cells.size()+t.keys.size()>1000000))throw Unsupported{};
        const char* row_start=input.data();
        size_t offset=t.cells.size(),col=0;
        if(!header&&source&&t.records.size()<source->spans.size()){
            auto span=source->spans[t.records.size()];
            if(span.size()<=input.size()&&(span.size()==input.size()||span.back()=='\n'||span.back()=='\r')
                    &&input.substr(0,span.size())==span
                    && !(span.back()=='\r'&&span.size()<input.size()&&input[span.size()]=='\n')){
                // Exact original row bytes, including the record boundary.
                // The source's cells remain in original file order.
                const size_t first=t.records.size()*t.keys.size();
                input.remove_prefix(span.size());
                View k=source->cells[first+key_col];
                if(!t.records.empty()&&k<=t.records.back().key)sorted=false;
                t.records.push_back({k,first,true});
                continue;
            }
        }
        bool reused=false;
        do {
            if(col>=1000||(!header&&col>=t.keys.size()))throw Unsupported{};
            View v=field();
            if(header){
                if(!nonblank(v)||std::find(t.keys.begin(),t.keys.end(),v)!=t.keys.end())throw Unsupported{};
                if(v==id)key_col=col;
                t.keys.push_back(v);
            }else{
                // On reordered large files with a leading key, reuse a *complete*
                // already validated source record only when every raw byte matches.
                if(col==0&&key_col==0&&source&&source->records.size()>=4096&&
                   (rank_index.attempted||t.records.size()>=source->records.size()||
                    v!=source->cells[t.records.size()*t.keys.size()])){
                    auto rank=lookup(v);
                    if(rank!=UINT32_MAX){
                        const size_t start=source->records[rank].offset;
                        auto span=source->spans[start/t.keys.size()];
                        View rest(row_start,input.data()+input.size()-row_start);
                        if(span.size()<=rest.size()&&(span.size()==rest.size()||span.back()=='\n'||span.back()=='\r')&&
                           rest.substr(0,span.size())==span&&
                           !(span.back()=='\r'&&span.size()<rest.size()&&rest[span.size()]=='\n')){
                            input=rest.substr(span.size());
                            View k=source->cells[start+key_col];
                            if(!t.records.empty()&&k<=t.records.back().key)sorted=false;
                            t.records.push_back({k,start,true});
                            reused=true;break;
                        }
                    }
                }
                t.cells.push_back(v);
            }
            ++col;
            if(input.empty()||input.front()!=delim)break;
            input.remove_prefix(1);
        }while(true);
        if(reused)continue;
        if(!input.empty()){
            char end=input.front();input.remove_prefix(1);
            if(end=='\r'&&!input.empty()&&input.front()=='\n')input.remove_prefix(1);
            else if(end!='\r'&&end!='\n')throw Unsupported{};
        }
        if(header){
            if(t.keys.size()<2||key_col>=t.keys.size())throw Unsupported{};
            if(source&&t.keys!=source->keys)throw Unsupported{};
            header=false;
            size_t est=std::min<size_t>(50000,input.size()/(t.keys.size()+1));
            t.records.reserve(est);t.cells.reserve(std::min<size_t>(1000000,est*t.keys.size()));
        }else{
            if(col!=t.keys.size())throw Unsupported{};
            View k=t.cells[offset+key_col];
            if(!nonblank(k))throw Unsupported{};
            if(!t.records.empty()&&k<=t.records.back().key)sorted=false;
            t.records.push_back({k,offset});
            if(!source)t.spans.emplace_back(row_start,input.data()-row_start);
        }
    }
    if(t.records.empty())throw Unsupported{};
    if(!sorted&&source&&t.records.size()>=4096&&source->records.size()>=4096){
        // Build only after detecting a genuinely unordered large input.
        // Every hash-table hit compares the complete key; no digest equality.
        using R=TableViewsT<false>::Record;
        std::vector<uint32_t> matched(source->records.size(),UINT32_MAX);
        std::vector<R> unknown;
        for(size_t i=0;i<t.records.size();++i){
            auto rank=lookup(t.records[i].key);
            if(rank==UINT32_MAX)unknown.push_back(t.records[i]);
            else{
                if(matched[rank]!=UINT32_MAX)return false;
                matched[rank]=uint32_t(i);
            }
        }
        std::sort(unknown.begin(),unknown.end(),[](const R& a,const R& b){return a.key<b.key;});
        for(size_t i=1;i<unknown.size();++i)if(unknown[i-1].key==unknown[i].key)return false;
        std::vector<R> ordered;ordered.reserve(t.records.size());size_t u=0;
        for(auto rank:matched)if(rank!=UINT32_MAX){
            const auto& r=t.records[rank];
            while(u<unknown.size()&&unknown[u].key<r.key)ordered.push_back(unknown[u++]);
            ordered.push_back(r);
        }
        while(u<unknown.size())ordered.push_back(unknown[u++]);
        t.records.swap(ordered);
    }else if(!sorted)std::sort(t.records.begin(),t.records.end(),[](const auto& x,const auto& y){return x.key<y.key;});
    for(size_t i=1;i<t.records.size();++i)if(t.records[i-1].key==t.records[i].key)return false;
    return true;
}
// Large quote-free CSV. Validate widths and key uniqueness up front, but
// retain only whole-row views. Materialize cell boundaries only for differing
// matched rows; exact full-byte equality is the sole skipping criterion.
static PyObject* lazy_csv_report(View a,View b,View id,size_t limit) {
    struct Row {View key,line;};
    auto prepare=[](View v){
        if(v.find('"')!=View::npos)throw Unsupported{};
        strict_utf8(v);
#if PY_VERSION_HEX < 0x030b0000
        if(v.find(char(0))!=View::npos)throw Unsupported{};
#endif
        if(v.substr(0,3)=="\xef\xbb\xbf")v.remove_prefix(3);
        return v;
    };
    auto line=[](View& v){
        auto n=v.find('\n');size_t end=n==View::npos?v.size():n+1;
        View r=v.substr(0,end);v.remove_prefix(end);
        if(!r.empty()&&r.back()=='\n'){r.remove_suffix(1);if(!r.empty()&&r.back()=='\r')r.remove_suffix(1);}
        if(r.empty()||r.find('\r')!=View::npos)throw Unsupported{};
        return r;
    };
    auto nonblank=[](View s){
        if(ascii_only(s))return !blank(s);
        Owned val(text_value(s,false));Owned trim(PyObject_CallMethod(val.p,"strip",nullptr));
        return PyUnicode_GET_LENGTH(trim.p)!=0;
    };
    auto fields=[&](View r,auto emit){
        size_t count=0;
        while(true){
            auto n=r.find(',');View f=r.substr(0,n);
            if(f.size()>limit||count>=1000)throw Unsupported{};
            emit(count++,f);if(n==View::npos)break;r.remove_prefix(n+1);
        }
        return count;
    };
    a=prepare(a);b=prepare(b);View ha=line(a),hb=line(b);
    if(ha!=hb)throw Unsupported{};
    std::vector<View> keys;
    fields(ha,[&](size_t,View f){if(!nonblank(f)||std::find(keys.begin(),keys.end(),f)!=keys.end())throw Unsupported{};keys.push_back(f);});
    if(keys.size()<2||keys[0]!=id)throw Unsupported{};
    const size_t cols=keys.size(),cap=std::min<size_t>(50000,1000000/cols);
    auto valid=[&](View r){
        // If an entire line is within the field limit, every field is too.
        if(r.size()<=limit){
            if(size_t(std::count(r.begin(),r.end(),','))+1!=cols)throw Unsupported{};
        }else if(fields(r,[](size_t,View){})!=cols)throw Unsupported{};
    };
    std::vector<Row> left;
    left.reserve(std::min(cap,a.size()/(cols+1)));
    bool sorted=true;
    while(!a.empty()){
        if(left.size()>=cap)throw Unsupported{};
        View r=line(a),k=r.substr(0,r.find(','));
        if(k.size()>limit||!nonblank(k))throw Unsupported{};
        valid(r);
        if(!left.empty()&&k<=left.back().key)sorted=false;
        left.push_back({k,r});
    }
    if(left.empty())throw Unsupported{};
    if(!sorted)std::sort(left.begin(),left.end(),[](const Row& x,const Row& y){return x.key<y.key;});
    for(size_t i=1;i<left.size();++i)if(left[i-1].key==left[i].key)throw Unsupported{};
    std::vector<uint32_t> slots;
    auto build=[&]{
        size_t n=1;while(n<2*left.size())n*=2;slots.assign(n,UINT32_MAX);
        for(size_t i=0;i<left.size();++i){
            size_t pos=std::hash<View>{}(left[i].key)&(n-1),probes=0;
            while(slots[pos]!=UINT32_MAX&&probes<32){pos=(pos+1)&(n-1);++probes;}
            if(slots[pos]!=UINT32_MAX){slots.clear();return;}
            slots[pos]=uint32_t(i);
        }
    };
    bool attempted=false;
    auto lookup=[&](View k,size_t ordinal){
        if(ordinal<left.size()&&left[ordinal].key==k)return uint32_t(ordinal);
        if(!attempted){attempted=true;build();}
        if(!slots.empty()){
            size_t pos=std::hash<View>{}(k)&(slots.size()-1);
            for(size_t n=0;n<=32;++n){
                uint32_t i=slots[pos];if(i==UINT32_MAX)return UINT32_MAX;
                if(left[i].key==k)return i;
                pos=(pos+1)&(slots.size()-1);
            }
        }
        auto it=std::lower_bound(left.begin(),left.end(),k,[](const Row&r,View x){return r.key<x;});
        return it!=left.end()&&it->key==k?uint32_t(it-left.begin()):UINT32_MAX;
    };
    std::vector<View> matches(left.size());
    std::vector<View> added_keys;
    size_t nright=0;
    while(!b.empty()){
        if(nright>=cap)throw Unsupported{};
        View r=line(b),k=r.substr(0,r.find(','));
        auto rank=lookup(k,nright++);
        if(rank!=UINT32_MAX){
            if(!matches[rank].empty())throw Unsupported{};
            // Matched key and exact identical line inherit source validation.
            if(r!=left[rank].line)valid(r);
            matches[rank]=r;
        }else{
            if(k.size()>limit||!nonblank(k))throw Unsupported{};
            valid(r);added_keys.push_back(k);
        }
    }
    if(!nright)throw Unsupported{};
    std::sort(added_keys.begin(),added_keys.end());
    for(size_t i=1;i<added_keys.size();++i)if(added_keys[i-1]==added_keys[i])throw Unsupported{};
    Owned header(PyList_New(0)),missing(PyList_New(0)),added(PyList_New(0));
    auto append=[](PyObject* list,View v){Owned val(text_value(v,false));if(PyList_Append(list,val.p)<0)throw std::bad_alloc();};
    for(View k:keys)append(header.p,k);
    for(size_t i=0;i<std::min<size_t>(5000,added_keys.size());++i)append(added.p,added_keys[i]);
    size_t mc=0,changed=0,total=0;
    for(size_t i=0;i<left.size();++i)if(matches[i].empty()){if(++mc<=5000)append(missing.p,left[i].key);}
    size_t membership=mc+added_keys.size(),budget=membership>=5000?0:5000-membership;
    TableViewsT<false> lvalues,rvalues;lvalues.keys=keys;rvalues.keys=keys;
    std::vector<ChangeRef> refs;
    std::vector<View> lv(cols),rv(cols);
    for(size_t i=0;i<left.size();++i){
        View x=left[i].line,y=matches[i];if(y.empty()||x==y)continue;
        fields(x,[&](size_t c,View f){lv[c]=f;});
        fields(y,[&](size_t c,View f){rv[c]=f;});
        bool diff=false,retained=false;size_t off=0;
        for(size_t c=1;c<cols;++c){
            if(lv[c]==rv[c])continue;
            diff=true;++total;
            if(refs.size()<budget){
                if(!retained){off=lvalues.cells.size();lvalues.records.push_back({left[i].key,off});
                    lvalues.cells.insert(lvalues.cells.end(),lv.begin(),lv.end());rvalues.cells.insert(rvalues.cells.end(),rv.begin(),rv.end());retained=true;}
                refs.push_back({lvalues.records.size()-1,c,off});
            }
        }
        changed+=diff;
    }
    Owned changes(materialize_changes(refs,budget,lvalues,rvalues,header.p));
    return Py_BuildValue("(OnnOOOnnnn)",header.p,Py_ssize_t(left.size()),Py_ssize_t(nright),missing.p,added.p,changes.p,Py_ssize_t(changed),Py_ssize_t(total),Py_ssize_t(mc),Py_ssize_t(added_keys.size()));
}
static PyObject* lazy_quoted_csv_report(View a,View b,View id,size_t limit) {
    struct Row {View key,line;};
    auto prepare=[](View v){
        strict_utf8(v);
#if PY_VERSION_HEX < 0x030b0000
        if(v.find(char(0))!=View::npos)throw Unsupported{};
#endif
        if(v.substr(0,3)=="\xef\xbb\xbf")v.remove_prefix(3);
        return v;
    };
    auto line=[](View& v){
        auto n=v.find('\n');size_t end=n==View::npos?v.size():n+1;
        View r=v.substr(0,end);v.remove_prefix(end);
        if(!r.empty()&&r.back()=='\n'){r.remove_suffix(1);if(!r.empty()&&r.back()=='\r')r.remove_suffix(1);}
        if(r.empty()||r.find('\r')!=View::npos)throw Unsupported{};
        return r;
    };
    auto nonblank=[](View s){
        if(ascii_only(s))return !blank(s);
        Owned val(text_value(s,false));Owned trim(PyObject_CallMethod(val.p,"strip",nullptr));
        return PyUnicode_GET_LENGTH(trim.p)!=0;
    };
    auto fields=[&](View r,auto emit){
        size_t count=0;
        while(true){
            View value;bool doubled=false;
            if(!r.empty()&&r.front()=='"'){
                r.remove_prefix(1);const char* start=r.data();
                while(true){
                    size_t q=r.find('"');if(q==View::npos)throw Unsupported{};
                    r.remove_prefix(q+1);
                    if(!r.empty()&&r.front()=='"'){doubled=true;r.remove_prefix(1);continue;}
                    value=View(start,r.data()-start-1);break;
                }
                if(!r.empty()&&r.front()!=',')throw Unsupported{};
            }else{
                auto d=r.find(',');value=r.substr(0,d);
                if(value.find('"')!=View::npos)throw Unsupported{};
                r.remove_prefix(value.size());
            }
            if(value.size()>limit||count>=1000)throw Unsupported{};
            emit(count++,value,doubled);
            if(r.empty())break;r.remove_prefix(1);
        }
        return count;
    };
    auto decode=[](View v,bool doubled,std::deque<std::string>& owned)->View{
        if(!doubled)return v;
        owned.emplace_back();auto& out=owned.back();out.reserve(v.size());
        for(size_t i=0;i<v.size();++i){out+=v[i];if(v[i]=='"'){if(i+1>=v.size()||v[++i]!='"')throw Unsupported{};}}
        return out;
    };
    a=prepare(a);b=prepare(b);View ha=line(a),hb=line(b);
    if(ha!=hb)throw Unsupported{};
    std::vector<View> keys;
    fields(ha,[&](size_t,View f,bool doubled){if(doubled||!nonblank(f)||std::find(keys.begin(),keys.end(),f)!=keys.end())throw Unsupported{};keys.push_back(f);});
    if(keys.size()<2||keys[0]!=id)throw Unsupported{};
    const size_t cols=keys.size(),cap=std::min<size_t>(50000,1000000/cols);
    auto valid=[&](View r){
        // If an entire line is within the field limit, every field is too.
        if(r.size()<=limit&&r.find('"')==View::npos){
            if(size_t(std::count(r.begin(),r.end(),','))+1!=cols)throw Unsupported{};
        }else if(fields(r,[](size_t,View,bool){})!=cols)throw Unsupported{};
    };
    std::vector<Row> left;
    left.reserve(std::min(cap,a.size()/(cols+1)));
    bool sorted=true;
    while(!a.empty()){
        if(left.size()>=cap)throw Unsupported{};
        View r=line(a),k=r.substr(0,r.find(','));
        if(k.size()>limit||k.find('"')!=View::npos||!nonblank(k))throw Unsupported{};
        valid(r);
        if(!left.empty()&&k<=left.back().key)sorted=false;
        left.push_back({k,r});
    }
    if(left.empty())throw Unsupported{};
    if(!sorted)std::sort(left.begin(),left.end(),[](const Row& x,const Row& y){return x.key<y.key;});
    for(size_t i=1;i<left.size();++i)if(left[i-1].key==left[i].key)throw Unsupported{};
    std::vector<uint32_t> slots;
    auto build=[&]{
        size_t n=1;while(n<2*left.size())n*=2;slots.assign(n,UINT32_MAX);
        for(size_t i=0;i<left.size();++i){
            size_t pos=std::hash<View>{}(left[i].key)&(n-1),probes=0;
            while(slots[pos]!=UINT32_MAX&&probes<32){pos=(pos+1)&(n-1);++probes;}
            if(slots[pos]!=UINT32_MAX){slots.clear();return;}
            slots[pos]=uint32_t(i);
        }
    };
    bool attempted=false;
    auto lookup=[&](View k,size_t ordinal){
        if(ordinal<left.size()&&left[ordinal].key==k)return uint32_t(ordinal);
        if(!attempted){attempted=true;build();}
        if(!slots.empty()){
            size_t pos=std::hash<View>{}(k)&(slots.size()-1);
            for(size_t n=0;n<=32;++n){
                uint32_t i=slots[pos];if(i==UINT32_MAX)return UINT32_MAX;
                if(left[i].key==k)return i;
                pos=(pos+1)&(slots.size()-1);
            }
        }
        auto it=std::lower_bound(left.begin(),left.end(),k,[](const Row&r,View x){return r.key<x;});
        return it!=left.end()&&it->key==k?uint32_t(it-left.begin()):UINT32_MAX;
    };
    std::vector<View> matches(left.size());
    std::vector<View> added_keys;
    size_t nright=0;
    while(!b.empty()){
        if(nright>=cap)throw Unsupported{};
        View r=line(b),k=r.substr(0,r.find(','));
        if(k.find('"')!=View::npos)throw Unsupported{};
        auto rank=lookup(k,nright++);
        if(rank!=UINT32_MAX){
            if(!matches[rank].empty())throw Unsupported{};
            // Matched key and exact identical line inherit source validation.
            if(r!=left[rank].line)valid(r);
            matches[rank]=r;
        }else{
            if(k.size()>limit||k.find('"')!=View::npos||!nonblank(k))throw Unsupported{};
            valid(r);added_keys.push_back(k);
        }
    }
    if(!nright)throw Unsupported{};
    std::sort(added_keys.begin(),added_keys.end());
    for(size_t i=1;i<added_keys.size();++i)if(added_keys[i-1]==added_keys[i])throw Unsupported{};
    Owned header(PyList_New(0)),missing(PyList_New(0)),added(PyList_New(0));
    auto append=[](PyObject* list,View v){Owned val(text_value(v,false));if(PyList_Append(list,val.p)<0)throw std::bad_alloc();};
    for(View k:keys)append(header.p,k);
    for(size_t i=0;i<std::min<size_t>(5000,added_keys.size());++i)append(added.p,added_keys[i]);
    size_t mc=0,changed=0,total=0;
    for(size_t i=0;i<left.size();++i)if(matches[i].empty()){if(++mc<=5000)append(missing.p,left[i].key);}
    size_t membership=mc+added_keys.size(),budget=membership>=5000?0:5000-membership;
    TableViewsT<false> lvalues,rvalues;lvalues.keys=keys;rvalues.keys=keys;
    std::vector<ChangeRef> refs;
    std::vector<View> lv(cols),rv(cols);
    for(size_t i=0;i<left.size();++i){
        View x=left[i].line,y=matches[i];if(y.empty()||x==y)continue;
        fields(x,[&](size_t c,View f,bool doubled){lv[c]=decode(f,doubled,lvalues.decoded);});
        fields(y,[&](size_t c,View f,bool doubled){rv[c]=decode(f,doubled,rvalues.decoded);});
        bool diff=false,retained=false;size_t off=0;
        for(size_t c=1;c<cols;++c){
            if(lv[c]==rv[c])continue;
            diff=true;++total;
            if(refs.size()<budget){
                if(!retained){off=lvalues.cells.size();lvalues.records.push_back({left[i].key,off});
                    lvalues.cells.insert(lvalues.cells.end(),lv.begin(),lv.end());rvalues.cells.insert(rvalues.cells.end(),rv.begin(),rv.end());retained=true;}
                refs.push_back({lvalues.records.size()-1,c,off});
            }
        }
        changed+=diff;
    }
    Owned changes(materialize_changes(refs,budget,lvalues,rvalues,header.p));
    return Py_BuildValue("(OnnOOOnnnn)",header.p,Py_ssize_t(left.size()),Py_ssize_t(nright),missing.p,added.p,changes.p,Py_ssize_t(changed),Py_ssize_t(total),Py_ssize_t(mc),Py_ssize_t(added_keys.size()));
}
static PyObject* csv_report_changes(PyObject*,PyObject* args){
    const char *a,*b,*id;
    Py_ssize_t na,nb,nid,limit;
    int tsv;
    if(!PyArg_ParseTuple(args,"y#y#y#pn",&a,&na,&b,&nb,&id,&nid,&tsv,&limit))return nullptr;
    try{
        if(limit<0)throw Unsupported{};
        if(!tsv&&na>=65536&&nb>=65536){try{View va(a,na),vb(b,nb);if(va.find('"')!=View::npos||vb.find('"')!=View::npos)return lazy_quoted_csv_report(va,vb,View(id,nid),size_t(limit));return lazy_csv_report(va,vb,View(id,nid),size_t(limit));}catch(const Unsupported&){}}
        TableViewsT<false> left,right;
        bool unique_left=parse_csv_report(left,View(a,na),View(id,nid),tsv?'\t':',',size_t(limit));
        if(na==nb&&View(a,na)==View(b,nb)){
            if(!unique_left)Py_RETURN_FALSE;
            Owned header(PyList_New(0)),empty(PyList_New(0));
            for(View k:left.keys){Owned val(text_value(k,false));if(PyList_Append(header.p,val.p)<0)throw std::bad_alloc();}
            return Py_BuildValue("(OnnOOOnnnn)",header.p,Py_ssize_t(left.records.size()),Py_ssize_t(left.records.size()),
                                 empty.p,empty.p,empty.p,Py_ssize_t(0),Py_ssize_t(0),Py_ssize_t(0),Py_ssize_t(0));
        }
        bool unique_right=parse_csv_report(right,View(b,nb),View(id,nid),tsv?'\t':',',size_t(limit),unique_left?&left:nullptr);
        if(left.keys!=right.keys)throw Unsupported{};
        if(!unique_left||!unique_right)Py_RETURN_FALSE;
        Owned header(PyList_New(0)),missing(PyList_New(0)),added(PyList_New(0)),empty(PyList_New(0));
        auto append=[](PyObject* list,View v){Owned val(text_value(v,false));if(PyList_Append(list,val.p)<0)throw std::bad_alloc();};
        for(View k:left.keys)append(header.p,k);
        std::vector<ChangeRef> refs;
        size_t i=0,j=0,changed=0,total=0,mc=0,ac=0;
        while(i<left.records.size()||j<right.records.size()){
            if(j==right.records.size()||(i<left.records.size()&&left.records[i].key<right.records[j].key)){
                if(++mc<=5000)append(missing.p,left.records[i].key);++i;continue;
            }
            if(i==left.records.size()||right.records[j].key<left.records[i].key){
                if(++ac<=5000)append(added.p,right.records[j].key);++j;continue;
            }
            const auto& x=left.records[i++];const auto& y=right.records[j++];
            if(y.shared)continue; // byte-identical, fully validated source record
            bool different=false;
            for(size_t c=0;c<left.keys.size();++c){
                if(left.cells[x.offset+c]==right.cells[y.offset+c])continue;
                different=true;
                if(++total<=5000)refs.push_back({i-1,c,y.offset});
            }
            changed+=different;
        }
        auto membership=mc+ac;
        Owned changes(materialize_changes(refs,membership>=5000?0:5000-membership,left,right,header.p));
        return Py_BuildValue("(OnnOOOnnnn)",header.p,Py_ssize_t(i),Py_ssize_t(j),missing.p,added.p,changes.p,Py_ssize_t(changed),Py_ssize_t(total),Py_ssize_t(mc),Py_ssize_t(ac));
    }catch(Unsupported&){Py_RETURN_NONE;}
    catch(const std::bad_alloc&){return PyErr_NoMemory();}
    catch(...){return PyErr_Format(PyExc_RuntimeError,"CSV report reader failed");}
}
