"""Reduce Windows STL worker/runtime overhead without relying on additional DLLs."""
from pathlib import Path

NATIVE = r"""
struct Unsupported {};
struct InvalidInput {};
enum class TaskStatus { pending, ok, unsupported, memory, invalid };

unsigned task_concurrency() {
#ifdef _WIN32
    SYSTEM_INFO info{};
    GetSystemInfo(&info);
    return info.dwNumberOfProcessors;
#else
    return std::thread::hardware_concurrency();
#endif
}
template<class T> class JoiningTask {
    std::optional<T> result;
    TaskStatus status=TaskStatus::pending;
#ifdef _WIN32
    HANDLE worker=nullptr;
    template<class F> struct Payload { JoiningTask* owner; F fn; };
    template<class F> static unsigned __stdcall entry(void* raw) noexcept {
        std::unique_ptr<Payload<F>> p(static_cast<Payload<F>*>(raw));
        p->owner->invoke(p->fn);
        return 0;
    }
    void join() noexcept {
        if(!worker)return;
        if(WaitForSingleObject(worker,INFINITE)!=WAIT_OBJECT_0) std::terminate();
        CloseHandle(worker);
        worker=nullptr;
    }
#else
    std::thread worker;
    void join() noexcept {if(worker.joinable())worker.join();}
#endif
    template<class F> void invoke(F& fn) noexcept {
        try {result.emplace(fn());status=TaskStatus::ok;}
        catch(const Unsupported&) {status=TaskStatus::unsupported;}
        catch(const std::bad_alloc&) {status=TaskStatus::memory;}
        catch(const InvalidInput&) {status=TaskStatus::invalid;}
        catch(const std::exception&) {status=TaskStatus::invalid;}
        catch(...) {status=TaskStatus::invalid;}
    }
public:
    JoiningTask()=default;
    JoiningTask(const JoiningTask&)=delete;
    JoiningTask& operator=(const JoiningTask&)=delete;
    ~JoiningTask(){join();}
    template<class F> void start(F&& fn){
#ifdef _WIN32
        using Fn=std::decay_t<F>;
        auto p=std::make_unique<Payload<Fn>>(Payload<Fn>{this,std::forward<F>(fn)});
        worker=reinterpret_cast<HANDLE>(_beginthreadex(nullptr,0,&entry<Fn>,p.get(),0,nullptr));
        if(!worker)throw InvalidInput{};
        p.release();
#else
        worker=std::thread([this,fn=std::forward<F>(fn)]() mutable {invoke(fn);});
#endif
    }
    T get(){
        join();
        if(status==TaskStatus::unsupported)throw Unsupported{};
        if(status==TaskStatus::memory)throw std::bad_alloc{};
        if(status!=TaskStatus::ok)throw InvalidInput{};
        return std::move(*result);
    }
};
"""
def rewrite(path):
    from compact_tasks import rewrite as compact
    path=Path(path)
    compact(path)
    s=path.read_text()
    start=s.index("// Fixed-lifetime joining worker;")
    end=s.index("struct Unsupported {};", start)+len("struct Unsupported {};")
    s=s[:start]+NATIVE+s[end:]
    s=s.replace("#include <Python.h>", """#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <process.h>
#endif
#include <Python.h>
#include <memory>
#include <type_traits>""")
    s=s.replace("#include <thread>","#ifndef _WIN32\n#include <thread>\n#endif")
    assert s.count('throw std::invalid_argument("Invalid CSV")')==1
    s=s.replace('throw std::invalid_argument("Invalid CSV")','throw InvalidInput{}')
    assert s.count("std::thread::hardware_concurrency()")==5
    # Keep the portable implementation in task_concurrency itself.
    pos=s.index("template<class T> class JoiningTask")
    s=s[:pos]+s[pos:].replace("std::thread::hardware_concurrency()","task_concurrency()")
    assert s.count("catch (const std::exception&) {return PyErr_Format")==1
    assert s.count("catch(const std::exception&){return PyErr_Format")==1
    s=s.replace("catch (const std::exception&) {return PyErr_Format", "catch (const InvalidInput&) {return PyErr_Format(PyExc_ValueError,\"Invalid key, decimal, column, row width or size limit.\");}\n    catch (const std::exception&) {return PyErr_Format")
    s=s.replace("catch(const std::exception&){return PyErr_Format", "catch(const InvalidInput&){return PyErr_Format(PyExc_ValueError,\"Invalid key, decimal, column, row width or size limit.\");}\n    catch(const std::exception&){return PyErr_Format")
    path.write_text(s)

if __name__=="__main__":
    import sys
    rewrite(sys.argv[1])
