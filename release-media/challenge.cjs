// From the repository root: node release-media/challenge.cjs /path/to/new.mp4
// Render only public synthetic examples. Requires Node, sharp, FFmpeg, Inter and DM Mono.
const fs=require("node:fs"), {spawn,execFileSync}=require("node:child_process");
const {once}=require("node:events"), assert=require("node:assert/strict");
const sharp=require("sharp");
const target=process.argv[2];
assert(target && !fs.existsSync(target),"Choose a new output path");
function verify(file,code){
  try {
    const stdout=execFileSync("python",["-m","rowfox","compare","examples/source.csv","examples/"+file+".json","--key","id","--numeric","amount","--json"]);
    assert.equal(code,0);return JSON.parse(stdout);
  } catch(err) {assert.equal(err.status,code);return JSON.parse(err.stdout)}
}
const bad=verify("draft",1),good=verify("fixed",0);
assert(bad.totals[0].equal && bad.missing_rows===1 && bad.changed_rows===1 && good.status==="PASS");
const original=fs.readFileSync("examples/source.csv","utf8").trim().split(/\r?\n/).slice(1).map(s=>s.split(","));
assert.deepEqual(original.map(r=>r.slice(0,2)),[["A","100.00"],["B","90.00"],["C","10.00"]]);
const candidates=["draft","fixed"].map(k=>JSON.parse(fs.readFileSync("examples/"+k+".json")));
const logo=fs.readFileSync("assets/wordmark-dark.svg","utf8").replace('<svg ','<svg x="83" y="154" ').replace('width="1380" height="296"','width="336" height="72"');
const ink="#121315",cream="#fff9ed",orange="#ff7043",gray="#bcbab6",green="#8be2ad";
const rect=(x,y,w,h,color)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${color}"/>`;
const txt=(x,y,v,z,c=cream,m=false,a="start")=>`<text x="${x}" y="${y}" fill="${c}" font-family="${m?"DM Mono":"Inter"}" font-size="${z}" letter-spacing="${-z*.04}" font-weight="${m?400:700}" text-anchor="${a}">${String(v).replaceAll("&","&amp;").replaceAll("<","&lt;")}</text>`;
function frame(t){
  const repaired=t>=8.5,shown=t>=3.3,final=t>=12;
  let s=rect(0,0,1080,1920,ink)+logo+rect(83,275,914,4,"#333436")+rect(83,275,914*t/15,4,orange);
  if(final){
    s+=txt(78,550,"Catch wrong",126)+txt(78,693,"rows.",126,orange)+txt(83,855,"Even when totals match.",73);
    s+=txt(83,1095,"FROM THE REPO",37,gray,true)+rect(82,1144,914,140,cream)+txt(113,1233,"python -m rowfox demo",60,ink,true);
    s+=txt(83,1480,"github.com/danielfullsite/rowfox",48,cream,true);
  }else{
    s+=txt(77,470,repaired?"Fixed rows.":shown?"One order":"Both total",131)+txt(77,614,repaired?"Same total.":shown?"vanished.":"200.",131,repaired?green:orange);
    s+=txt(84,789,"ORDER",43,gray,true)+txt(598,789,"SOURCE",43,gray,true,"end")+txt(990,789,"EXPORT",43,gray,true,"end");
    for(let i=0;i<3;i++){
      const y=927+i*125, [id,val]=original[i];
      const v=candidates[+repaired].find(r=>r.id===id)?.amount??"—";
      const hit=shown && i>0 && (i===2||t>=5.2);
      s+=rect(83,y-95,912,2,"#474747")+txt(85,y,id,69,cream,true)+txt(598,y,val,69,cream,true,"end")+txt(990,y,v,69,hit?(repaired?green:orange):cream,true,"end");
    }
    s+=rect(83,1220,912,3,gray)+txt(85,1315,"Total",65)+txt(598,1315,"200.00",69,cream,true,"end")+txt(990,1315,"200.00",69,cream,true,"end");
    s+=txt(83,1510,repaired?"PASS   All orders match.":t>=5.2?"FAIL   B gained 10. C is gone.":shown?"FAIL   Where is C?":"Would you ship it?",59,repaired?green:shown?orange:cream);
  }
  return Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1920">${s}</svg>`);
}
(async()=>{
 const proc=spawn("ffmpeg",["-loglevel","error","-n","-f","image2pipe","-framerate","12","-vcodec","png","-i","-","-an","-c:v","libx264","-threads","2","-crf","17","-preset","veryfast","-pix_fmt","yuv420p","-movflags","+faststart",target],{stdio:["pipe","ignore","inherit"]});
 const closed=once(proc,"close");
 for(let i=0;i<180;i++){
   const png=await sharp(frame(i/12)).png({compressionLevel:1}).toBuffer();
   if(!proc.stdin.write(png))await once(proc.stdin,"drain");
 }
 proc.stdin.end();assert.equal((await closed)[0],0);
})().catch(e=>{console.error(e);process.exit(1)});
