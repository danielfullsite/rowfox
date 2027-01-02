"""Research-only replacement of std::async with bounded joining workers."""
from pathlib import Path

HELPER = """// Fixed-lifetime joining worker; no future/shared-state allocation.
template<class T> class JoiningTask {
    std::optional<T> result;
    std::exception_ptr error;
    std::thread worker;
public:
    JoiningTask()=default;
    JoiningTask(const JoiningTask&)=delete;
    JoiningTask& operator=(const JoiningTask&)=delete;
    ~JoiningTask(){if(worker.joinable())worker.join();}
    template<class F> void start(F&& fn){
        worker=std::thread([this,fn=std::forward<F>(fn)]() mutable {
            try {result.emplace(fn());}
            catch (...) {error=std::current_exception();}
        });
    }
    T get(){
        worker.join();
        if(error)std::rethrow_exception(error);
        return std::move(*result);
    }
};
"""
def rewrite(path):
    path=Path(path);source=path.read_text()
    def replace(old,new,n=1):
        nonlocal source
        if source.count(old)!=n:raise ValueError("Unexpected source match: "+old)
        source=source.replace(old,new)
    replace("#include <future>","#include <array>\n#include <optional>\n#include <exception>")
    replace("struct Unsupported {};",HELPER+"struct Unsupported {};")
    replace("auto left_job=std::async(std::launch::async,[&](){return Table(View(left,la),char(sa),View(id,li),nums);});",
            "JoiningTask<Table> left_job;left_job.start([&](){return Table(View(left,la),char(sa),View(id,li),nums);});")
    replace("auto job=std::async(std::launch::async,[&](){return MultiTable(View(left,la),char(sa),names,nums);});",
            "JoiningTask<MultiTable> job;job.start([&](){return MultiTable(View(left,la),char(sa),names,nums);});")
    replace("std::vector<std::future<Counts>> jobs;","std::array<JoiningTask<Counts>,3> jobs;",2)
    replace("jobs.emplace_back(std::async(std::launch::async,scan,a.rows.size()*n/workers,a.rows.size()*(n+1)/workers));",
            "jobs[n-1].start([&,n](){return scan(a.rows.size()*n/workers,a.rows.size()*(n+1)/workers);});",2)
    replace("for(auto& job:jobs){auto c=job.get();","for(unsigned n=1;n<workers;++n){auto c=jobs[n-1].get();",2)
    if "std::async(" in source or "std::future<" in source:raise ValueError("Unconverted future")
    path.write_text(source)
if __name__=="__main__":
    import sys
    rewrite(sys.argv[1])
