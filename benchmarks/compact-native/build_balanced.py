"""Build an experimental platform-local Rowfox wheel from the published native wheel."""
import argparse, os, platform, re, shutil, subprocess, sys, sysconfig, tempfile, zipfile
from pathlib import Path
from packaging.tags import sys_tags

# GCC: keep size optimization globally, selectively optimize hot CSV index routines.
HOT=("View canonical(View v)", "bool equal_decimal(View a, View b)",
     "    Table(View data, char delim, View keyname, const Fields& numeric)",
     "    void split(View s, Fields& out) const", "    bool build()", "    int64_t find(View k)const",
     "    MultiTable(View data,char delim,const Fields& keynames,const Fields& numeric)",
     "    int cmp(size_t a,const MultiTable& other,size_t b) const", "bool ascii_only(View v)",
     "    void split(View s, Fields& out) const {\n        out.clear();\n        if(!simple_text)")

def execute(args,**kwargs):
    subprocess.run([str(x) for x in args],check=True,**kwargs)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("wheel",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args()
    if sys.version_info[:2]!=(3,12) or sys.platform not in ("linux","win32","darwin"):
        p.error("Expected CPython 3.12 on Linux, Windows or macOS")
    original=a.wheel.resolve();out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        execute([sys.executable,"-m","wheel","unpack",original,"-d",tmp])
        root=next(tmp.iterdir());pkg=root/"rowfox"
        source=pkg/"_scan.cpp";native=next(pkg.glob("_scan*.pyd" if sys.platform=="win32" else "_scan*.so"))
        if sys.platform=="linux":
            text=source.read_text()
            for s in HOT:
                if s not in text:raise SystemExit("Unexpected source: "+s)
                text=text.replace(s,'__attribute__((optimize("O3"))) '+s,1)
            source.write_text(text)
            execute(["g++","-shared","-fPIC","-std=c++17","-Os","-flto","-g0","-fno-rtti","-fvisibility=hidden","-ffunction-sections","-fdata-sections","-Wl,--gc-sections","-Wl,--strip-all","-pthread","-I"+sysconfig.get_path("include"),source,"-o",native])
        elif sys.platform=="darwin":
            # Preserve the existing machine code. Remove only non-runtime symbols.
            execute(["strip","-S","-x",native])
            execute(["codesign","--force","--sign","-",native])
            execute(["codesign","--verify","--strict",native])
        else:
            # Alternate Windows compiler; statically link the CRT and require
            # PE dependency validation before removing the vendored DLL.
            from setuptools._distutils._msvccompiler import _get_vc_env
            vcenv={k.upper():v for k,v in os.environ.items()};vcenv.update({k.upper():v for k,v in _get_vc_env("x64").items()})
            clang=shutil.which("clang-cl",path=vcenv.get("PATH")) or "C:/Program Files/LLVM/bin/clang-cl.exe"
            llvm=Path(clang).parent
            vcenv["PATH"]=str(llvm)+os.pathsep+vcenv.get("PATH","")
            binary=tmp/native.name
            execute([clang,"/nologo","/LD","/std:c++17","/EHsc","/MT","/GR-","/Gy","/Gw",
                     "/clang:-Oz","/clang:-flto=thin","/clang:-fuse-ld=lld",
                     "/I"+sysconfig.get_path("include"),source,"/Fe:"+str(binary),
                     "/link","/LIBPATH:"+str(Path(sys.base_prefix)/"libs"),"/OPT:REF","/OPT:ICF"],env=vcenv,cwd=tmp)
            shutil.copyfile(binary,native)
            # /MT must remove the dependency on the original vendored C++ DLL.
            # Verify import table and delay-import table before removing any library.
            import pefile
            pe=pefile.PE(data=native.read_bytes())
            imports=[x.dll.decode("ascii").lower() for key in ("DIRECTORY_ENTRY_IMPORT","DIRECTORY_ENTRY_DELAY_IMPORT") for x in getattr(pe,key,())]
            pe.close()
            bundled=root/"rowfox.libs"
            old={f.name.lower() for f in bundled.glob("*.dll")}
            if old.intersection(imports) or any("msvcp" in n or "vcruntime" in n for n in imports):
                raise SystemExit("Static runtime not verified; keep original wheel. Imports: "+str(imports))
            if bundled.exists():shutil.rmtree(bundled)
            init=pkg/"__init__.py";s=init.read_text()
            s=re.sub(r"# start delvewheel patch.*?# end delvewheel patch\s*","",s,flags=re.S)
            init.write_text(s)
            for metadata in root.glob("*.dist-info/DELVEWHEEL"):metadata.unlink()
        # Sources remain in the original archive; runtime files and dependencies remain.
        for name in ("_scan.cpp","text_tables.hpp"):(pkg/name).unlink()
        dist=next(root.glob("*.dist-info"));w=dist/"WHEEL"
        # Do not impersonate the original repaired manylinux/minimum macOS artifact.
        tag=next(sys_tags())
        if sys.platform=="linux":tag_text="cp312-cp312-linux_"+platform.machine()
        else:tag_text=str(tag)
        w.write_text("\n".join(s for s in w.read_text().splitlines() if s and not s.startswith("Tag:"))+"\nTag: "+tag_text+"\n")
        m=dist/"METADATA";header=m.read_bytes().replace(b"\r\n",b"\n").split(b"\n\n",1)[0]
        m.write_bytes(header+b"\n\n# Rowfox\n\nDeterministic local verification of CSV, TSV, JSON, XLSX and other supported deliverables. See the [full documentation and source](https://github.com/danielfullsite/rowfox).\n")
        if sys.platform in ("darwin","win32"):
            from trim_comments import trim
            trim(root)
        execute([sys.executable,"-m","wheel","pack",root,"-d",out])
    built=next(out.glob("*.whl"))
    # Standard DEFLATE level 9 only; all RECORD hashes describe unchanged member bytes.
    compressed=built.with_suffix(".tmp")
    with zipfile.ZipFile(built) as src,zipfile.ZipFile(compressed,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as dst:
        for item in src.infolist():
            dst.writestr(item,src.read(item),compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    compressed.replace(built)
    if sys.platform in ("darwin","win32"):
        from recompress import recompress
        tighter=built.with_suffix(".zopfli.tmp")
        recompress(built,tighter)
        if tighter.stat().st_size<built.stat().st_size:tighter.replace(built)
        else:tighter.unlink()
    print("Experimental candidate bytes:",built.stat().st_size)

if __name__=="__main__":main()
