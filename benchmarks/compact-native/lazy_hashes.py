"""Preserve exact-key comparisons; compute composite hashes only when indexed."""
from pathlib import Path

def rewrite(path):
    path=Path(path);s=path.read_text()
    def rep(old,new,count=1):
        nonlocal s
        if s.count(old)!=count:raise ValueError("Unexpected native source: "+old)
        s=s.replace(old,new)
    rep("bool ordered=true, simple_text=false;","bool ordered=true, simple_text=false, hashes_ready=false;")
    rep("    std::vector<uint32_t> order() const {", """    void prepare_hashes() {
        if(hashes_ready)return;
        for(size_t row=0;row<rows.size();++row){
            size_t hash=0x9e3779b9u;
            for(size_t i=0;i<width();++i){
                size_t x=std::hash<View>{}(key(row,i));
                hash^=x+size_t(0x9e3779b9u)+(hash<<6)+(hash>>2);
            }
            rows[row].hash=hash;
        }
        hashes_ready=true;
    }
    std::vector<uint32_t> order() const {""")
    rep("""                size_t x=std::hash<View>{}(k);
                hash^=x+size_t(0x9e3779b9u)+(hash<<6)+(hash>>2);
                parts.push_back""","""                if(hashes_ready){
                    size_t x=std::hash<View>{}(k);
                    hash^=x+size_t(0x9e3779b9u)+(hash<<6)+(hash>>2);
                }
                parts.push_back""")
    rep("""            rows.push_back({uint32_t(s.data()-bytes.data()),uint32_t(s.size()),hash});""","""            rows.push_back({uint32_t(s.data()-bytes.data()),uint32_t(s.size()),hash});
            // Fill the prefix once, at first disorder. Later rows hash in place.
            if(!ordered&&!hashes_ready)prepare_hashes();""")
    rep("            MultiIndex ai(a),bi(b);","            a.prepare_hashes();b.prepare_hashes();\n            MultiIndex ai(a),bi(b);")
    # Fuse the quote and ASCII preflight in the ordered single-key route.
    rep("""        if (data.find('"')!=View::npos) throw Unsupported{};
        // Unsigned OR allows vectorization without relying on platform SIMD.
        unsigned char high=0;
        for (unsigned char c:data) high|=c;
        if (high>=128) throw Unsupported{};""","""        // Both conditions select the same unsupported route; scan once.
        unsigned char high=0,quotes=0;
        for(unsigned char c:data){high|=c;quotes|=c=='"';}
        if(high>=128||quotes)throw Unsupported{};""")
    path.write_text(s)

if __name__=="__main__":
    import sys
    rewrite(sys.argv[1])
