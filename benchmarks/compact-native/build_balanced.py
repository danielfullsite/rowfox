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
            from windows_tasks import rewrite as workers
            from compact_text import rewrite as text_readers
            workers(source)
            text_readers(source)
            from lazy_hashes import rewrite as optimize_hashes
            optimize_hashes(source)
            from reserve_rows import rewrite as reserve_buffers
            reserve_buffers(source)
            text=source.read_text()
            for s in HOT:
                if s not in text:raise SystemExit("Unexpected source: "+s)
                text=text.replace(s,'__attribute__((optimize("O3"))) '+s,1)
            source.write_text(text)
            execute(["g++","-shared","-fPIC","-std=c++17","-Os","-flto","-g0","-fno-rtti","-fvisibility=hidden","-ffunction-sections","-fdata-sections","-Wl,--gc-sections","-Wl,--strip-all","-pthread","-I"+sysconfig.get_path("include"),source,"-o",native])
        elif sys.platform=="darwin":
            # Rebuild the same API: smaller worker and ownership machinery,
            # optimize for real throughput rather than timing a strip-only change.
            from windows_tasks import rewrite as workers
            from compact_text import rewrite as text_readers
            workers(source)
            text_readers(source)
            from lazy_hashes import rewrite as optimize_hashes
            optimize_hashes(source)
            from reserve_rows import rewrite as reserve_buffers
            reserve_buffers(source)
            execute(["clang++","-bundle","-undefined","dynamic_lookup","-std=c++17",
                     "-O3","-flto","-g0","-fno-rtti","-fvisibility=hidden",
                     "-mmacosx-version-min=11.0","-Wl,-dead_strip","-I"+sysconfig.get_path("include"),source,"-o",native])
            execute(["strip","-S","-x",native])
            execute(["codesign","--force","--sign","-",native])
            execute(["codesign","--verify","--strict",native])
            load_commands=subprocess.check_output(["otool","-l",str(native)],text=True)
            mins=re.findall(r"\bminos\s+(\d+(?:\.\d+)+)",load_commands)
            assert platform.machine()=="arm64" and mins and all(tuple(map(int,v.split("."))) <= (11,0) for v in mins),mins
            assert subprocess.check_output(["lipo","-archs",str(native)],text=True).strip()=="arm64"
            print("Verified Mach-O deployment minimum:",mins,flush=True)
        else:
            # Windows-only experiment: avoid shared-state machinery from
            # std::future while keeping bounded parallel work and exceptions.
            from windows_tasks import rewrite
            rewrite(source)
            from compact_text import rewrite as text_readers
            text_readers(source)
            from lazy_hashes import rewrite as optimize_hashes
            optimize_hashes(source)
            from reserve_rows import rewrite as reserve_buffers
            reserve_buffers(source)
            from compact_array import rewrite as compact_buffers
            compact_buffers(source)
            compile_args=["/std:c++17","/O1","/Ob2","/Oi","/Ot","/GL","/MD","/Gy","/Gw","/GR-","/D_USE_STD_VECTOR_ALGORITHMS=0"]
            mapfile=tmp/"native.map"
            link_args=["/LTCG","/OPT:REF","/OPT:ICF","/MAP:"+str(mapfile)]
            setup=tmp/"setup.py"
            setup.write_text("from setuptools import setup,Extension\nsetup(name='rowfox-compact-local',ext_modules=[Extension('rowfox._scan',["+repr(str(source))+"],language='c++',extra_compile_args="+repr(compile_args)+",extra_link_args="+repr(link_args)+")])\n")
            dst=tmp/"compiled";obj=tmp/"objects"
            execute([sys.executable,setup,"build_ext","--build-lib",dst,"--build-temp",obj],cwd=tmp)
            binary=next((dst/"rowfox").glob("_scan*.pyd"))
            shutil.copyfile(binary,native)
            from map_report import report
            report(mapfile)
            # Reuse only the OS and the interpreter's own CRT. Verify every
            # native/delay import, including symbols in CPython-shipped DLLs.
            from runtime_audit import verify
            bundled=root/"rowfox.libs"
            old={f.name.lower() for f in bundled.glob("*.dll")}
            verify(native,old)
            if bundled.exists():shutil.rmtree(bundled)
            init=pkg/"__init__.py";s=init.read_text()
            s=re.sub(r"# start delvewheel patch.*?# end delvewheel patch\s*","",s,flags=re.S)
            init.write_text(s)
            for metadata in root.glob("*.dist-info/DELVEWHEEL"):metadata.unlink()
        # Integrate the exact bounded-read implementation already checked in the source tree.
        # Do this before wheel packing so RECORD covers the actual candidate.
        gate=pkg/"gate.py";text=gate.read_text()
        start=text.index("def _read(");end=text.index("\ndef _portable_aligned",start)
        reference=(Path(__file__).resolve().parents[2]/"rowfox/gate.py").read_text()
        a=reference.index("def _read(");b=reference.index("\ndef _portable_aligned",a)
        assert "raw = stream.read(MAX_FILE + 1)" in text[start:end]
        assert "raw = stream.read(size + 1)" in reference[a:b]
        gate.write_text(text[:start]+reference[a:b]+text[end:])
        from lazy_imports import rewrite as defer_imports
        defer_imports(pkg)
        # Sources remain in the original archive; runtime files and dependencies remain.
        for name in ("_scan.cpp","text_tables.hpp"):(pkg/name).unlink()
        dist=next(root.glob("*.dist-info"));w=dist/"WHEEL"
        # Do not impersonate the original repaired manylinux/minimum macOS artifact.
        tag=next(sys_tags())
        if sys.platform=="linux":tag_text="cp312-cp312-linux_"+platform.machine()
        elif sys.platform=="darwin":tag_text="cp312-cp312-macosx_11_0_arm64"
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
    if sys.platform=="linux":
        import hashlib
        def runtime_hashes(p):
            with zipfile.ZipFile(p) as z:
                return {n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist() if not n.endswith("/") and ".dist-info/" not in n}
        with tempfile.TemporaryDirectory() as repaired:
            execute([sys.executable,"-m","auditwheel","repair","--plat","manylinux_2_24_x86_64","--wheel-dir",repaired,built])
            final=next(Path(repaired).glob("*.whl"))
            assert runtime_hashes(final)==runtime_hashes(built),"repair altered runtime content"
            execute([sys.executable,"-m","auditwheel","show",final])
            built.unlink();built=out/final.name;shutil.copyfile(final,built)
    with zipfile.ZipFile(built) as z:
        print("Largest compressed wheel members:", sorted([(i.filename,i.compress_size,i.file_size) for i in z.infolist()],key=lambda x:x[1],reverse=True)[:15],flush=True)
    print("Experimental candidate bytes:",built.stat().st_size)

if __name__=="__main__":main()
