"""Build isolated modules in place, never a release package."""
import sys
from setuptools import Extension,setup
flags=['/std:c++17','/O2','/DNDEBUG'] if sys.platform=='win32' else ['-std=c++17','-O3','-DNDEBUG']
setup(name='rowfox-experimental-arrow-native',version='0.0.0',ext_modules=[Extension('_arrow_crc',['arrow_crc.cpp'],language='c++',extra_compile_args=flags),Extension('_arrow_match',['arrow_match.cpp'],language='c++',extra_compile_args=flags)])
