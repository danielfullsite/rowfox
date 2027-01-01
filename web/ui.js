"use strict";
const $=id=>document.getElementById(id);
const source="id,amount,region\nA,100.00,North\nB,90.00,South\nC,10.00,West";
const bad="id,amount,region\nA,100.00,North\nB,100.00,South";
const good="id,amount,region\nA,100.00,North\nB,90.00,South\nC,10.00,West";
let current=null;
function make(tag,txt,cls){let e=document.createElement(tag);e.textContent=txt;if(cls)e.className=cls;return e;}
function reset(){
 current=null;$("download").disabled=true;
 $("status").className="status";$("status").textContent="READY";$("message").textContent="Choose your key and run the checks.";
 $("stats").hidden=true;$("stats").replaceChildren();$("totals").replaceChildren();$("findings").replaceChildren();
}
function run(){
 reset();
 try{
  let n=$("numeric").value.split(",").map(x=>x.trim()).filter(Boolean);
  let r=Rowfox.compareCSV($("source").value,$("candidate").value,$("key").value,n);current=r;
  $("status").className="status "+r.status.toLowerCase();$("status").textContent=r.status;
  $("message").textContent=r.status==="PASS"?"All declared CSV checks matched.":"These differences need attention before delivery.";
  $("stats").hidden=false;
  for(const [label,value] of [["Source rows",r.source_rows],["Output rows",r.candidate_rows],["Missing / added",r.missing_rows+" / "+r.added_rows],["Changed rows",r.changed_rows]]){
    const box=make("div","","stat");box.append(make("strong",value),make("span",label));$("stats").append(box);
  }
  for(const t of r.totals)$("totals").append(make("div",t.field+": "+t.source+" → "+t.candidate+(t.equal?(r.status==="FAIL"?" · SAME TOTAL, BUT DATA CHANGED":" · totals match"):" · totals differ"),"banner"));
  const shown=r.findings.slice(0,100);
  for(const f of shown){const li=make("li","");const parts=[];
    if(f.row!==undefined)parts.push("Row "+f.row);
    if(f.field!==undefined)parts.push("Column "+f.field);
    if(f.expected!==undefined||f.actual!==undefined)parts.push(String(f.expected)+" → "+String(f.actual));
    li.append(make("code",f.code),make("span",parts.join(" · ")));$("findings").append(li);
  }
  if(r.findings_truncated)$("findings").append(make("li","Showing first "+shown.length+" of "+r.findings_total+" findings; JSON contains the first "+r.findings.length+" and exact counts."));
  else if(r.findings.length>shown.length)$("findings").append(make("li","Showing first "+shown.length+" findings. Full result is available in JSON."));
  $("download").disabled=false;
 }catch(e){$("status").className="status invalid";$("status").textContent="INVALID";$("message").textContent=e.message;}
}
function load(candidate){$("source").value=source;$("candidate").value=candidate;$("key").value="id";$("numeric").value="amount";run();}
$("load-bad").addEventListener("click",()=>load(bad));
$("load-good").addEventListener("click",()=>load(good));
$("clear").addEventListener("click",()=>{$("source").value="";$("candidate").value="";reset();});
$("compare").addEventListener("click",run);
for(const id of ["source","candidate","key","numeric"])$(id).addEventListener("input",reset);
for(const id of ["source","candidate"])$(id+"-file").addEventListener("change",async e=>{
 const file=e.target.files[0];if(!file)return;
 reset();try{if(file.size>1024*1024)throw Error("File exceeds 1 MiB.");let data=new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer());$(id).value=data;run();}
 catch(err){$("status").className="status invalid";$("status").textContent="INVALID";$("message").textContent=err.message;}
 e.target.value="";
});
$("download").addEventListener("click",()=>{if(!current)return;const blob=new Blob([JSON.stringify(current,null,2)],{type:"application/json"});const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download="rowfox-result.json";a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);});
load(bad);
