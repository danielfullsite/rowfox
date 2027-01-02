'use strict';
const $=id=>document.getElementById(id);
let data,models,seed,ids,index,timed,tick,deadline,active,historyLog;
const norm=s=>s.trim().toUpperCase();
const ok=(m,i)=>norm(m.answers[i])===data.cases[i].expected;
const hits=(m,list)=>list.filter(i=>ok(m,i)).length;
const params=new URLSearchParams(location.search);
const replay=Number(params.get('r'))>>>0;
const goal=replay && /^[0-5]$/.test(params.get('score')) ? Number(params.get('score')) : null;
const inviteTimed=params.get('mode')!=='free';
const daily=Number(new Date().toISOString().slice(0,10).replaceAll('-',''));
let opponent=null;
function init(d){
  data=d;
  models=d.models.map(m=>{
    const total=d.cases.map((_,i)=>i);
    const clean=hits(m,total.filter(i=>d.cases[i].expected==='PASS'));
    return {...m,clean,score:hits(m,total)};
  }).sort((a,b)=>b.score-a.score);
  $('ranking').innerHTML=models.map(m=>'<tr><td>'+(models.findIndex(x=>x.score===m.score)+1)+'　'+m.name+'<small>'+m.quant+'</small></td><td>'+m.clean+'/12</td><td>'+(m.score-m.clean)+'/12</td><td><b>'+m.score+'/24</b></td></tr>').join('');
  $('insight').textContent='Same score, opposite mistakes. SmolLM2 360M rejected every export. Qwen2.5 0.5B accepted every one.';
  $('viewer').innerHTML='<select aria-label="Choose a case" id="case">'+d.cases.map((c,i)=>'<option value="'+i+'">Case '+(i+1)+' · '+c.kind+'</option>').join('')+'</select><pre id="raw"></pre>';
  const inspect=()=>{
    const i=Number($('case').value),c=data.cases[i];
    $('raw').textContent='Source → export (°C)\n'+rows(c).map(r=>r.join('   ')).join('\n')+'\n\nExpected '+c.expected+'\n'+models.map(m=>m.name+'  '+JSON.stringify(m.answers[i])).join('\n')+'\n\n'+d.checks[i];
  };
  inspect();$('case').onchange=inspect;
  $('event').textContent=replay?'Friend challenge':'Daily / '+new Date().toISOString().slice(5,10)+' UTC';
  $('invitation').textContent=goal!==null?'Score to beat · '+goal+'/5 · '+(inviteTimed?'10s per round':'Untimed'):replay?'You have the same five cases.':'New draw at midnight UTC.';
  if(replay) $('start').textContent='Accept challenge →';
  if(goal!==null) $('practice').hidden=true;
  for(const id of ['start','practice']){
    $(id).disabled=false;
    $(id).onclick=()=>start(goal===null?id==='start':inviteTimed,replay||daily);
  }
}
function rows(c){
  const map=new Map(c.export);
  return c.source.map(([k,v])=>[k,v,map.get(k)??'—']);
}
function start(clock,s){
  opponent=s===replay&&s?goal:null;
  seed=s||crypto.getRandomValues(new Uint32Array(1))[0]||29;
  let state=seed;
  const pool=data.cases.map((_,i)=>i);
  ids=Array.from({length:5},()=>{
    state=(Math.imul(1664525,state)+1013904223)>>>0;
    return pool.splice(Math.floor(state/4294967296*pool.length),1)[0];
  });
  timed=clock;index=0;historyLog=[];
  $('audit').open=false;
  round();
}
function focusGame(){
  $('arena').focus({preventScroll:true});
  $('arena').scrollIntoView({block:'start'});
}
function round(){
  const c=data.cases[ids[index]];
  $('arena').innerHTML='<div class="game"><div class="row tag"><span>Round '+(index+1)+' / 5</span><span id="seconds">'+(timed?'10s':'Untimed')+'</span></div><div id="track"><div id="bar"></div></div><h2>Does it match?</h2><p>Compare daily highs by date. A dash means the export lost a row.</p><table><thead><tr><th>Seattle</th><th>Source °C</th><th>Export °C</th></tr></thead><tbody>'+rows(c).map(r=>'<tr><td>'+r.join('</td><td>')+'</td></tr>').join('')+'</tbody></table><div id="feedback" role="status"></div><div class="actions" id="choices"><button class="dark" id="fail">Mismatch</button><button id="pass">Match</button></div></div>';
  $('fail').onclick=()=>answer('FAIL');$('pass').onclick=()=>answer('PASS');
  focusGame();
  deadline=performance.now()+10000;active=true;
  if(timed) tick=setInterval(()=>{
    const left=Math.max(0,deadline-performance.now());
    $('seconds').textContent=Math.ceil(left/1000)+'s';
    $('bar').style.width=left/100+'%';
    if(!left)answer('TIME');
  },60);
}
function answer(value){
  if(!active)return;
  active=false;clearInterval(tick);
  if(timed&&performance.now()>=deadline)value='TIME';
  const i=ids[index],c=data.cases[i],right=c.expected===value;
  historyLog.push(right);
  const changes=[];
  rows(c).forEach(([k,a,b],j)=>{
    if(a!==b){
      $('arena').querySelectorAll('tbody tr')[j].className='bad';
      changes.push(k+' '+a+' → '+b);
    }
  });
  const msg=({clean:'All four dates match.',edit:'One value changed.',swap:'Two values traded places.',missing:'One day is missing.'})[c.kind];
  $('feedback').innerHTML='<h3>'+(right?'Correct.':value==='TIME'?'Time’s up.':'Missed it.')+'</h3>'+msg+' '+changes.join(' · ')+'<p>'+models.filter(m=>ok(m,i)).length+' of '+models.length+' models got this right.</p>';
  $('choices').innerHTML='<button id="next">'+(index===4?'See scores':'Next round')+' →</button>';
  $('next').onclick=()=>++index===5?finish():round();
  $('next').focus({preventScroll:true});
  $('next').scrollIntoView({block:'nearest'});
}
function finish(){
  const score=historyLog.filter(Boolean).length;
  const beaten=models.filter(m=>score>hits(m,ids)).length;
  const icons=historyLog.map(v=>v?'🟧':'⬜').join('');
  const url=location.origin+location.pathname+'?r='+seed+'&score='+score+'&mode='+(timed?'clock':'free');
  const text='I got '+score+'/5 and beat '+beaten+' of 3 local models in the Rowfox AI Spreadsheet Olympics. '+icons+' '+(timed?'10s per round. ':'Untimed. ')+(score===5?'Can you match it?':'Can you beat me?');
  $('arena').innerHTML='<div class="game"><div class="tag">Your score · '+(timed?'10s per round':'Untimed')+'</div><div id="numbers">'+score+'/5</div><p>'+icons+'</p><h3>You beat '+beaten+' of '+models.length+' models.</h3><p>Same five cases, pre-aligned for human readers. Ties don’t count as wins.</p>'+models.map(m=>'<div class="row"><span>'+m.name+'</span><strong>'+hits(m,ids)+'/5</strong></div>').join('')+'<div class="actions"><button id="share">Challenge a friend</button><button id="again" class="dark">New game</button></div><button id="save" class="link">Save scorecard ↓</button><div id="copy" role="status"></div><p><a href="../playground.html#workspace">Check your own CSVs locally →</a><br><small>No upload or account required.</small></p><a href="https://github.com/danielfullsite/rowfox">Rowfox on GitHub ↗︎</a></div>';
  if(opponent!==null){
    const verdict=document.createElement('p');
    verdict.textContent=(score===opponent?'You tied':score>opponent?'You won':'You lost')+' · '+score+' vs '+opponent+' (shared score)';
    $('numbers').after(verdict);
  }
  $('save').onclick=()=>saveCard(score,beaten);
  $('again').onclick=()=>start(timed,0);
  $('share').onclick=async()=>{
    try{
      if(navigator.share){await navigator.share({text,url});return;}
      await navigator.clipboard.writeText(text+' '+url);$('copy').textContent='Copied score and link!';
    }catch(e){if(e.name!=='AbortError')$('copy').textContent=text+' '+url;}
  };
  focusGame();
}
function saveCard(score,beaten){
  const canvas=document.createElement('canvas');
  canvas.width=1080;canvas.height=1350;
  const ctx=canvas.getContext('2d');
  const ink='#191a17',paper='#fff9ed',orange='#ff561b';
  function box(x,y,w,h,color){
    ctx.fillStyle=color;ctx.fillRect(x,y,w,h);
  }
  function type(str,x,y,size,color=ink){
    ctx.fillStyle=color;ctx.font='bold '+size+'px Arial,sans-serif';ctx.fillText(str,x,y,925);
  }
  box(0,0,1080,1350,paper);
  const fox=document.querySelector('.brand img');
  if(fox.complete&&fox.naturalWidth)ctx.drawImage(fox,58,24,136,136);
  type('Rowfox',200,115,62);
  box(80,172,920,4,ink);
  type('AI SPREADSHEET OLYMPICS',80,266,43);
  type(score+'/5',60,577,335);
  historyLog.forEach((right,i)=>{
    box(80+i*188,651,164,99,right?orange:ink);
    type(right?'✓':'×',136+i*188,722,58,right?ink:paper);
  });
  type('I beat '+beaten+' of 3 local models.',80,845,67);
  type((timed?'10s per round':'Untimed')+'   /   Challenge '+seed,80,919,41);
  box(0,1010,1080,340,ink);
  type(score===5?'Can you match it?':'Can you beat me?',80,1150,90,orange);
  type('danielfullsite.github.io/rowfox/olympics/',80,1255,42,paper);
  const a=document.createElement('a');
  a.download='Rowfox-'+seed+'.png';a.href=canvas.toDataURL('image/png');a.click();
}
fetch('results.json').then(r=>r.json()).then(init).catch(()=>{$('insight').textContent='Could not load the results. Please reload.'});
