"""Bounded allocation hints based on 32 fully parsed rows, no semantic changes."""
from pathlib import Path

def rewrite(path):
    path=Path(path);s=path.read_text()
    # Revert fused single-key preflight; the first two Linux runs regressed.
    old="""        // Both conditions select the same unsupported route; scan once.
        unsigned char high=0,quotes=0;
        for(unsigned char c:data){high|=c;quotes|=c=='"';}
        if(high>=128||quotes)throw Unsupported{};"""
    new="""        if (data.find('"')!=View::npos) throw Unsupported{};
        unsigned char high=0;
        for (unsigned char c:data) high|=c;
        if (high>=128) throw Unsupported{};"""
    assert s.count(old)==1
    s=s.replace(old,new)
    old="""                            uint32_t(s.data()-bytes.data()),uint32_t(s.size())});
        }
        require(!names.empty() && !rows.empty());"""
    new="""                            uint32_t(s.data()-bytes.data()),uint32_t(s.size())});
            // Bounded hint, never used for row counts or validation.
            if(rows.size()==32&&!data.empty()){
                size_t consumed=bytes.size()-data.size();
                size_t estimate=std::min<size_t>(131072,(bytes.size()/consumed)*32+32);
                rows.reserve(estimate);
            }
        }
        require(!names.empty() && !rows.empty());"""
    assert s.count(old)==1;s=s.replace(old,new)
    old="            if(!ordered&&!hashes_ready)prepare_hashes();"
    new=old+"""
            if(rows.size()==32&&!data.empty()){
                size_t consumed=bytes.size()-data.size();
                size_t estimate=std::min<size_t>(131072,(bytes.size()/consumed)*32+32);
                rows.reserve(estimate);
                parts.reserve(estimate*width());
            }"""
    assert s.count(old)==1;s=s.replace(old,new)
    # Preallocation is an optimization only. Allocation failure must not turn
    # an otherwise processable input into an invalid result.
    s=s.replace("                rows.reserve(estimate);\n            }","                try{rows.reserve(estimate);}catch(const std::bad_alloc&){}\n            }",1)
    s=s.replace("                rows.reserve(estimate);\n                parts.reserve(estimate*width());","                try{rows.reserve(estimate);parts.reserve(estimate*width());}catch(const std::bad_alloc&){}")
    path.write_text(s)

if __name__=="__main__":
    import sys
    rewrite(sys.argv[1])
