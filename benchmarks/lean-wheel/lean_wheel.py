"""Create an experimental stripped native Rowfox wheel, never overwrite input.

Requires wheel and the host platform stripping tool. This deliberately does not publish.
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
    platform_tag={"linux":"linux","darwin":"macosx","win32":"win"}.get(sys.platform)
    if not platform_tag or not original.name.startswith("rowfox-") or platform_tag not in original.name or original.suffix!=".whl":
        p.error("Expected a native Rowfox wheel matching this host OS")
    if not original.is_file() or (output/original.name).exists():
        p.error("Input must exist and output must not exist")
    if sys.platform=="win32":
        tool=shutil.which("llvm-strip") or str(Path("C:/Program Files/LLVM/bin/llvm-strip.exe"))
        if not Path(tool).is_file():
            p.error("LLVM strip is required on Windows")
        strip_args=["--strip-debug"]
    elif sys.platform=="darwin":
        tool=shutil.which("strip")
        strip_args=["-S","-x"]
    else:
        tool=shutil.which("strip")
        strip_args=["--strip-unneeded"]
    if not tool:
        p.error("Platform strip is required")
    output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="rowfox-lean-") as tmp:
        subprocess.run([sys.executable,"-m","wheel","unpack",str(original),"-d",tmp],check=True)
        roots=list(Path(tmp).iterdir())
        if len(roots)!=1:
            raise SystemExit("Unexpected wheel layout")
        extensions=list((roots[0]/"rowfox").glob("_scan*.pyd" if sys.platform=="win32" else "_scan*.so"))
        if len(extensions)!=1:
            raise SystemExit("Expected one native extension")
        subprocess.run([tool,*strip_args,str(extensions[0])],check=True)
        if sys.platform=="darwin":
            # Experimental artifact only; stripping can invalidate Mach-O signatures.
            # Ad-hoc sign for local execution, not for distribution.
            subprocess.run(["codesign","--force","--sign","-",str(extensions[0])],check=True)
            subprocess.run(["codesign","--verify","--strict",str(extensions[0])],check=True)
        built=Path(tmp)/"result";built.mkdir()
        subprocess.run([sys.executable,"-m","wheel","pack",str(roots[0]),"-d",str(built)],check=True)
        out=built/original.name
        if not out.is_file():
            raise SystemExit("Wheel filename changed; refusing output")
        # Some release binaries are already stripped. Never grow the artifact.
        # Keep the original byte-for-byte in that case, reporting no improvement.
        selected=out if out.stat().st_size<original.stat().st_size else original
        with selected.open("rb") as src,(output/original.name).open("xb") as dst:
            shutil.copyfileobj(src,dst)
    print(f"{original.stat().st_size} -> {(output/original.name).stat().st_size} bytes")

if __name__=="__main__":
    main()
