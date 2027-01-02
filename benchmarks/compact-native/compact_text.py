"""Remove native text readers' owning STL string/deque machinery, preserving views."""
from pathlib import Path

def rewrite(source):
    source=Path(source)
    header=source.with_name("text_tables.hpp")
    s=header.read_text()
    def sub(old,new,count=1):
        nonlocal s
        if s.count(old)!=count:raise ValueError("Unexpected text reader: "+old)
        s=s.replace(old,new)
    sub("struct TextInput {", """// The caller owns the stack buffer for the duration of the row.
static View decimal_row(size_t n, char* end) {
    char* p=end;
    do { *--p=char('0'+n%10);n/=10; } while(n);
    return View(p,size_t(end-p));
}

// Keep UTF-8 pointers owned by live immutable Python Unicode objects.
// TableViews and all its copies of these views are scoped under the GIL.
struct DecodedOwner {
    std::vector<PyObject*> values;
    DecodedOwner()=default;
    DecodedOwner(const DecodedOwner&)=delete;
    DecodedOwner& operator=(const DecodedOwner&)=delete;
    ~DecodedOwner(){for(auto* p:values)Py_DECREF(p);}
    View keep(PyObject* p) {
        const char* raw=PyUnicode_AsUTF8(p);
        if(!raw)throw std::bad_alloc();
        values.push_back(p);
        Py_INCREF(p);
        return View(raw);
    }
};

struct TextInput {""")
    sub("    std::string decoded;", "    std::vector<char> decoded;")
    sub("            decoded.append(input.v.substr(0,n));","            View piece=input.v.substr(0,n);\n            decoded.insert(decoded.end(),piece.begin(),piece.end());")
    for old,new in [("decoded+='&'","decoded.push_back('&')"),("decoded+='<'","decoded.push_back('<')"),("decoded+='>'","decoded.push_back('>')"),("decoded+=char(34)","decoded.push_back(char(34))"),("decoded+=char(39)","decoded.push_back(char(39))")]:
        sub(old,new)
    sub("        value=decoded;","        value=View(decoded.data(),decoded.size());")
    sub("            std::string number;\n            if (xml) {\n                number=std::to_string(n+1);","            char digits[3*sizeof(size_t)];\n            View number;\n            if (xml) {\n                number=decimal_row(n+1,digits+sizeof digits);")
    sub("    std::deque<std::string> decoded;","    DecodedOwner decoded;")
    sub("                auto number=std::to_string(n+1);","                char digits[3*sizeof(size_t)];\n                View number=decimal_row(n+1,digits+sizeof digits);")
    sub("                        auto* raw=PyUnicode_AsUTF8(value.p);\n                        if (!raw) throw std::bad_alloc();\n                        decoded.emplace_back(raw);\n                        cell=decoded.back();","                        cell=decoded.keep(value.p);")
    header.write_text(s)
    t=source.read_text()
    for inc in ("#include <deque>\n","#include <string>\n"):
        if t.count(inc)!=1:raise ValueError("Unexpected include: "+inc)
        t=t.replace(inc,"")
    source.write_text(t)

if __name__=="__main__":
    import sys
    rewrite(sys.argv[1])
