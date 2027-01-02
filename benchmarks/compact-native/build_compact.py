"""Local Linux x86_64 CPython 3.12 size experiment, NOT a release build."""
import argparse, platform, subprocess, sys, sysconfig, tempfile
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("wheel",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    if sys.platform!="linux" or platform.machine()!="x86_64" or sys.version_info[:2]!=(3,12):
        p.error("This experiment requires Linux x86_64 CPython 3.12")
    original=args.wheel.resolve()
    out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable,"-m","wheel","unpack",str(original),"-d",tmp],check=True)
        root=next(Path(tmp).iterdir())
        package=root/"rowfox"
        native=next(package.glob("_scan*.so"))
        subprocess.run(["g++","-shared","-fPIC","-std=c++17","-Os","-flto","-g0","-fvisibility=hidden",
                        "-ffunction-sections","-fdata-sections","-Wl,--gc-sections","-Wl,--strip-all","-pthread",
                        "-I"+sysconfig.get_path("include"),str(package/"_scan.cpp"),"-o",str(native)],check=True)
        # These source files are not needed at runtime. Source remains in the original distribution.
        for name in ("_scan.cpp","text_tables.hpp"):
            (package/name).unlink()
        dist=next(root.glob("*.dist-info"))
        w=dist/"WHEEL"
        w.write_text("\n".join(s for s in w.read_text().splitlines() if s and not s.startswith("Tag:"))+"\nTag: cp312-cp312-linux_x86_64\n")
        m=dist/"METADATA"
        header=m.read_bytes().split(b"\n\n",1)[0]
        m.write_bytes(header+b"\n\n# Rowfox\n\nDeterministic local verification of CSV, TSV, JSON, XLSX and other supported deliverables. See the [full documentation and source](https://github.com/danielfullsite/rowfox).\n")
        subprocess.run([sys.executable,"-m","wheel","pack",str(root),"-d",str(out)],check=True)
    print(next(out.glob("*.whl")).stat().st_size,"bytes")

if __name__=="__main__":
    main()
