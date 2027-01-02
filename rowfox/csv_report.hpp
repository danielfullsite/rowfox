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
    size_t key_col=1000;
    bool sorted=true;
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
                t.cells.insert(t.cells.end(),source->cells.begin()+first,source->cells.begin()+first+t.keys.size());
                input.remove_prefix(span.size());
                View k=t.cells[offset+key_col];
                if(!t.records.empty()&&k<=t.records.back().key)sorted=false;
                t.records.push_back({k,offset});
                continue;
            }
        }
        do {
            if(col>=1000||(!header&&col>=t.keys.size()))throw Unsupported{};
            View v=field();
            if(header){
                if(!nonblank(v)||std::find(t.keys.begin(),t.keys.end(),v)!=t.keys.end())throw Unsupported{};
                if(v==id)key_col=col;
                t.keys.push_back(v);
            }else t.cells.push_back(v);
            ++col;
            if(input.empty()||input.front()!=delim)break;
            input.remove_prefix(1);
        }while(true);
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
    if(!sorted)std::sort(t.records.begin(),t.records.end(),[](const auto& x,const auto& y){return x.key<y.key;});
    for(size_t i=1;i<t.records.size();++i)if(t.records[i-1].key==t.records[i].key)return false;
    return true;
}
static PyObject* csv_report_changes(PyObject*,PyObject* args){
    const char *a,*b,*id;
    Py_ssize_t na,nb,nid,limit;
    int tsv;
    if(!PyArg_ParseTuple(args,"y#y#y#pn",&a,&na,&b,&nb,&id,&nid,&tsv,&limit))return nullptr;
    try{
        if(limit<0)throw Unsupported{};
        TableViewsT<false> left,right;
        bool unique_left=parse_csv_report(left,View(a,na),View(id,nid),tsv?'\t':',',size_t(limit));
        if(na==nb&&View(a,na)==View(b,nb)){
            if(!unique_left)Py_RETURN_FALSE;
            Owned header(PyList_New(0)),empty(PyList_New(0));
            for(View k:left.keys){Owned val(text_value(k,false));if(PyList_Append(header.p,val.p)<0)throw std::bad_alloc();}
            return Py_BuildValue("(OnnOOOnnnn)",header.p,Py_ssize_t(left.records.size()),Py_ssize_t(left.records.size()),
                                 empty.p,empty.p,empty.p,Py_ssize_t(0),Py_ssize_t(0),Py_ssize_t(0),Py_ssize_t(0));
        }
        bool unique_right=parse_csv_report(right,View(b,nb),View(id,nid),tsv?'\t':',',size_t(limit),&left);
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
