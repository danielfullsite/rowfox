"""Compare preinstalled original Rowfox, compact Rowfox, and DeepDiff adapter."""
import argparse, csv, json, random, statistics, subprocess, tempfile, time
from pathlib import Path

def run(args):
    t=time.perf_counter()
    p=subprocess.run([str(x) for x in args],capture_output=True)
    return p,time.perf_counter()-t

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("original_python","compact_python","deepdiff_python","fixtures","adapter","output_dir"):
        p.add_argument(arg,type=Path)
    a=p.parse_args()
    f=a.fixtures.resolve()
    manifest=json.loads((f/"manifest.json").read_text())
    paths={"original":a.original_python.absolute(),"compact":a.compact_python.absolute(),"deepdiff":a.deepdiff_python.absolute()}
    def cmd(method,case):
        files=[f/manifest["source"],f/case["path"]]
        if method=="deepdiff":
            return [paths[method],a.adapter.resolve(),"deepdiff",*files]
        return [paths[method],"-I","-m","rowfox","compare",*files,"--key","store","--key","invoice","--numeric","amount","--json"]
    for c in manifest["cases"]:
        orig,_=run(cmd("original",c)); lean,_=run(cmd("compact",c))
        assert orig.stdout==lean.stdout and orig.returncode==lean.returncode=={"PASS":0,"FAIL":1,"INVALID":2}[c["expected"]]
    assert run([paths["compact"],"-I","-m","rowfox","demo"])[0].returncode==0
    rng=random.Random(27); trials=[]
    for _ in range(15):
        order=list(paths);rng.shuffle(order);row={}
        for method in order:
            r,row[method]=run(cmd(method,manifest["cases"][0]))
            assert r.returncode==1 and json.loads(r.stdout)["status"]=="FAIL"
        trials.append(row)
    a.output_dir.mkdir(parents=True,exist_ok=False)
    (a.output_dir/"small.json").write_text(json.dumps(dict(cases_identical=22,trials=trials,medians={m:statistics.median(x[m] for x in trials) for m in paths}),indent=2)+"\n")
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        for name,change in (("left.csv",False),("right.csv",True)):
            with (folder/name).open("w",newline="") as stream:
                w=csv.writer(stream);w.writerow(["id","region","amount","description"])
                for i in range(100000):
                    w.writerow([i,"R"+str(i%100),str(i+int(change and i==12345))+".00","item "+str(i%97)])
        rng=random.Random(39);trials=[];methods=("original","compact")
        for _ in range(6):
            order=list(methods);rng.shuffle(order);row={}
            for method in order:
                r,row[method]=run([paths[method],"-I","-m","rowfox","gate",folder/"left.csv",folder/"right.csv","--key","id","--numeric","amount","--engine","native","--json"])
                assert r.returncode==1 and json.loads(r.stdout)["status"]=="FAIL" and json.loads(r.stdout)["changed_rows"]==1
            trials.append(row)
        (a.output_dir/"large.json").write_text(json.dumps(dict(rows_per_file=100000,trials=trials,median_s={m:statistics.median(x[m] for x in trials) for m in methods},expected_changed_rows=1),indent=2)+"\n")
if __name__=="__main__":
    main()
