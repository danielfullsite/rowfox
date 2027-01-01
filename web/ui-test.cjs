const vm=require("node:vm"),fs=require("node:fs"),assert=require("node:assert/strict");
class El{
 constructor(){this.children=[];this.handlers={};this.textContent="";this.value="";this.hidden=false;this.disabled=false;this.className="";}
 append(...x){this.children.push(...x)}
 replaceChildren(...x){this.children=x}
 addEventListener(n,f){this.handlers[n]=f}
 click(){if(this.handlers.click)this.handlers.click({target:this})}
}
const names=["source","candidate","key","numeric","status","message","stats","totals","findings","download","load-bad","load-good","clear","compare","source-file","candidate-file"];
const els=Object.fromEntries(names.map(k=>[k,new El()]));
const ctx={document:{getElementById:k=>els[k],createElement:()=>new El()},TextEncoder,TextDecoder,Blob,URL,console,setTimeout};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync("web/engine.js","utf8"),ctx);
vm.runInContext(fs.readFileSync("web/ui.js","utf8"),ctx);
assert.equal(els.status.textContent,"FAIL");
assert.ok(els.totals.children[0].textContent.includes("SAME TOTAL"));
els["load-good"].click();assert.equal(els.status.textContent,"PASS");
els.candidate.value="id,amount\nA,1\nA,2";els.compare.click();assert.equal(els.status.textContent,"INVALID");
els.clear.click();assert.equal(els.status.textContent,"READY");assert.equal(els.download.disabled,true);
els["load-bad"].click();assert.equal(els.status.textContent,"FAIL");
console.log("UI logic: FAIL → PASS → INVALID → READY → FAIL; simulated DOM, not real browser.");
