const vm=require("node:vm"),fs=require("node:fs"),assert=require("node:assert/strict");
class El{
 constructor(){this.style={};this.children=[];this.handlers={};this.textContent="";this.value="";this.hidden=false;this.disabled=false;this.className="";}
 scrollIntoView(){}
 append(...x){this.children.push(...x)}
 replaceChildren(...x){this.children=x}
 addEventListener(n,f){this.handlers[n]=f}
 click(){if(this.handlers.click)this.handlers.click({target:this})}
}
const names=["summary","load-swap","results","context","intro","sum","diagram","caption","source","candidate","key","numeric","status","message","stats","totals","findings","download","load-bad","load-good","clear","compare","source-file","candidate-file"];
const els=Object.fromEntries(names.map(k=>[k,new El()]));
const ctx={document:{getElementById:k=>els[k],createElement:()=>new El()},TextEncoder,TextDecoder,Blob,URL,console,setTimeout};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync("web/engine.js","utf8"),ctx);
vm.runInContext(fs.readFileSync("web/ui.js","utf8"),ctx);
assert.equal(els.status.textContent,"FAIL");
assert.ok(els.totals.children[0].textContent.includes("SAME TOTAL"));
assert.equal(els.findings.children.length,2);
els["load-good"].click();assert.equal(els.status.textContent,"PASS");
els.candidate.value="id,amount\nA,1\nA,2";els.compare.click();assert.equal(els.status.textContent,"INVALID");
els.clear.click();assert.equal(els.status.textContent,"READY");assert.equal(els.download.disabled,true);
els["load-bad"].click();assert.equal(els.status.textContent,"FAIL");
console.log("UI logic: FAIL → PASS → INVALID → READY → FAIL; simulated DOM, not real browser.");
els["load-swap"].click();assert.equal(els.status.textContent,"FAIL");
els.candidate.handlers.input();assert.equal(els.status.textContent,"READY");assert.equal(els.download.disabled,true);

els.source.value="id,amount\nprivate-row,100";
els.candidate.value="id,amount\nprivate-row,99";
els.compare.click();
const summary=vm.runInContext("summary(current)",ctx);
assert.match(summary,/Changed rows: 1/);
assert.doesNotMatch(summary,/private-row|100|99/);
els.clear.click();assert.equal(els.summary.disabled,true);

// Exercise the standalone workflow builder without a network or a clipboard.
{
 const inputs = ["source","candidate","sourceBox","candidateBox","sourceSheet","candidateSheet","key",
                 "problem","feedback","copy","download","preview"];
 const ui = Object.fromEntries(inputs.map(k=>[k,new El()]));
 const html = fs.readFileSync("docs/workflow.html","utf8");
 const script = html.split("<script>")[1].split("</script>")[0];
 ui.source.value="data/approved.json";
 ui.candidate.value="data/team's file.xlsx";
 ui.candidateSheet.value="Q1";
 ui.key.value="yes";
 vm.runInNewContext(script,{document:{getElementById:k=>ui[k]}});
 const preview = ()=>ui.preview.textContent;
 assert.match(preview(),/github.event.pull_request.base.sha/);
 assert.ok(preview().includes("source: 'reviewed/data/approved.json'"));
 assert.ok(preview().includes("candidate: 'proposed/data/team''s file.xlsx'"));
 assert.ok(preview().includes("candidate-sheet: 'Q1'"));
 assert.ok(preview().includes("key: 'yes'"));
 for (const bad of ["../x.csv","/x.csv","bad\npath.csv","${{ github.token }}.csv","a.pdf"]) {
   ui.candidate.value=bad;
   ui.candidate.handlers.input();
   assert.equal(preview(),"");
   assert.ok(ui.download.disabled && ui.copy.disabled);
 }
 ui.candidate.value="data/out.csv";
 ui.candidate.handlers.input();
 assert.ok(!ui.download.disabled && !ui.copy.disabled);
 assert.doesNotMatch(preview(),/candidate-sheet/);
 console.log("Workflow builder controls passed");
}
