"use strict";
(() => {
  const d=window.ROWFOX_EVIDENCE, $=id=>document.getElementById(id);
  const base="https://github.com/danielfullsite/rowfox/blob/main/";
  function elem(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;}
  function row(body,values){const tr=elem("tr");values.forEach(v=>tr.append(elem("td",v)));body.append(tr);}
  const fmt=value=>Number(value).toFixed(value<1?3:2);
  function nearest(c){const own=c.tools.find(x=>x.name==="Rowfox"),other=c.tools.filter(x=>x.name!=="Rowfox").sort((a,b)=>a.median-b.median)[0];return {own,other,ratio:other.median/own.median};}
  function bars(target,items,unit){target.replaceChildren();const max=Math.max(...items.map(x=>x.value));for(const x of items){const line=elem("div",undefined,"bar-row"+(x.name==="Rowfox"?" rowfox":""));const bar=elem("div",undefined,"bar");bar.style.width=(100*x.value/max)+"%";bar.setAttribute("aria-hidden","true");line.append(elem("span",x.name),bar,elem("span",fmt(x.value)+" "+unit,"number"));target.append(line);}}
  const cases=d.cases.filter(x=>x.counted);
  $("count").textContent=cases.length;$("wins").textContent=cases.filter(x=>nearest(x).ratio>1).length+"/"+cases.length;$("three").textContent=cases.filter(x=>nearest(x).ratio>3).length+"/"+cases.length;
  d.cases.forEach((c,i)=>{const o=elem("option",c.format+" · "+c.label+(c.counted?"":" (repeat control)"));o.value=i;$("scenario").append(o);const n=nearest(c);row($("all"),[o.textContent,fmt(n.own.median),n.other.name,n.ratio.toFixed(2)+"×"]);});
  function render(){const c=d.cases[Number($("scenario").value)],n=nearest(c);const tools=[...c.tools].sort((a,b)=>$("order").value==="name"?a.name.localeCompare(b.name):a.median-b.median);bars($("chart"),tools.map(x=>({name:x.name,value:x.median})),"ms");$("comparison").textContent="Nearest measured adapter: "+n.other.name+" · "+n.ratio.toFixed(2)+"× other median / Rowfox median. "+(n.ratio>3?"Above 3×.":"Not above 3×.");$("source").href=base+c.source;$("samples").textContent=tools.map(t=>t.name+" ("+t.samples.length+" runs): "+t.samples.join(", ")).join("\n\n");}
  $("scenario").addEventListener("change",render);$("order").addEventListener("change",render);render();
  Object.entries(d.accuracy).forEach(([name,x])=>row($("accuracy"),[name.replaceAll("_"," "),x.exact_status,x.unsafe_passes,x.operational_errors]));
  function memory(){const profile=$("profile").value;const items=d.memory[profile].map(x=>({name:x.tool==="rowfox"?"Rowfox "+x.engine:x.tool.replaceAll("_"," "),value:x.peak_process_rss_kib/1024})).sort((a,b)=>a.value-b.value);bars($("memory"),items,"MiB");$("memory-source").href=base+"lab/competitive_speed_"+profile+".json";}
  $("profile").addEventListener("change",memory);memory();
  const median=a=>{a=[...a].sort((x,y)=>x-y);return a[Math.floor(a.length/2)];};
  const pairs=key=>["original","candidate"].map(w=>median(d.uvx.filter(x=>x.wheel===w).map(x=>x[key])).toFixed(3)+" s");
  row($("wheel"),["Wheel bytes",...d.wheels.map(x=>x.bytes.toLocaleString("en-US"))]);row($("wheel"),["Cold uvx demo",...pairs("cold_demo_s")]);row($("wheel"),["Cached uvx compare",...pairs("cached_compare_s")]);
})();
