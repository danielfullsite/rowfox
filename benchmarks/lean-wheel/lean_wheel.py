"""Create an experimental stripped Linux Rowfox wheel, never overwrite input.

Requires the wheel package and GNU strip. This deliberately does not publish.
Only run on your own trusted release wheel.
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("wheel",type=Path)
    p.add_argument("output_dir",type=Path)
    a=p.parse_args()
    original=a.wheel.resolve()
    output=a.output_dir.resolve()
    if sys.platform!="linux" or not original.name.startswith("rowfox-") or "linux" not in original.name or original.suffix!=".whl":
        p.error("Expected a native Linux Rowfox wheel on a Linux host")
    if not original.is_file() or (output/original.name).exists():
        p.error("Input must exist and output must not exist")
    if shutil.which("strip") is None:
        p.error("GNU strip is required")
    output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="rowfox-lean-") as tmp:
        subprocess.run([sys.executable,"-m","wheel","unpack",str(original),"-d",tmp],check=True)
        roots=list(Path(tmp).iterdir())
        if len(roots)!=1:
            raise SystemExit("Unexpected wheel layout")
        extensions=list((roots[0]/"rowfox").glob("_scan*.so"))
        if len(extensions)!=1:
            raise SystemExit("Expected one native extension")
        subprocess.run(["strip","--strip-unneeded",str(extensions[0])],check=True)
        built=Path(tmp)/"result";built.mkdir()
        subprocess.run([sys.executable,"-m","wheel","pack",str(roots[0]),"-d",str(built)],check=True)
        out=built/original.name
        if not out.is_file():
            raise SystemExit("Wheel filename changed; refusing output")
        with out.open("rb") as src,(output/original.name).open("xb") as dst:
            shutil.copyfileobj(src,dst)
    print(f"{original.stat().st_size} -> {(output/original.name).stat().st_size} bytes")

if __name__=="__main__":
    main()
