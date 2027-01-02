// Portable CRC32 over Arrow variable-width buffers; routing only, never equality.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <cstdint>
#include <cstring>
#include <array>
#include <limits>
static constexpr std::array<uint32_t,256> make_table(){
    std::array<uint32_t,256> t{};
    for(uint32_t i=0;i<256;++i){uint32_t c=i;for(int j=0;j<8;++j)c=(c>>1)^((c&1)?0xedb88320u:0u);t[i]=c;}
    return t;
}
static constexpr auto table=make_table();
static uint32_t read32(const unsigned char* p){return uint32_t(p[0])|(uint32_t(p[1])<<8)|(uint32_t(p[2])<<16)|(uint32_t(p[3])<<24);}
static PyObject* route(PyObject*,PyObject* args){
    Py_buffer offsets{},data{};Py_ssize_t start=0,n=0;int buckets=0;
    if(!PyArg_ParseTuple(args,"y*y*nni",&offsets,&data,&start,&n,&buckets))return nullptr;
    auto release=[&]{PyBuffer_Release(&offsets);PyBuffer_Release(&data);};
    if(start<0||n<0||buckets<1||buckets>128||offsets.len<4||start>offsets.len/4-1||n>offsets.len/4-1-start||n>PY_SSIZE_T_MAX/4||data.len<0){
        release();PyErr_SetString(PyExc_ValueError,"Invalid Arrow routing buffers");return nullptr;
    }
    PyObject* result=PyBytes_FromStringAndSize(nullptr,n*4);
    if(!result){release();return nullptr;}
    auto* dst=reinterpret_cast<unsigned char*>(PyBytes_AS_STRING(result));
    const auto* off=static_cast<const unsigned char*>(offsets.buf)+start*4;
    const auto* src=static_cast<const unsigned char*>(data.buf);
    uint32_t a=read32(off);
    if(uint64_t(a)>uint64_t(data.len)){Py_DECREF(result);release();PyErr_SetString(PyExc_ValueError,"Invalid Arrow offsets");return nullptr;}
    for(Py_ssize_t i=0;i<n;++i){
        uint32_t b=read32(off+4*(i+1));
        if(b<a||uint64_t(b)>uint64_t(data.len)){Py_DECREF(result);release();PyErr_SetString(PyExc_ValueError,"Invalid Arrow offsets");return nullptr;}
        uint32_t c=0xffffffffu;for(uint32_t k=a;k<b;++k)c=table[(c^src[k])&255]^(c>>8);
        uint32_t v=(c^0xffffffffu)%uint32_t(buckets);
        dst[4*i]=uint8_t(v);dst[4*i+1]=uint8_t(v>>8);dst[4*i+2]=uint8_t(v>>16);dst[4*i+3]=uint8_t(v>>24);a=b;
    }
    release();return result;
}
static PyMethodDef methods[]={{"route",route,METH_VARARGS,"Exact CRC32 partition routing."},{nullptr,nullptr,0,nullptr}};
static PyModuleDef module={PyModuleDef_HEAD_INIT,"_arrow_crc",nullptr,-1,methods};
PyMODINIT_FUNC PyInit__arrow_crc(){return PyModule_Create(&module);}
