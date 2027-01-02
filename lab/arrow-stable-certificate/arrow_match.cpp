// Bounded exact string-key membership; hashes route only, full bytes decide equality.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <cstdint>
#include <cstring>
#include <functional>
#include <string_view>
#include <vector>
#include <new>
static constexpr uint32_t EMPTY=0xffffffffu, LEFT=0x80000000u, MATCH=0x40000000u, MASK=0x3fffffffu;
static uint32_t rd(const unsigned char* p){return uint32_t(p[0])|(uint32_t(p[1])<<8)|(uint32_t(p[2])<<16)|(uint32_t(p[3])<<24);}
static void wr(unsigned char* p,uint32_t v){p[0]=uint8_t(v);p[1]=uint8_t(v>>8);p[2]=uint8_t(v>>16);p[3]=uint8_t(v>>24);}
struct Keys{
 Py_buffer offsets{},data{}; Py_ssize_t start=0,n=0;
 bool valid() const{
  if(start<0||n<0||n>1200000||offsets.len<4||start>offsets.len/4-1||n>offsets.len/4-1-start||data.len<0||data.len>128*1024*1024)return false;
  auto p=static_cast<const unsigned char*>(offsets.buf)+4*start;
  uint32_t a=rd(p);if(uint64_t(a)>uint64_t(data.len))return false;
  for(Py_ssize_t i=0;i<n;++i){uint32_t b=rd(p+4*(i+1));if(b<a||uint64_t(b)>uint64_t(data.len))return false;a=b;}
  return true;
 }
 std::string_view at(uint32_t i)const{
  auto p=static_cast<const unsigned char*>(offsets.buf)+4*(start+i);uint32_t a=rd(p),b=rd(p+4);
  const char* base=data.buf?static_cast<const char*>(data.buf):"";return std::string_view(base+a,b-a);
 }
 void release(){if(offsets.obj)PyBuffer_Release(&offsets);if(data.obj)PyBuffer_Release(&data);}
};
template<class Input,class Hash,class Release> static PyObject* match_impl(Input& a,Input& b,Hash hash,Release release){
 PyObject* out=PyBytes_FromStringAndSize(nullptr,a.n*4);if(!out){release();return nullptr;}
 auto dst=reinterpret_cast<unsigned char*>(PyBytes_AS_STRING(out));
 try{
  size_t slots=8;while(slots<2*size_t(a.n+b.n))slots*=2;std::vector<uint32_t> tab(slots,EMPTY);
  auto find=[&](auto k)->uint32_t*{
   size_t i=hash(k)&(slots-1);
   for(unsigned probe=0;probe<128;++probe,i=(i+1)&(slots-1)){
    auto& s=tab[i];if(s==EMPTY)return &s;
    auto found=(s&LEFT)?a.at(s&MASK):b.at(s&MASK);if(found==k)return &s;
   }
   return nullptr;
  };
  for(uint32_t i=0;i<uint32_t(b.n);++i){auto s=find(b.at(i));if(!s){Py_DECREF(out);release();Py_RETURN_NONE;}if(*s!=EMPTY){Py_DECREF(out);release();Py_RETURN_FALSE;}*s=i;}
  for(uint32_t i=0;i<uint32_t(a.n);++i){auto s=find(a.at(i));if(!s){Py_DECREF(out);release();Py_RETURN_NONE;}
   if(*s==EMPTY){*s=LEFT|i;wr(dst+4*i,EMPTY);}
   else if(*s&(LEFT|MATCH)){Py_DECREF(out);release();Py_RETURN_FALSE;}
   else{wr(dst+4*i,*s);*s|=MATCH;}
  }
 }catch(const std::bad_alloc&){Py_DECREF(out);release();return PyErr_NoMemory();}
 release();return out;
}
static PyObject* match(PyObject*,PyObject* args){
 Keys a,b;
 if(!PyArg_ParseTuple(args,"y*y*nny*y*nn",&a.offsets,&a.data,&a.start,&a.n,&b.offsets,&b.data,&b.start,&b.n))return nullptr;
 auto release=[&]{a.release();b.release();};
 if(!a.valid()||!b.valid()){release();PyErr_SetString(PyExc_ValueError,"Invalid Arrow key buffers");return nullptr;}
 return match_impl(a,b,std::hash<std::string_view>{},release);
}
struct MixedKey{
 std::string_view text;
 uint64_t integer;
 bool operator==(const MixedKey& other)const{return integer==other.integer&&text==other.text;}
};
struct MixedKeys{
 Keys strings;
 Py_buffer integers{};Py_ssize_t offset=0,n=0;
 bool valid()const{
  return strings.n==n&&strings.valid()&&offset>=0&&integers.len>=0&&offset<=integers.len/8&&n<=integers.len/8-offset;
 }
 MixedKey at(uint32_t i)const{
  uint64_t v;
  std::memcpy(&v,static_cast<const unsigned char*>(integers.buf)+8*(offset+i),8);
  return {strings.at(i),v};
 }
 void release(){strings.release();if(integers.obj)PyBuffer_Release(&integers);}
};
static PyObject* match_mixed(PyObject*,PyObject* args){
 MixedKeys a,b;
 if(!PyArg_ParseTuple(args,"y*y*nny*ny*y*nny*n",&a.strings.offsets,&a.strings.data,&a.strings.start,&a.strings.n,&a.integers,&a.offset,&b.strings.offsets,&b.strings.data,&b.strings.start,&b.strings.n,&b.integers,&b.offset))return nullptr;
 a.n=a.strings.n;b.n=b.strings.n;
 auto release=[&]{a.release();b.release();};
 if(!a.valid()||!b.valid()){release();PyErr_SetString(PyExc_ValueError,"Invalid mixed Arrow key buffers");return nullptr;}
 auto hash=[](MixedKey x){
  uint64_t h=x.integer^(uint64_t(std::hash<std::string_view>{}(x.text))+0x9e3779b97f4a7c15ULL);
  h^=h>>30;h*=0xbf58476d1ce4e5b9ULL;h^=h>>27;h*=0x94d049bb133111ebULL;h^=h>>31;return size_t(h);
 };
 return match_impl(a,b,hash,release);
}
static PyMethodDef methods[]={{"match",match,METH_VARARGS,"Exact string membership, duplicate detection, bounded probe fallback."},{"match_mixed",match_mixed,METH_VARARGS,"Exact UTF-8/int64 composite membership, duplicate detection, bounded probe fallback."},{nullptr,nullptr,0,nullptr}};
static PyModuleDef module={PyModuleDef_HEAD_INIT,"_arrow_match",nullptr,-1,methods};
PyMODINIT_FUNC PyInit__arrow_match(){return PyModule_Create(&module);}
