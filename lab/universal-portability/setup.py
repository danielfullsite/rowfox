"""Isolated experimental portability build. Never installs/publishes Rowfox."""
import sys,os,shutil,sysconfig
if sys.platform=="linux" and "CXX" not in os.environ and not shutil.which((sysconfig.get_config_var("CXX") or "c++").split()[0]) and shutil.which("g++"):
    os.environ["CXX"]="g++"
    if shutil.which("gcc"):os.environ.setdefault("CC","gcc")
from setuptools import Extension,setup
flags=["/std:c++17","/O2","/EHsc"] if sys.platform=="win32" else ["-std=c++17","-O3"]
links=[]
if sys.platform=="linux":flags+=["-pthread"];links+=["-pthread"]
setup(name="rowfox-universal-portability-lab",version="0.0.0",packages=["rowfox"],
      ext_modules=[
          Extension("rowfox._scan",["rowfox/_scan.cpp"],language="c++",extra_compile_args=flags,extra_link_args=links),
          Extension("rowfox._csvscan",["rowfox/csv_scan.cpp"],language="c++",extra_compile_args=flags,extra_link_args=links),
          Extension("rowfox._escapescan",["rowfox/escape_build.cpp"],define_macros=[("ROWFOX_ESCAPE_REPORT_MODULE","1")],
                    language="c++",extra_compile_args=flags,extra_link_args=links),
      ])
