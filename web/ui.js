"use strict";
const $=id=>document.getElementById(id);
const source="id,amount,region\nA,100.00,North\nB,90.00,South\nC,10.00,West";
const bad="id,amount,region\nA,100.00,North\nB,100.00,South";
const good="id,amount,region\nA,100.00,North\nB,90.00,South\nC,10.00,West";
let current=null;
function make(tag,txt,cls){let e=document.createElement(tag);e.textContent=txt;if(cls)e.className=cls;return e;}
function reset(){
 $("context").textContent="Check results";
 current=null;$("download").disabled=true;$("summary").disabled=true;
 $("status").className="status";$("status").textContent="READY";$("message").textContent="Choose your key and run the checks.";
 $("stats").hidden=true;$("stats").replaceChildren();$("totals").replaceChildren();$("findings").replaceChildren();
}
function run(){
 reset();
 try{
  let n=$("numeric").value.split(",").map(x=>x.trim()).filter(Boolean);
  let r=Rowfox.compareCSV($("source").value,$("candidate").value,$("key").value,n);current=r;
  $("context").textContent=$("source").value===source&&$("candidate").value===selected&&$("key").value==="id"&&$("numeric").value==="amount"?"Demo results":"Your results";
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
  $("download").disabled=false;$("summary").disabled=false;
 }catch(e){$("status").className="status invalid";$("status").textContent="INVALID";$("message").textContent=e.message;}
}
const swap="id,amount,region\nC,90.00,West\nA,100.00,North\nB,10.00,South";
const scenarios=new Map([[swap,"swap"],[bad,"missing"],[good,"fixed"]]);
const revisions={source:0,candidate:0};
let selected=swap;
function diagram(candidate){
  const mode=scenarios.get(candidate);
  const fixed=mode==="fixed", crossed=mode==="swap";
  const right=fixed?[100,90,10]:crossed?[100,10,90]:[100,100,"—"];
  const caption=fixed?"All rows match":crossed?"2 amounts swapped":"1 changed · 1 missing";
  $("caption").textContent=caption;
  $("caption").style.color=fixed?"#85eac3":"#ff9568";
  $("sum").textContent="200 → 200";
  // Fixed, synthetic demo values only. User CSV fields never enter SVG markup.
  const paths=[100,90,10].map((value,i)=>{
    const y=35+i*61, z=crossed&&i?35+(3-i)*61:y;
    const color=value===right[i]?(fixed?"#85eac3":"#b6bdc7"):"#ff6729";
    const d="M105 "+y+" C230 "+y+" 230 "+z+" 355 "+z;
    return `<g fill="${color}">
    <text x="1" y="${y+8}">${"ABC"[i]}</text><text x="443" y="${y+8}">${"ABC"[i]}</text>
    <text fill="#fff" x="68" text-anchor="middle" y="${y+8}">${value}</text>
    <text fill="#fff" x="395" text-anchor="middle" y="${y+8}">${right[i]}</text>
    <path d="${d}" stroke="#0c0d10" stroke-width="11" fill="none"/>
    <path d="${d}" class="trace" stroke="${color}" stroke-width="3" fill="none"/>
    <circle cx="105" cy="${y}" r="4"/><circle cx="355" cy="${z}" r="4"/></g>`;
  });
  $("diagram").innerHTML=`<svg viewBox="0 0 460 195" role="img" aria-label="Demo: ${caption}. A 100 to 100, B 90 to ${right[1]}, C 10 to ${right[2]}" font-family="monospace" font-size="23">${paths.join("")}</svg>`;
  $("intro").textContent=fixed?"All three orders now have the right amounts. Try another scenario or check your own files.":crossed?"Two orders traded amounts. Both files still add up to 200. Match each order by ID to find the swap.":"Order C disappeared. Order B gained 10. The total is still 200, even though one order is missing.";
}
function cancelReads(){
  for(const id of ["source","candidate"]){revisions[id]++;$(id+"-file").value="";}
}
function load(candidate){
  cancelReads();
  selected=candidate;
  $("source").value=source;$("candidate").value=candidate;
  $("key").value="id";$("numeric").value="amount";
  diagram(candidate);run();
}
function example(candidate){
  if(($("source").value!==source||$("candidate").value!==selected||$("key").value!=="id"||$("numeric").value!=="amount") &&
    ($("source").value||$("candidate").value) && !confirm("Replace your inputs with the example?"))return;
  load(candidate);
}
$("load-swap").addEventListener("click",()=>example(swap));
$("load-bad").addEventListener("click",()=>example(bad));
$("load-good").addEventListener("click",()=>example(good));
$("clear").addEventListener("click",()=>{cancelReads();$("source").value="";$("candidate").value="";reset();});
$("compare").addEventListener("click",()=>{run();$("results").scrollIntoView({block:"start"});});
for(const id of ["source","candidate","key","numeric"])$(id).addEventListener("input",()=>{
 if(id in revisions){revisions[id]++;$(id+"-file").value="";}
 reset();
});
for(const id of ["source","candidate"])$(id+"-file").addEventListener("change",async e=>{
 const file=e.target.files[0];if(!file)return;
 const rev=++revisions[id];
 $(id).value="";reset();
 try{
   if(file.size>1024*1024)throw Error("File exceeds 1 MiB.");
   const data=new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer());
   if(rev!==revisions[id])return;
   $(id).value=data;reset();
 }catch(err){
   if(rev!==revisions[id])return;
   $("status").className="status invalid";$("status").textContent="INVALID";$("message").textContent=err.message;
   e.target.value="";
 }
});
function save(text,type,name){
  const link=document.createElement("a");
  link.href=URL.createObjectURL(new Blob([text],{type}));
  link.download=name;
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
}
$("download").addEventListener("click",()=>{
  if(current)save(JSON.stringify(current,null,2),"application/json","rowfox-result.json");
});
function summary(r){
  return [
    "Rowfox · local CSV comparison · "+r.status,
    "Source rows: "+r.source_rows,
    "Export rows: "+r.candidate_rows,
    "Matched IDs: "+r.matched_rows,
    "Changed rows: "+r.changed_rows,
    "Missing rows: "+r.missing_rows,
    "Added rows: "+r.added_rows,
    "Findings: "+(r.findings_total??r.findings.length),
    "Counts only. No source authentication or contract receipt.",
    "https://github.com/danielfullsite/rowfox"
  ].join("\n");
}
$("summary").addEventListener("click",()=>{
  if(current)save(summary(current),"text/plain","rowfox-summary.txt");
});
load(swap);
