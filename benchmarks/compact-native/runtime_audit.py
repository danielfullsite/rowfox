"""Fail closed if the native module requires any new Windows runtime DLL."""
from pathlib import Path
import sys

def verify(native,old_names):
    import pefile
    pe=pefile.PE(str(native))
    try:
        imports=[item for key in ("DIRECTORY_ENTRY_IMPORT","DIRECTORY_ENTRY_DELAY_IMPORT")
                 for item in getattr(pe,key,())]
        names=[item.dll.decode("ascii").lower() for item in imports]
        print("Windows imports:",sorted(names),flush=True)
        print("Windows image section sizes:",[(s.Name.rstrip(b"\x00").decode(),s.SizeOfRawData) for s in pe.sections],flush=True)
        for item,name in zip(imports,names):
            if name in old_names:
                raise RuntimeError("Still requires vendored dependency: "+name)
            if name in {"kernel32.dll","kernelbase.dll","ntdll.dll","python312.dll","ucrtbase.dll","msvcrt.dll"} or name.startswith("api-ms-win-crt-"):
                continue
            # CPython's official Windows install already ships these DLLs.
            # Do not accept a machine-wide redistributable or a PATH lookup.
            if name not in {"vcruntime140.dll","vcruntime140_1.dll"}:
                raise RuntimeError("Unexpected additional runtime dependency: "+name)
            dll=Path(sys.base_prefix)/name
            if not dll.is_file():
                raise RuntimeError("Runtime DLL absent from the Python installation: "+name)
            runtime=pefile.PE(str(dll))
            try:
                exports=runtime.DIRECTORY_ENTRY_EXPORT.symbols
                provided_names={s.name for s in exports if s.name}
                provided_ordinals={s.ordinal for s in exports}
                missing=[x.name or x.ordinal for x in item.imports if (x.name not in provided_names if x.name else x.ordinal not in provided_ordinals)]
                if missing:raise RuntimeError(f"Python runtime {name} lacks imports: {missing}")
            finally:
                runtime.close()
            print(f"Verified CPython-provided {name}: {len(item.imports)} imported symbols, no additional distribution",flush=True)
    finally:
        pe.close()
