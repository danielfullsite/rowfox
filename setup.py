"""The portable package still installs without a C++17 compiler."""
import os
import sys
import shutil
import sysconfig
from setuptools import Extension, setup

# Some Python distributions record build-time compilers absent on the target.
if sys.platform == "linux" and "CXX" not in os.environ:
    if not shutil.which((sysconfig.get_config_var("CXX") or "c++").split()[0]) and shutil.which("g++"):
        os.environ["CXX"] = "g++"

flags = ["/std:c++17", "/O2"] if sys.platform == "win32" else ["-std=c++17", "-O3"]
link_flags=[]
if sys.platform=="linux":
    flags+=["-pthread"]
    link_flags+=["-pthread"]
extensions = [Extension("rowfox._scan", ["rowfox/_scan.cpp"], language="c++", depends=["rowfox/text_tables.hpp"],
                        optional=True, extra_compile_args=flags,extra_link_args=link_flags)]
# This Linux/OpenSSL worker is opt-in; normal installation and wheels are unchanged.
if sys.platform=="linux" and sys.version_info>=(3,11) and os.getenv("ROWFOX_SCALE_EXPERIMENTAL")=="1":
    extensions.append(Extension("rowfox._scale",["rowfox/_scale.cpp"],language="c++",
        optional=True,depends=["rowfox/scale_decimal.hpp"],extra_compile_args=flags,extra_link_args=link_flags,libraries=["crypto"],
        define_macros=[("ROWFOX_BUCKETS","2048"),("ROWFOX_SPILL_BUFFER","8192")]))
setup(ext_modules=[] if os.getenv("ROWFOX_PURE") == "1" else extensions)
