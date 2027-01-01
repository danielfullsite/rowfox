const {compareCSV,parseCSV}=require("./engine.js");
const assert=require("node:assert/strict");
const {spawnSync}=require("node:child_process");
const fs=require("node:fs"),os=require("node:os"),path=require("node:path");
const A="id,amount,region\nA,100.00,North\nB,90.00,South\nC,10.00,West\n";
const cases=[
 [A,"id,amount,region\nA,100,North\nB,100,South\n",["amount"]],
 [A,"region,id,amount\nWest,C,10\nSouth,B,90\nNorth,A,100\n",["amount"]],
 [A,"id,amount,region\nA,100,North\nB,90,South\nC,10,West\nD,1,West\n",["amount"]],
 [A,"id,amount\nA,100\nB,90\nC,10\n",["amount"]],
 ["id,amount,note\n01,0.1,\"hello, world\"\n02,0.2,\"line\nline\"\n","id,amount,note\n02,0.20,\"line\nline\"\n01,0.10,\"hello, world\"\n",["amount"]],
 ["id,amount\nA,0.123456789012345678901234567890\n","id,amount\nA,0.123456789012345678901234567891\n",["amount"]],
 ["id,amount\n01,10\n","id,amount\n1,10\n",["amount"]],
 ["id,amount\nA,100\n","id,amount\nA,100.0\n",[]]
];
let tmp=fs.mkdtempSync(path.join(os.tmpdir(),"rift-parity-"));
try{
 for(const [a,b,num] of cases){
  fs.writeFileSync(path.join(tmp,"a.csv"),a);fs.writeFileSync(path.join(tmp,"b.csv"),b);
  let args=["-m","rowfox","compare",path.join(tmp,"a.csv"),path.join(tmp,"b.csv"),"--key","id","--json"];
  for(const n of num)args.push("--numeric",n);
  let proc=spawnSync(process.env.PYTHON||"python",args,{encoding:"utf8"});
  if(proc.error)throw proc.error;
  assert.ok([0,1].includes(proc.status),proc.stdout+proc.stderr);
  let py=JSON.parse(proc.stdout),js=compareCSV(a,b,"id",num);
  for(const k of ["status","source_rows","candidate_rows","matched_rows","missing_rows","added_rows","changed_rows","findings"])assert.deepEqual(js[k],py[k],k);
  assert.deepEqual(js.totals.map(x=>x.equal),py.totals.map(x=>x.equal));
 }
 const invalid=["id,id\nA,B\n","id,amount\nA\n","id,amount\nA,\"10\n","id,amount\nA,10\nA,20\n"];
 for(const bad of invalid)assert.throws(()=>compareCSV(A,bad,"id",["amount"]));
 let denseA="id,amount,region\n",denseB="id,amount,region\n";
 for(let i=0;i<3000;i++){const k=String(i).padStart(5,"0");denseA+=k+",1,old\n";denseB+=k+",2,new\n";}
 let dense=compareCSV(denseA,denseB,"id",["amount"]);
 assert.equal(dense.status,"FAIL");assert.equal(dense.changed_rows,3000);assert.equal(dense.findings_total,6000);assert.equal(dense.findings.length,5000);assert.equal(dense.findings_truncated,true);
 console.log("8 Python/JS parity cases + 4 invalid controls + bounded dense mismatch PASS");
}finally{fs.rmSync(tmp,{recursive:true,force:true});}
