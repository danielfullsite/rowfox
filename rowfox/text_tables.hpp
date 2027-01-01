// Internal, deliberately narrow readers. Any unsupported byte or shape
// returns None for full validation by the portable parser.
struct Owned {
    PyObject* p;
    explicit Owned(PyObject* value):p(value) { if (!p) throw std::bad_alloc(); }
    ~Owned() { Py_XDECREF(p); }
    Owned(const Owned&)=delete;
};

struct TextInput {
    View v;
    bool take(View token) {
        if (v.substr(0,token.size())!=token) return false;
        v.remove_prefix(token.size());
        return true;
    }
    void expect(View token) { if (!take(token)) throw Unsupported{}; }
    void space() {
        while (!v.empty() && (v[0]==' ' || v[0]=='\t' || v[0]=='\n' || v[0]=='\r'))
            v.remove_prefix(1);
    }
    View text(bool xml) {
        if (!xml) { space(); expect("\""); }
        size_t i=0;
        while (i<v.size() && v[i]!=(xml?'<':'"')) {
            unsigned char c=v[i++];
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
};

static PyObject* text_value(View value, bool xml) {
    std::string decoded;
    if (xml && value.find('&')!=View::npos) {
        // Decode once. Numeric references and other XML forms use openpyxl.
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

static PyObject* text_table(PyObject*, PyObject* args) {
    const char* raw;
    Py_ssize_t size;
    int xml;
    if (!PyArg_ParseTuple(args,"y#p",&raw,&size,&xml)) return nullptr;
    try {
        TextInput in{View(raw,size_t(size))};
        Owned header(PyList_New(0)), rows(PyList_New(0));
        Fields keys;
        if (!xml) { in.space(); in.expect("["); in.space(); }
        for (size_t n=0;;++n) {
            if (n>=50000+size_t(xml)) throw Unsupported{};
            bool first=n==0;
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
                } else {
                    key=in.text(false);
                    in.expect(":");
                }
                View value=in.text(xml);
                if (first) {
                    if (xml) key=value;
                    if (std::find(keys.begin(),keys.end(),key)!=keys.end()) throw Unsupported{};
                    keys.push_back(key);
                    Owned name(text_value(key,xml));
                    if (PyList_Append(header.p,name.p)<0) throw std::bad_alloc();
                } else if (col>=keys.size() || (!xml && key!=keys[col])) throw Unsupported{};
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
