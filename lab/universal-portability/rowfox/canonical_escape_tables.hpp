// Internal, deliberately narrow readers. Any unsupported byte or shape
// returns None for full validation by the portable parser.
struct Owned {
    PyObject* p;
    explicit Owned(PyObject* value):p(value) { if (!p) throw std::bad_alloc(); }
    ~Owned() { Py_XDECREF(p); }
    Owned(const Owned&)=delete;
};

// Fast string scanning is safe only after checking the complete byte buffer
// for raw controls, escapes, and malformed UTF-8. Whitespace controls or
// escaped JSON still use the original per-string validator.
static bool plain_json_bytes(View v) {
    size_t i=0;
    bool high=false;
#if defined(__SSE2__) || defined(_M_X64)
    while (v.size()-i>=16) {
        auto chunk=_mm_loadu_si128(reinterpret_cast<const __m128i*>(v.data()+i));
        if (_mm_movemask_epi8(_mm_or_si128(
                _mm_cmpeq_epi8(_mm_min_epu8(chunk,_mm_set1_epi8(31)),chunk),
                _mm_cmpeq_epi8(chunk,_mm_set1_epi8(92))))) return false;
        high |= _mm_movemask_epi8(chunk)!=0;
        i+=16;
    }
#endif
    for (;i<v.size();++i) {
        unsigned char ch=v[i];
        if (ch<32 || ch==92) return false;
        high |= ch>=128;
    }
    if (high) strict_utf8(v);
    return true;
}

struct TextInput {
    View v;
    bool non_ascii=false;
    bool plain_json=false;
    bool validated_utf8=false;
    bool take(View token) {
        const size_t n=token.size();
        if (n>v.size()) return false;
        const char* a=v.data();
        const char* b=token.data();
        // Short tokens dominate the schema-identical JSON path. Match fixed
        // loads only within the checked token bounds; overlapping is fine.
        bool equal;
        if (n==1) equal=*a==*b;
        else if (n>=8 && n<=16)
            equal=memcmp(a,b,8)==0 && memcmp(a+n-8,b+n-8,8)==0;
        else if (n>=4 && n<8)
            equal=memcmp(a,b,4)==0 && memcmp(a+n-4,b+n-4,4)==0;
        else if (n>=2 && n<4)
            equal=memcmp(a,b,2)==0 && a[n-1]==b[n-1];
        else equal=!n || memcmp(a,b,n)==0;
        if (!equal) return false;
        v.remove_prefix(n);
        return true;
    }
    void expect(View token) { if (!take(token)) throw Unsupported{}; }
    void space() {
        while (!v.empty() && (v[0]==' ' || v[0]=='\t' || v[0]=='\n' || v[0]=='\r'))
            v.remove_prefix(1);
    }
    View text(bool xml, bool opened=false) {
        non_ascii=false;
        if (!xml && !opened) { space(); expect("\""); }
        if (!xml && plain_json) {
            size_t end=v.find('"');
            if (end==View::npos) throw Unsupported{};
            View value=v.substr(0,end);
            v.remove_prefix(end+1);
            space();
            return value;
        }
        size_t i=0;
#if defined(__SSE2__) || defined(_M_X64)
        // Skip validated blocks of plain ASCII, without reading past the input.
        if (!xml) {
            while (v.size()-i>=16) {
                const auto chunk=_mm_loadu_si128(reinterpret_cast<const __m128i*>(v.data()+i));
                auto controls=validated_utf8 ?
                    _mm_cmpeq_epi8(_mm_min_epu8(chunk,_mm_set1_epi8(31)),chunk) :
                    _mm_cmplt_epi8(chunk,_mm_set1_epi8(32));
                auto stop=_mm_or_si128(controls,_mm_cmpeq_epi8(chunk,_mm_set1_epi8(92)));
                stop=_mm_or_si128(stop,_mm_cmpeq_epi8(chunk,_mm_set1_epi8(34)));
                unsigned mask=unsigned(_mm_movemask_epi8(stop));
                if (!mask) { i+=16; continue; }
#if defined(__GNUC__)
                i+=__builtin_ctz(mask);
#else
                while (!(mask&1)) { mask>>=1; ++i; }
#endif
                break;
            }
        }
#endif
        while (i<v.size() && v[i]!=(xml?'<':'"')) {
            unsigned char c=v[i++];
            non_ascii |= c>=128;
            if (c<32 || (xml ? (c==']' && v.substr(i-1,3)=="]]>") : c=='\\'))
                throw Unsupported{};
        }
        if (i==v.size() || (xml && !i)) throw Unsupported{};
        View s=v.substr(0,i);
        v.remove_prefix(i);
        if (xml) expect("</t></is></c>");
        else { expect("\""); space(); }
        return s;
    }
    bool escaped=false;
    View text_canonical(bool opened=false) {
        escaped=false; non_ascii=false;
        if (!opened) { space(); expect("\""); }
        size_t i=0;
        while (i<v.size()) {
#if defined(__SSE2__) || defined(_M_X64)
            while (v.size()-i>=16) {
                const auto chunk=_mm_loadu_si128(reinterpret_cast<const __m128i*>(v.data()+i));
                auto stop=_mm_or_si128(_mm_cmpeq_epi8(_mm_min_epu8(chunk,_mm_set1_epi8(31)),chunk),
                                       _mm_cmpeq_epi8(chunk,_mm_set1_epi8(92)));
                stop=_mm_or_si128(stop,_mm_cmpeq_epi8(chunk,_mm_set1_epi8(34)));
                unsigned mask=unsigned(_mm_movemask_epi8(stop));
                if (!mask) { i+=16; continue; }
#if defined(__GNUC__)
                i+=__builtin_ctz(mask);
#else
                while (!(mask&1)) { mask>>=1; ++i; }
#endif
                break;
            }
            if(i==v.size())break;
#endif
            unsigned char c=v[i];
            if(c=='"')break;
            ++i;
            if(c<32)throw Unsupported{};
            if(c=='\\') {
                if(i==v.size())throw Unsupported{};
                char e=v[i++];
                if(e!='"'&&e!='\\'&&e!='b'&&e!='f'&&e!='n'&&e!='r'&&e!='t')
                    throw Unsupported{};
                escaped=true;
            }
        }
        if(i==v.size())throw Unsupported{};
        View value=v.substr(0,i);v.remove_prefix(i+1);space();
        return value;
    }
};

static PyObject* text_value(View value, bool xml) {
    std::string decoded;
    if (xml && value.find('&')!=View::npos) {
        // Decode once. Support bounded, non-ASCII XML character references
        // emitted by some spreadsheet writers. ASCII numeric references and
        // all other forms still delegate to the general workbook reader.
        TextInput input{value};
        while (!input.v.empty()) {
            size_t n=input.v.find('&');
            decoded.append(input.v.substr(0,n));
            if (n==View::npos) break;
            input.v.remove_prefix(n);
            if (input.take("&amp;")) decoded+='&';
            else if (input.take("&lt;")) decoded+='<';
            else if (input.take("&gt;")) decoded+='>';
            else if (input.take("&quot;")) decoded+=char(34);
            else if (input.take("&apos;")) decoded+=char(39);
            else if (input.take("&#")) {
                const bool hex=input.take("x");
                const unsigned base=hex?16:10;
                uint32_t code=0;
                size_t digits=0;
                while (!input.v.empty() && input.v.front()!=';') {
                    unsigned char ch=input.v.front();
                    unsigned d=ch>='0'&&ch<='9'?unsigned(ch-'0'):
                        hex&&ch>='a'&&ch<='f'?unsigned(ch-'a'+10):
                        hex&&ch>='A'&&ch<='F'?unsigned(ch-'A'+10):base;
                    if (d>=base || ++digits>8 || code>(0x10ffffu-d)/base)
                        throw Unsupported{};
                    code=code*base+d;
                    input.v.remove_prefix(1);
                }
                if (!digits || !input.take(";") || code<0x80 ||
                    (code>=0xd800 && code<=0xdfff) || code==0xfffe || code==0xffff)
                    throw Unsupported{};
                if (code<0x800) {
                    decoded+=char(0xc0|(code>>6));
                } else {
                    if (code>=0x10000) {
                        decoded+=char(0xf0|(code>>18));
                        decoded+=char(0x80|((code>>12)&0x3f));
                    } else decoded+=char(0xe0|(code>>12));
                    if (code>=0x800) decoded+=char(0x80|((code>>6)&0x3f));
                }
                decoded+=char(0x80|(code&0x3f));
            }
            else throw Unsupported{};
        }
        value=decoded;
    }
    if (xml && (value.find("\xef\xbf\xbe")!=View::npos ||
                value.find("\xef\xbf\xbf")!=View::npos)) throw Unsupported{};
    PyObject* result=PyUnicode_FromStringAndSize(value.data(),value.size());
    if (!result && PyErr_ExceptionMatches(PyExc_UnicodeDecodeError)) {
        PyErr_Clear();
        throw Unsupported{};
    }
    return result;
}

// The packed report accepts canonical escapes only in values. Decode on
// final materialization; the raw validated representation is injective.
static PyObject* report_text_value(View value) {
    if (value.find('\\')==View::npos) return text_value(value,false);
    std::string decoded;
    decoded.reserve(value.size());
    for (size_t i=0;i<value.size();++i) {
        char c=value[i];
        if(c!='\\') {decoded+=c;continue;}
        if (++i==value.size()) throw Unsupported{};
        switch(value[i]) {
            case '"': decoded+='"'; break;
            case '\\': decoded+='\\'; break;
            case 'b': decoded+='\b'; break;
            case 'f': decoded+='\f'; break;
            case 'n': decoded+='\n'; break;
            case 'r': decoded+='\r'; break;
            case 't': decoded+='\t'; break;
            default: throw Unsupported{};
        }
    }
    return text_value(decoded,false);
}

template<bool xml>
static PyObject* read_text_table(const char* raw, Py_ssize_t size, Fields* spans=nullptr, PyObject* reference=nullptr) {
    try {
        TextInput in{View(raw,size_t(size))};
        Owned header(PyList_New(0)), rows(PyList_New(0));
        Fields keys;
        // Keep the exact, already-validated field spelling for subsequent rows.
        Fields quoted_keys, prefixes;

        if (!xml) { in.space(); in.expect("["); in.space(); }
        for (size_t n=0;;++n) {
            if (n>=50000+size_t(xml)) throw Unsupported{};
            bool first=n==0;
            const char* record_start = in.v.data();
            // Reuse only complete objects validated in this call. Keep checking
            // separators, the array terminator, every key and both row counts.
            if (!xml && !first && reference && n<spans->size() &&
                (*spans)[n].size()<=in.v.size() &&
                in.v.substr(0,(*spans)[n].size())==(*spans)[n]) {
                in.v.remove_prefix((*spans)[n].size());
                auto* other = PyTuple_GET_ITEM(reference,1);
                if (PyList_Append(rows.p,PyList_GET_ITEM(other,n))<0) throw std::bad_alloc();
                in.space();
                if (in.take("]")) { in.space(); break; }
                in.expect(","); in.space();
                continue;
            }
            std::string number;
            if (xml) {
                number=std::to_string(n+1);
                in.expect("<row r=\""); in.expect(number); in.expect("\">");
            } else { in.expect("{"); in.space(); }
            Owned row(PyDict_New());
            size_t col=0;
            for (;;) {
                if (col>=1000) throw Unsupported{};
                View key;
                if (xml) {
                    in.expect("<c r=\"");
                    char letters[3]; size_t pos=3;
                    for (size_t k=col+1;k;k=(k-1)/26)
                        letters[--pos]=char('A'+(k-1)%26);
                    in.expect(View(letters+pos,3-pos)); in.expect(number);
                    in.expect("\" t=\"inlineStr\"><is><t>");
                } else if (!first && col<prefixes.size() && in.take(prefixes[col])) {
                    // The entire field token including colon matched.
                } else {
                    const char* start = in.v.data();
                    if (first) {
                        key=in.text(false);
                        quoted_keys.emplace_back(key.data()-1,key.size()+2);
                    } else {
                        if (col>=quoted_keys.size()) throw Unsupported{};
                        in.space();
                        in.expect(quoted_keys[col]);
                        in.space();
                    }
                    in.expect(":");
                    if (first) prefixes.emplace_back(start,in.v.data()-start);
                }
                View value=in.text(xml);
                if (first) {
                    if (xml) key=value;
                    if (std::find(keys.begin(),keys.end(),key)!=keys.end()) throw Unsupported{};
                    keys.push_back(key);
                    Owned name(text_value(key,xml));
                    if (PyList_Append(header.p,name.p)<0) throw std::bad_alloc();
                } else if (col>=keys.size()) throw Unsupported{};
                if (!xml || !first) {
                    Owned cell(text_value(value,xml));
                    if (PyDict_SetItem(row.p,PyList_GET_ITEM(header.p,col),cell.p)<0)
                        throw std::bad_alloc();
                }
                ++col;
                if (xml) { if (in.take("</row>")) break; }
                else { if (in.take("}")) break; in.expect(","); }
            }
            if (col!=keys.size()) throw Unsupported{};
            if (!xml && spans && !reference)
                spans->emplace_back(record_start,in.v.data()-record_start);
            if (!xml && first && reference) {
                int equal = PyObject_RichCompareBool(header.p,PyTuple_GET_ITEM(reference,0),Py_EQ);
                if (equal<0) return nullptr;
                if (!equal) throw Unsupported{};
            }
            if ((!xml || !first) && PyList_Append(rows.p,row.p)<0) throw std::bad_alloc();
            if (xml) { if (in.v.empty()) break; }
            else {
                in.space();
                if (in.take("]")) { in.space(); break; }
                in.expect(","); in.space();
            }
        }
        if (!in.v.empty() || !PyList_GET_SIZE(rows.p)) throw Unsupported{};
        return PyTuple_Pack(2,header.p,rows.p);
    } catch (Unsupported&) { Py_RETURN_NONE; }
      catch (const std::bad_alloc&) { return PyErr_NoMemory(); }
      catch (...) { return PyErr_Format(PyExc_RuntimeError,"Text table reader failed"); }
}


static PyObject* text_table(PyObject*, PyObject* args) {
    const char* raw;
    Py_ssize_t size;
    int xml;
    if (!PyArg_ParseTuple(args,"y#p",&raw,&size,&xml)) return nullptr;
    return xml ? read_text_table<true>(raw,size) : read_text_table<false>(raw,size);
}

static PyObject* json_pair(PyObject*, PyObject* args) {
    const char *a, *b;
    Py_ssize_t na, nb;
    if (!PyArg_ParseTuple(args,"y#y#",&a,&na,&b,&nb)) return nullptr;
    Fields spans;
    PyObject* left=read_text_table<false>(a,na,&spans);
    if (!left || left==Py_None) return left;
    Owned source(left);
    PyObject* right=read_text_table<false>(b,nb,&spans,left);
    if (!right || right==Py_None) return right;
    Owned candidate(right);
    return PyTuple_Pack(2,left,right);
}

// Exact, single-key comparisons can keep string views into both immutable
// inputs. Decode only the header, non-ASCII strings and reported differences.
// The JSON report stores offsets relative to either immutable input instead
// of retaining a pointer and size for every cell. The old XML / tuple path
// still uses ordinary views. Exact reused suffixes are rebased to the
// candidate's identical bytes, so no cell references the other buffer.
struct PackedCells {
    struct Span { uint32_t offset, size; };
    std::vector<Span> data;
    const char* base=nullptr;
    void init(View input) {
        if (input.size()>UINT32_MAX) throw Unsupported{};
        base=input.data();
    }
    size_t size() const { return data.size(); }
    void reserve(size_t n) { data.reserve(n); }
    void push_back(View v) {
        // Only called for a span parsed from this input.
        data.push_back({uint32_t(v.data()-base),uint32_t(v.size())});
    }
    View operator[](size_t i) const {
        auto s=data[i];
        return View(base+s.offset,s.size);
    }
    bool equal(size_t i,const PackedCells& other,size_t j) const {
        auto a=data[i], b=other.data[j];
        return a.size==b.size && (!a.size || memcmp(base+a.offset,other.base+b.offset,a.size)==0);
    }
    void append_source(const PackedCells& source,size_t first,size_t last,
                       const char* source_tail,const char* candidate_tail) {
        // Called only after matching the full suffix byte for byte.
        uint32_t from=uint32_t(source_tail-source.base);
        uint32_t to=uint32_t(candidate_tail-base);
        for (;first<last;++first) {
            auto s=source.data[first];
            data.push_back({to+(s.offset-from),s.size});
        }
    }
};

template<bool packed=false,bool canonical=false>
struct TableViewsT {
    struct Record { View key; size_t offset; bool shared=false; uint32_t rank=UINT32_MAX; };
    Fields keys, prefixes;
    std::conditional_t<packed,PackedCells,Fields> cells;
    std::vector<Record> records;
    // For source JSON only: the verified sorted rank of each file-order row.
    std::vector<uint32_t> file_ranks;

    // Own decoded entity values for the entire comparison, including sorting.
    std::deque<std::string> decoded;
    Fields spans;

    void parse_xml(View input, View id, const TableViewsT* source=nullptr) {
        TextInput in{input};
        size_t key_col=1000;
        bool sorted=true;
        for (size_t n=0;!in.v.empty();++n) {
            if (n>50000 || cells.size()+keys.size()>1000000) throw Unsupported{};
            const char* start=in.v.data();
            const size_t offset=cells.size();
            // A full validated row includes every cell address and its row
            // number. Only reuse rows with an identical decoded schema.
            if (source && n && n<=source->spans.size() &&
                    in.take(source->spans[n-1])) {
                auto first=source->cells.begin()+offset;
                cells.insert(cells.end(),first,first+keys.size());
            } else {
                auto number=std::to_string(n+1);
                in.expect("<row r=\""); in.expect(number); in.expect("\">");
                size_t col=0;
                do {
                    if (col>=1000) throw Unsupported{};
                    in.expect("<c r=\"");
                    char letters[3]; size_t pos=3;
                    for (size_t k=col+1;k;k=(k-1)/26)
                        letters[--pos]=char('A'+(k-1)%26);
                    in.expect(View(letters+pos,3-pos)); in.expect(number);
                    in.expect("\" t=\"inlineStr\"><is><t>");
                    View cell=in.text(true);
                    if (in.non_ascii || cell.find('&')!=View::npos) {
                        Owned value(text_value(cell,true));
                        if (n && col==key_col) {
                            Owned trimmed(PyObject_CallMethod(value.p,"strip",nullptr));
                            if (!PyUnicode_GET_LENGTH(trimmed.p)) throw Unsupported{};
                        }
                        auto* raw=PyUnicode_AsUTF8(value.p);
                        if (!raw) throw std::bad_alloc();
                        decoded.emplace_back(raw);
                        cell=decoded.back();
                    }
                    if (!n) {
                        if (cell==id) key_col=col;
                        keys.push_back(cell);
                    } else cells.push_back(cell);
                    ++col;
                } while (!in.take("</row>"));
                if (col!=keys.size() || col<2 || key_col>=col) throw Unsupported{};
                if (!n) {
                    if (source && keys!=source->keys) throw Unsupported{};
                    size_t estimate=std::min<size_t>(50000,input.size()/(col*45));
                    cells.reserve(std::min<size_t>(estimate*col,1000000));
                    records.reserve(estimate);
                    continue;
                }
                if (!source) spans.emplace_back(start,in.v.data()-start);
            }
            View key=cells[offset+key_col];
            if (key.empty() || (key.front()==' ' && blank(key))) throw Unsupported{};
            if (!records.empty() && key<=records.back().key) sorted=false;
            records.push_back({key,offset});
        }
        if (records.empty()) throw Unsupported{};
        check_order(sorted);
    }

    // Bounded open addressing is only an accelerator. Every hit compares
    // the full key bytes; an overfull probe falls back to exact binary search.
    struct RankIndex {
        const TableViewsT* source;
        std::vector<uint32_t> slots;
        bool attempted=false;
        explicit RankIndex(const TableViewsT* s):source(s) {}
        uint32_t binary(View key) const {
            auto it=std::lower_bound(source->records.begin(),source->records.end(),key,
                [](const Record& r,View k){return r.key<k;});
            return it!=source->records.end() && it->key==key ?
                uint32_t(it-source->records.begin()) : UINT32_MAX;
        }
#if defined(_MSC_VER)
        __declspec(noinline)
#elif defined(__GNUC__)
        __attribute__((noinline))
#endif
        void build() {
            attempted=true;
            size_t n=source->records.size();
            if (n<128) return;
            size_t capacity=1;
            while (capacity<2*n) capacity*=2;
            slots.assign(capacity,UINT32_MAX);
            for (size_t i=0;i<n;++i) {
                size_t pos=std::hash<View>{}(source->records[i].key)&(capacity-1);
                size_t probes=0;
                while (slots[pos]!=UINT32_MAX && probes<32) {
                    pos=(pos+1)&(capacity-1);
                    ++probes;
                }
                if (slots[pos]!=UINT32_MAX) { slots.clear(); return; }
                slots[pos]=uint32_t(i);
            }
        }
#if defined(_MSC_VER)
        __declspec(noinline)
#elif defined(__GNUC__)
        __attribute__((noinline))
#endif
        uint32_t find(View key,size_t position,size_t cols,size_t key_col) {
            if (position<source->records.size() &&
                source->cells[position*cols+key_col]==key)
                return source->file_ranks[position];
            if (!attempted) build();
            if (slots.empty()) return binary(key);
            size_t pos=std::hash<View>{}(key)&(slots.size()-1);
            for (size_t probes=0;probes<=32;++probes) {
                uint32_t rank=slots[pos];
                if (rank==UINT32_MAX) return UINT32_MAX;
                if (source->records[rank].key==key) return rank;
                pos=(pos+1)&(slots.size()-1);
            }
            return binary(key);
        }
    };

    void parse(View input, View id, const TableViewsT* source=nullptr) {
        if constexpr (packed) cells.init(input);
        TextInput in{input};
        in.plain_json=plain_json_bytes(input);
        if constexpr (packed) {
            if (!in.plain_json || canonical) strict_utf8(input);
            in.validated_utf8=true;
        }
        in.space(); in.expect("["); in.space();
        size_t key_col=1000;
        bool sorted=true;
        bool same_order=source!=nullptr;
        RankIndex index(source);
        for (;;) {
            if (records.size()>=50000) throw Unsupported{};
            const char* start_row=in.v.data();
            const size_t n=records.size();
            if (n*keys.size()+keys.size()>1000000) throw Unsupported{};
            if (source && n && n<source->spans.size() && in.take(source->spans[n])) {
                const size_t offset=n*keys.size();
                if (offset+keys.size()>1000000) throw Unsupported{};
                View key=source->cells[offset+key_col];
                if (key<=records.back().key) sorted=false;
                records.push_back({key,offset,true});
                if constexpr (packed) records.back().rank=source->file_ranks[n];
                in.space();
                if (in.take("]")) break;
                in.expect(","); in.space();
                continue;
            }
            in.expect("{"); in.space();
            const size_t offset=cells.size();
            size_t match_offset=View::npos;
            uint32_t rank=UINT32_MAX;
            bool reused=false;
            for (size_t col=0;;++col) {
                if (col>=1000 || cells.size()>=1000000) throw Unsupported{};
                if (records.empty()) {
                    const char* start=in.v.data();
                    View field;
                    if constexpr(canonical) { field=in.text_canonical(); if(in.escaped)throw Unsupported{}; }
                    else field=in.text(false);
                    if (std::find(keys.begin(),keys.end(),field)!=keys.end()) throw Unsupported{};
                    if (field==id) key_col=col;
                    keys.push_back(field);
                    in.expect(":");
                    in.space();
                    in.expect("\"");
                    prefixes.emplace_back(start,in.v.data()-start);
                } else {
                    if (col>=prefixes.size()) throw Unsupported{};
                    in.expect(prefixes[col]);
                }
                View cell;
                if constexpr(canonical) { cell=in.text_canonical(true); if(in.escaped&&col==key_col)throw Unsupported{}; }
                else cell=in.text(false,true);
                // text() rejects raw controls and escapes in the primary path. Packed JSON has
                // validated all UTF-8 up front; Unicode keys still need exact
                // whitespace validation, as on the legacy path.
                if ((in.plain_json || in.validated_utf8) ?
                    (col==key_col && !ascii_only(cell)) : in.non_ascii) {
                    Owned checked(text_value(cell,false));
                    if (col==key_col) {
                        Owned stripped(PyObject_CallMethod(checked.p,"strip",nullptr));
                        if (!PyUnicode_GET_LENGTH(stripped.p)) throw Unsupported{};
                    }
                }
                cells.push_back(cell);
                if (source && !records.empty() && col==key_col) {
                    if constexpr (packed) {
                        rank=index.find(cell,n,keys.size(),key_col);
                        if (rank!=UINT32_MAX) match_offset=source->records[rank].offset;
                    } else {
                        // Records are sorted by key, but spans are in file order.
                        if (n<source->records.size() && source->cells[n*keys.size()+key_col]==cell)
                            match_offset=n*keys.size();
                        else if (keys.size()>=4) {
                            auto it=std::lower_bound(source->records.begin(),source->records.end(),cell,
                                [](const Record& r,View k){return r.key<k;});
                            if (it!=source->records.end() && it->key==cell) match_offset=it->offset;
                        }
                    }
                }
                if constexpr(packed) {
                    if(source&&source->records.size()>=4096&&match_offset!=View::npos&&col==key_col){
                        auto span=source->spans[match_offset/keys.size()];
                        View rest(start_row,in.v.data()+in.v.size()-start_row);
                        if(rest.substr(0,span.size())==span){
                            // Full raw row equality, including field names and the closing brace.
                            // Share the existing validated record, not a digest or partial prefix.
                            cells.data.resize(offset);
                            in.v=rest.substr(span.size());
                            View key=source->cells[match_offset+key_col];
                            if(!records.empty()&&key<=records.back().key)sorted=false;
                            records.push_back({key,match_offset,true,rank});
                            reused=true;break;
                        }
                    }
                }
                // The reference covers all bytes up to and including the
                // closing brace. Never reuse a partial field or a digest.
                if (match_offset!=View::npos && col-key_col<2 && col+1<keys.size()) {
                    View prev=source->cells[match_offset+col];
                    View span=source->spans[match_offset/keys.size()];
                    const char* tail=prev.data()+prev.size()+1;
                    View suffix(tail,size_t(span.data()+span.size()-tail));
                    const char* candidate_tail=in.v.data();
                    if (in.take(suffix)) {
                        if (cells.size()+keys.size()-col-1>1000000) throw Unsupported{};
                        if constexpr (packed)
                            cells.append_source(source->cells,match_offset+col+1,match_offset+keys.size(),
                                                tail,candidate_tail);
                        else {
                            auto first=source->cells.begin()+match_offset;
                            cells.insert(cells.end(),first+col+1,first+keys.size());
                        }
                        break;
                    }
                }
                if (in.take("}")) break;
                in.expect(",");
            }
            if(reused){
                in.space();if(in.take("]"))break;
                in.expect(",");in.space();continue;
            }
            if (cells.size()-offset!=keys.size() || keys.size()<2 || key_col>=keys.size())
                throw Unsupported{};
            if (!source) spans.emplace_back(start_row,in.v.data()-start_row);
            if (records.empty()) {
                if (source && keys!=source->keys) throw Unsupported{};
                if constexpr (packed) {
                    if (source) rank=index.find(cells[offset+key_col],n,keys.size(),key_col);
                }
                size_t first_size=input.size()-in.v.size();
                size_t estimate=std::min<size_t>(50000,1+input.size()/first_size);
                // Avoid reserving a large source-sized buffer when the candidate
                // is much smaller. The normal growth path still handles it.
                if (source && source->records.size()<=estimate*2)
                    estimate=std::max(estimate,source->records.size());
                records.reserve(estimate);
                if (!source) spans.reserve(estimate);
                cells.reserve(std::min<size_t>(1000000,estimate*keys.size()));
            }
            View key=cells[offset+key_col];
            if (key.empty() || (key.front()==' ' && blank(key))) throw Unsupported{};
            if (same_order && (n>=source->records.size() ||
                    source->cells[n*keys.size()+key_col]!=key)) same_order=false;
            if (!records.empty() && key<=records.back().key) sorted=false;
            records.push_back({key,offset});
            if constexpr (packed) records.back().rank=rank;
            in.space();
            if (in.take("]")) break;
            in.expect(","); in.space();
        }
        in.space();
        if (!in.v.empty()) throw Unsupported{};
        if constexpr (packed) {
            // A complete bijection of exact source ranks gives an in-place
            // permutation. A duplicate rank is rejected, not overwritten.
            if (source && !sorted && records.size()==source->records.size() &&
                std::all_of(records.begin(),records.end(),
                    [](const Record& r){return r.rank!=UINT32_MAX;})) {
                for (size_t i=0;i<records.size();++i) {
                    while (records[i].rank!=i) {
                        size_t target=records[i].rank;
                        if (records[target].rank==target) throw Unsupported{};
                        std::swap(records[i],records[target]);
                    }
                }
            } else check_order(sorted);
            if (!source) {
                file_ranks.resize(records.size());
                for (size_t i=0;i<records.size();++i)
                    file_ranks[records[i].offset/keys.size()]=uint32_t(i);
            }
        } else if (same_order && records.size()==source->records.size() && !sorted) {
            // Legacy path: reuse the verified original file permutation.
            std::vector<Record> ordered;
            ordered.reserve(records.size());
            for (const auto& row:source->records)
                ordered.push_back(records[row.offset/keys.size()]);
            records.swap(ordered);
        } else check_order(sorted);
    }

    void check_order(bool sorted) {
        if (!sorted) {
            std::sort(records.begin(),records.end(),[](Record x,Record y){return x.key<y.key;});
            for (size_t i=1;i<records.size();++i)
                if (records[i-1].key==records[i].key) throw Unsupported{};
        }
    }
};

// Keep the allocation path out of the hot exact-comparison loop.
template<bool canonical=false>
#if defined(_MSC_VER)
__declspec(noinline)
#elif defined(__GNUC__)
__attribute__((noinline))
#endif
static void append_change(PyObject* changes, PyObject*& row_key,
                          View key, PyObject* field, View u, View v) {
    Owned item(PyTuple_New(4));
    // Each tuple steals its references. Earlier tuples retain the row key.
    if (row_key) Py_INCREF(row_key);
    else row_key=text_value(key,false);
    if (!row_key) throw std::bad_alloc();
    PyTuple_SET_ITEM(item.p,0,row_key);
    Py_INCREF(field);
    PyTuple_SET_ITEM(item.p,1,field);
    auto* before=canonical?report_text_value(u):text_value(u,false);
    if (!before) throw std::bad_alloc();
    PyTuple_SET_ITEM(item.p,2,before);
    auto* after=canonical?report_text_value(v):text_value(v,false);
    if (!after) throw std::bad_alloc();
    PyTuple_SET_ITEM(item.p,3,after);
    if (PyList_Append(changes,item.p)<0) throw std::bad_alloc();
}

// Store borrowed offsets until membership is known. Only materialize cell
// findings that can appear after the missing/added rows in the public report.
struct ChangeRef { size_t row, col, candidate; };

template<bool packed,bool canonical>
static PyObject* materialize_changes(const std::vector<ChangeRef>& refs,
                                     size_t limit, const TableViewsT<packed,canonical>& left,
                                     const TableViewsT<packed,canonical>& right, PyObject* header) {
    limit=std::min(limit,refs.size());
    Owned result(PyList_New(limit<32 ? 0 : Py_ssize_t(limit)));
    size_t last=View::npos;
    PyObject* row_key=nullptr;
    if (limit<32) {
        for (size_t i=0;i<limit;++i) {
            auto r=refs[i];
            if (r.row!=last) { row_key=nullptr; last=r.row; }
            const auto& x=left.records[r.row];
            append_change<canonical>(result.p,row_key,x.key,PyList_GET_ITEM(header,r.col),
                          left.cells[x.offset+r.col],right.cells[r.candidate+r.col]);
        }
    } else {
        // Copy the final report shape rather than allocate a tuple and a
        // second dictionary for every dense finding. Keys are shared per call.
        Owned code(PyUnicode_FromString("CHANGED_CELL"));
        Owned kcode(PyUnicode_FromString("code")), krow(PyUnicode_FromString("row")),
              kfield(PyUnicode_FromString("field")), kexpected(PyUnicode_FromString("expected")),
              kactual(PyUnicode_FromString("actual"));
        Owned shape(PyDict_New());
        auto put=[](PyObject* dict,PyObject* k,PyObject* v) {
            if (PyDict_SetItem(dict,k,v)<0) throw std::bad_alloc();
        };
        put(shape.p,kcode.p,code.p);
        put(shape.p,krow.p,Py_None); put(shape.p,kfield.p,Py_None);
        put(shape.p,kexpected.p,Py_None); put(shape.p,kactual.p,Py_None);
        // Bounded, per-column cache. Only reuse identical byte sequences.
        // The prior report dictionary owns the cached object.
        struct ValueSlot {
            View bytes;
            PyObject* object=nullptr;
            PyObject* get(View v) {
                if (object && v==bytes) { Py_INCREF(object); return object; }
                PyObject* result=canonical?report_text_value(v):text_value(v,false);
                if (result) { bytes=v; object=result; }
                return result;
            }
        };
        std::vector<ValueSlot> before_cache(left.keys.size()),after_cache(left.keys.size());
        for (size_t i=0;i<limit;++i) {
            auto r=refs[i];
            const auto& x=left.records[r.row];
            if (r.row!=last) { row_key=nullptr; last=r.row; }
            Owned key(row_key ? (Py_INCREF(row_key),row_key) : text_value(x.key,false));
            Owned before(before_cache[r.col].get(left.cells[x.offset+r.col])),
                  after(after_cache[r.col].get(right.cells[r.candidate+r.col]));
            Owned item(PyDict_Copy(shape.p));
            put(item.p,krow.p,key.p); put(item.p,kfield.p,PyList_GET_ITEM(header,r.col));
            put(item.p,kexpected.p,before.p); put(item.p,kactual.p,after.p);
            Py_INCREF(item.p);
            PyList_SET_ITEM(result.p,i,item.p);
            row_key=key.p; // retained by the appended dictionary
        }
    }
    Py_INCREF(result.p);
    return result.p;
}

static PyObject* lazy_json_report(View a,View b,View id) {
    if(a.size()>UINT32_MAX)throw Unsupported{};
    strict_utf8(a);const char* source_start=a.data();
    struct Cell{uint32_t offset,len;};
    auto pack=[&](View v){return Cell{uint32_t(v.data()-source_start),uint32_t(v.size())};};
    auto unpack=[&](Cell c){return View(source_start+c.offset,c.len);};
    struct Row{View key,raw;size_t offset;};
    auto take=[](View& in,View token){TextInput t{in};if(!t.take(token))throw Unsupported{};in=t.v;};
    auto string_value=[](View& in){
        // Strict UTF-8 was checked once for the entire input. Compact
        // structural prefixes consume every non-string byte. No whitespace
        // skipping here; noncompact layouts use the exact general reader.
        if(!in.empty()&&in[0]=='"'){View v=in.substr(0,0);in.remove_prefix(1);return v;}
        if(in.size()>=2&&in[1]=='"'&&static_cast<unsigned char>(in[0])>=32&&in[0]!='\\'){
            View v=in.substr(0,1);in.remove_prefix(2);return v;
        }
        size_t i=0;
        while(i<in.size()){
#if defined(__SSE2__) || defined(_M_X64)
            while(in.size()-i>=16){
                auto x=_mm_loadu_si128(reinterpret_cast<const __m128i*>(in.data()+i));
                auto stop=_mm_or_si128(_mm_cmpeq_epi8(_mm_min_epu8(x,_mm_set1_epi8(31)),x),_mm_cmpeq_epi8(x,_mm_set1_epi8(92)));
                unsigned mask=unsigned(_mm_movemask_epi8(_mm_or_si128(stop,_mm_cmpeq_epi8(x,_mm_set1_epi8(34)))));
                if(!mask){i+=16;continue;}
#if defined(__GNUC__)
                i+=__builtin_ctz(mask);
#else
                while(!(mask&1)){mask>>=1;++i;}
#endif
                break;
            }
#endif
            if(i==in.size())break;
            unsigned char c=in[i++];
            if(c=='"'){View v=in.substr(0,i-1);in.remove_prefix(i);return v;}
            if(c<32)throw Unsupported{};
            if(c=='\\'){
                if(i==in.size())throw Unsupported{};
                char e=in[i++];
                if(e!='"'&&e!='\\'&&e!='b'&&e!='f'&&e!='n'&&e!='r'&&e!='t')throw Unsupported{};
            }
        }
        throw Unsupported{};
    };
    auto nonblank=[](View v){if(v.find('\\')!=View::npos)throw Unsupported{};if(ascii_only(v))return !blank(v);Owned s(text_value(v,false));Owned trimmed(PyObject_CallMethod(s.p,"strip",nullptr));return PyUnicode_GET_LENGTH(trimmed.p)!=0;};
    auto row_end=[](View& in){if(in.empty())throw Unsupported{};if(in.front()==']'){in.remove_prefix(1);if(!in.empty())throw Unsupported{};return true;}if(in.front()!=',')throw Unsupported{};in.remove_prefix(1);return false;};
    take(a,"[");take(b,"[");
    std::vector<View> keys,prefixes;std::vector<Cell> source_values;
    const char* first=a.data();View first_key;
    for(size_t c=0;;++c){
        if(c>=1000)throw Unsupported{};
        const char* start=a.data();
        take(a,c?",\"":"{\"");
        View k=string_value(a);take(a,":\"");
        if(!nonblank(k)||std::find(keys.begin(),keys.end(),k)!=keys.end())throw Unsupported{};
        keys.push_back(k);prefixes.emplace_back(start,a.data()-start);
        View v=string_value(a);source_values.push_back(pack(v));
        if(c==0){if(k!=id||!nonblank(v))throw Unsupported{};first_key=v;}
        if(!a.empty()&&a.front()=='}'){a.remove_prefix(1);break;}
    }
    if(keys.size()<2)throw Unsupported{};
    size_t cols=keys.size(),cap=std::min<size_t>(50000,1000000/cols);
    auto parse=[&](View& in,auto emit){
        const char* start=in.data();
        for(size_t c=0;c<cols;++c){take(in,prefixes[c]);emit(c,string_value(in));}
        take(in,"}");return View(start,in.data()-start);
    };
    size_t estimate=std::min(cap,1+a.size()/std::max<size_t>(1,a.data()-first));
    std::vector<Row> left;left.reserve(estimate);
    source_values.reserve(estimate*cols);
    left.push_back({first_key,View(first,a.data()-first),0});
    bool sorted=true;
    while(!row_end(a)){
        if(left.size()>=cap)throw Unsupported{};
        size_t off=source_values.size();View k;View raw=parse(a,[&](size_t c,View v){if(c==0)k=v;source_values.push_back(pack(v));});
        if(!nonblank(k))throw Unsupported{};
        if(k<=left.back().key)sorted=false;
        left.push_back({k,raw,off});
    }
    if(!sorted)std::sort(left.begin(),left.end(),[](const Row&x,const Row&y){return x.key<y.key;});
    bool duplicate=false;
    for(size_t i=1;i<left.size();++i)if(left[i-1].key==left[i].key)duplicate=true;
    // If source keys repeat, verify the candidate grammar and schema too.
    // Do not publish a partial report or turn malformed input into PASS.
    if(duplicate){
        strict_utf8(b);size_t nr=0;
        do {
            if(nr++>=cap)throw Unsupported{};
            View k;parse(b,[&](size_t c,View v){if(c==0)k=v;});
            if(!nonblank(k))throw Unsupported{};
        }while(!row_end(b));
        Py_RETURN_FALSE;
    }
    std::vector<uint32_t> slots;
    bool attempted=false;
    auto build=[&]{
        size_t n=1;while(n<2*left.size())n*=2;slots.assign(n,UINT32_MAX);
        for(size_t i=0;i<left.size();++i){size_t pos=std::hash<View>{}(left[i].key)&(n-1),probes=0;
            while(slots[pos]!=UINT32_MAX&&probes<32){pos=(pos+1)&(n-1);++probes;}
            if(slots[pos]!=UINT32_MAX){slots.clear();return;}slots[pos]=uint32_t(i);}
    };
    auto lookup=[&](View k,size_t ordinal){
        if(ordinal<left.size()&&left[ordinal].key==k)return uint32_t(ordinal);
        if(!attempted){attempted=true;build();}
        if(!slots.empty()){
            size_t pos=std::hash<View>{}(k)&(slots.size()-1);
            for(size_t n=0;n<=32;++n){uint32_t i=slots[pos];if(i==UINT32_MAX)return UINT32_MAX;if(left[i].key==k)return i;pos=(pos+1)&(slots.size()-1);}
        }
        auto it=std::lower_bound(left.begin(),left.end(),k,[](const Row&r,View v){return r.key<v;});
        return it!=left.end()&&it->key==k?uint32_t(it-left.begin()):UINT32_MAX;
    };
    std::vector<View> matches(left.size()),added_keys;
    std::vector<uint16_t> diff_counts(left.size());
    size_t nb=0;
    do{
        if(nb>=cap)throw Unsupported{};
        View raw=b,temp=b;take(temp,prefixes[0]);View k=string_value(temp);
        if(k.find('\\')!=View::npos)throw Unsupported{};
        auto rank=lookup(k,nb++);
        if(rank!=UINT32_MAX){
            if(!matches[rank].empty())duplicate=true;
            View old=left[rank].raw;
            if(raw.substr(0,old.size())==old){matches[rank]=raw.substr(0,old.size());b.remove_prefix(old.size());}
            else{
                uint16_t count=0;
                const Cell* fields=source_values.data()+left[rank].offset;
                for(size_t c=1;c<cols;++c){take(temp,prefixes[c]);View v=string_value(temp);count+=unpack(fields[c])!=v;}
                diff_counts[rank]=count;
                take(temp,"}");matches[rank]=View(raw.data(),temp.data()-raw.data());strict_utf8(matches[rank]);b=temp;
            }
        }else{
            if(!nonblank(k))throw Unsupported{};
            for(size_t c=1;c<cols;++c){take(temp,prefixes[c]);string_value(temp);}
            take(temp,"}");strict_utf8(View(raw.data(),temp.data()-raw.data()));b=temp;added_keys.push_back(k);
        }
    }while(!row_end(b));
    std::sort(added_keys.begin(),added_keys.end());
    for(size_t i=1;i<added_keys.size();++i)if(added_keys[i-1]==added_keys[i])duplicate=true;
    if(duplicate)Py_RETURN_FALSE;
    Owned header(PyList_New(0)),missing(PyList_New(0)),added(PyList_New(0));
    auto append=[](PyObject* list,View v){Owned val(text_value(v,false));if(PyList_Append(list,val.p)<0)throw std::bad_alloc();};
    for(View k:keys)append(header.p,k);
    for(size_t i=0;i<std::min<size_t>(5000,added_keys.size());++i)append(added.p,added_keys[i]);
    size_t mc=0,changed=0,total=0;
    for(size_t i=0;i<left.size();++i)if(matches[i].empty()){if(++mc<=5000)append(missing.p,left[i].key);}
    size_t membership=mc+added_keys.size(),budget=membership>=5000?0:5000-membership;
    TableViewsT<false,true> lvalues,rvalues;lvalues.keys=keys;rvalues.keys=keys;
    std::vector<ChangeRef> refs;std::vector<View> lv(cols),rv(cols);
    for(size_t i=0;i<left.size();++i){
        View y=matches[i];if(y.empty()||!diff_counts[i])continue;
        ++changed;total+=diff_counts[i];
        // Counts were computed in the validation pass. Reparse only rows that
        // contribute to the deterministic, globally capped public findings.
        if(refs.size()>=budget)continue;
        for(size_t c=0;c<cols;++c)lv[c]=unpack(source_values[left[i].offset+c]);
        parse(y,[&](size_t c,View f){rv[c]=f;});
        bool retained=false;size_t off=0;
        for(size_t c=1;c<cols&&refs.size()<budget;++c){
            if(lv[c]==rv[c])continue;
            if(!retained){off=lvalues.cells.size();lvalues.records.push_back({left[i].key,off});lvalues.cells.insert(lvalues.cells.end(),lv.begin(),lv.end());rvalues.cells.insert(rvalues.cells.end(),rv.begin(),rv.end());retained=true;}
            refs.push_back({lvalues.records.size()-1,c,off});
        }
    }
    Owned changes(materialize_changes(refs,budget,lvalues,rvalues,header.p));
    return Py_BuildValue("(OnnOOOnnnn)",header.p,Py_ssize_t(left.size()),Py_ssize_t(nb),missing.p,added.p,changes.p,Py_ssize_t(changed),Py_ssize_t(total),Py_ssize_t(mc),Py_ssize_t(added_keys.size()));
}
template<bool report=false,bool canonical=false>
static PyObject* table_changes(PyObject* args,bool xml) {
    const char *a,*b,*id;
    Py_ssize_t na,nb,nid;
    if (!PyArg_ParseTuple(args,"y#y#y#",&a,&na,&b,&nb,&id,&nid)) return nullptr;
    try {
        TableViewsT<report,canonical> left,right;
        if constexpr (report) {
            if (xml) throw Unsupported{};
            if constexpr(canonical){if(na>=8192&&nb>=8192){try{return lazy_json_report(View(a,na),View(b,nb),View(id,nid));}catch(const Unsupported&){}}}
            left.parse(View(a,na),View(id,nid));
            right.parse(View(b,nb),View(id,nid),&left);
        } else if (xml) {
            left.parse_xml(View(a,na),View(id,nid));
            right.parse_xml(View(b,nb),View(id,nid),&left);
        } else {
            left.parse(View(a,na),View(id,nid));
            right.parse(View(b,nb),View(id,nid),&left);
        }
        if (left.keys!=right.keys) throw Unsupported{};
        Owned header(PyList_New(0)), missing(PyList_New(0)), added(PyList_New(0)), changes(PyList_New(0));
        auto append=[](PyObject* list,View v) {
            Owned value(text_value(v,false));
            if (PyList_Append(list,value.p)<0) throw std::bad_alloc();
        };
        for (View k:left.keys) append(header.p,k);
        std::vector<ChangeRef> refs;
        size_t i=0,j=0,changed=0,total=0,missing_count=0,added_count=0;
        while (i<left.records.size() || j<right.records.size()) {
            if (j==right.records.size() ||
                (i<left.records.size() && left.records[i].key<right.records[j].key)) {
                if constexpr (report) {
                    if (++missing_count<=5000) append(missing.p,left.records[i].key);
                    ++i;
                } else append(missing.p,left.records[i++].key);
                continue;
            }
            if (i==left.records.size() || right.records[j].key<left.records[i].key) {
                if constexpr (report) {
                    if (++added_count<=5000) append(added.p,right.records[j].key);
                    ++j;
                } else append(added.p,right.records[j++].key);
                continue;
            }
            auto x=left.records[i++],y=right.records[j++];
            // A shared record is the exact, previously validated source
            // object, and keys are unique on both sides.
            if (y.shared) continue;
            bool different=false;
            PyObject* row_key=nullptr;
            for (size_t c=0;c<left.keys.size();++c) {
                if constexpr (report) {
                    if (left.cells.equal(x.offset+c,right.cells,y.offset+c)) continue;
                    different=true;
                    if (++total<=5000) refs.push_back({i-1,c,y.offset});
                } else {
                    View u=left.cells[x.offset+c],v=right.cells[y.offset+c];
                    if (u==v) continue;
                    different=true;
                    if (++total<=5000) append_change(changes.p,row_key,x.key,PyList_GET_ITEM(header.p,c),u,v);
                }
            }
            changed+=different;
        }
        if constexpr (report) {
            size_t membership=missing_count+added_count;
            size_t limit=membership>=5000 ? 0 : 5000-membership;
            Owned materialized(refs.empty() || !limit ? (Py_INCREF(changes.p),changes.p) :
                               materialize_changes(refs,limit,left,right,header.p));
            return Py_BuildValue("(OnnOOOnnnn)",header.p,Py_ssize_t(i),Py_ssize_t(j),missing.p,added.p,
                                 materialized.p,Py_ssize_t(changed),Py_ssize_t(total),
                                 Py_ssize_t(missing_count),Py_ssize_t(added_count));
        }
        return Py_BuildValue("(OnnOOOnn)", header.p,Py_ssize_t(i),Py_ssize_t(j),missing.p,
                             added.p,changes.p,Py_ssize_t(changed),Py_ssize_t(total));
    } catch (Unsupported&) { Py_RETURN_NONE; }
      catch (const std::bad_alloc&) { return PyErr_NoMemory(); }
      catch (...) { return PyErr_Format(PyExc_RuntimeError,"Table comparison failed"); }
}


static PyObject* json_changes(PyObject*,PyObject* args) { return table_changes(args,false); }
static PyObject* json_report_changes(PyObject*,PyObject* args) { return table_changes<true>(args,false); }
static PyObject* json_canonical_escape_changes(PyObject*,PyObject* args) { return table_changes<true,true>(args,false); }
static PyObject* inline_changes(PyObject*,PyObject* args) { return table_changes(args,true); }
