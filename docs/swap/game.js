'use strict';
const $=id=>document.getElementById(id), params=new URLSearchParams(location.search);
const host='https://danielfullsite.github.io/rowfox/swap/';
let es=params.has('lang')?params.get('lang')==='es':navigator.language.startsWith('es');
const t=(en,sp)=>es?sp:en;
// The opening round is identical worldwide until midnight UTC.
const utcDay=Math.floor(Date.now()/86400000);
const daily='1'+((Math.imul(utcDay,2654435761)>>>0)%36**6).toString(36).padStart(6,'0');
let seed=/^[1-3][a-z0-9]{6}$/.test(params.get('r'))?params.get('r'):daily;
const rival=Number(params.get('beat'));
const hasRival=()=>params.get('r')===seed && Number.isInteger(rival)&&rival>=10&&rival<10000;
function randomCode(level){
  return String(level)+Math.floor(Math.random()*36**6).toString(36).padStart(6,'0');
}
function puzzle(code){
  const level=Number(code[0]), count=level+4;
  let x=parseInt(code.slice(1),36)+1;
  function rand(n){x=(Math.imul(x,1664525)+1013904223)>>>0;return Math.floor((x/4294967296)*n)}
  const base=rand(800)+100, dollars=rand(80)+10;
  let a=rand(count), b=(a+1+rand(count-1))%count;
  const values=[];
  for(let i=0;i<count;i++){
    let v;
    do {
      v=level===1?(10+rand(89))*100:level===2?(100+rand(899))*100:dollars*100+rand(100);
    }while(values.includes(v));
    values.push(v);
  }
  const out=values.slice();
  [out[a],out[b]]=[values[b],values[a]];
  const csv=list=>'id,amount\n'+list.map((v,i)=>(base+i)+','+(v/100).toFixed(2)).join('\n');
  const report=Rowfox.compareCSV(csv(values),csv(out),'id',['amount']);
  const mismatches=report.findings.map(f=>Number(f.row)-base);
  if(mismatches.length!==2||!report.totals[0].equal)throw Error('Invalid challenge');
  return {values,out,level,base,mismatches,total:values.reduce((sum,v)=>sum+v,0)};
}
let state='ready',board=puzzle(seed),chosen=[],start=0,elapsed=0,streak=0,won=false,frame;
const bestKey=()=> 'rowfox.swap.v1.'+board.level;
function best(){try{return Number(localStorage.getItem(bestKey()))||0}catch{return 0}}
function amount(cents){return '$'+(cents/100).toFixed(board.level===3?2:0)}
const seconds=ms=>(ms/1000).toFixed(2)+'s';
function paint(){
  const live=state==='live',end=state==='done';
  document.documentElement.lang=es?'es':'en';
  document.body.className=live?'live':state;
  $('lang').textContent=t('ES','EN');$('lang').disabled=live;
  $('ticket').setAttribute('aria-label',t('Orders','Pedidos'));
  $('label').textContent=(seed===daily?t('Daily challenge · 10s','Reto diario · 10s'):t('The 10-second challenge','Reto de 10 segundos'));
  let title=t('Spot the <em>swap.</em>','Caza el <em>cambio.</em>');
  let hint=t('Two orders swapped amounts. Tap both rows in 10 seconds.','Dos pedidos intercambiaron importes. Toca ambas filas en 10 segundos.');
  if(hasRival())hint=t('Beat '+seconds(rival)+'. Tap the two rows that swapped amounts.','Supera '+seconds(rival)+'. Marca las dos filas que intercambiaron importes.');
  if(live)hint=t('Tap the two rows that changed.','Toca las dos filas que cambiaron.');
  if(end){
    title=won?t('Got it! <em>','¡Listo! <em>')+seconds(elapsed)+'</em>':elapsed>=10000?t('Time’s <em>up.</em>','¡Se <em>acabó!</em>'):t('Nice <em>try.</em>','Casi <em>lo tienes.</em>');
    let ids=board.mismatches.map(i=>'#'+(i+board.base)).join(t(' and ',' y '));
    hint=t('Rowfox caught '+ids+'. The total stayed at '+amount(board.total)+'.','Rowfox detectó '+ids+'. El total siguió en '+amount(board.total)+'.');
  }
  if(end&&won&&hasRival()){
    const delta=elapsed-rival;
    hint=(delta===0?t('A tie! ','¡Empate! '):seconds(Math.abs(delta))+(delta<0?t(' faster! ',' más rápido. '):t(' behind. ',' más lento. ')))+hint;
  }
  $('title').innerHTML=title;$('hint').textContent=hint;
  $('round').textContent=(seed===daily?t('Daily','Diario'):t('Level ','Nivel ')+board.level+' / 3')+' · '+seed.toUpperCase();
  $('labels').innerHTML=t('<span>Order</span><span>Source</span><span>Export</span>','<span>Pedido</span><span>Origen</span><span>Entrega</span>');
  $('sum1').textContent=$('sum2').textContent=amount(board.total);
  $('play').textContent=end?(won?(board.level===3?t('Keep going →','Seguir →'):t('Next level →','Subir nivel →')):t('New round →','Otra ronda →')):t('Start 10s →','Jugar 10s →');
  $('share').textContent=end?t(won?'Share score ↗︎':'Challenge ↗︎','Compartir ↗︎'):t('Challenge ↗︎','Retar ↗︎');
  $('demo').textContent=t('Test your own CSV ↗︎','Prueba tu CSV ↗︎');
  $('github').textContent=t('☆ Star Rowfox on GitHub','☆ Dale una estrella a Rowfox');
  $('stats').textContent=t('Streak ','Racha ')+streak+t('   /   Level best ','   /   Récord del nivel ')+(best()?seconds(best()):'—');
  $('orders').replaceChildren();
  board.values.forEach((v,i)=>{
    let row=document.createElement('button');
    row.className='row cols';row.disabled=!live;
    let mark='';
    if(end){
      const bad=board.mismatches.includes(i),pick=chosen.includes(i);
      if(bad){row.classList.add(pick?'hit':'missed');mark=pick?'✓':'!'}
      else if(pick){row.classList.add('wrong');mark='×'}
    }
    row.innerHTML='<small>#'+(board.base+i)+'</small><span>'+amount(v)+'</span>'+(state==='ready'?'<u></u>':'<span>'+amount(board.out[i])+'</span>')+'<i>'+mark+'</i>';
    row.onclick=()=>choose(i);
    if(live)row.setAttribute('aria-pressed','false');
    $('orders').append(row);
  });
  $('status').textContent=end?t('Rowfox verified · 2 changes','Rowfox verificó 2 cambios'):live?t('0 / 2 selected','0 / 2 elegidas'):(seed===daily?t('Daily reset · 00:00 UTC','Nuevo reto · 00:00 UTC'):t('Matching totals · 2 errors','Totales iguales · 2 errores'));
  $('time').title=end?t('Elapsed','Tiempo usado'):t('Remaining','Tiempo restante');
  clock();
}
function clock(){
  let left=state==='done'?elapsed:10000-elapsed;
  $('time').textContent=(left/1000).toFixed(2);
  $('bar').style.transform='scaleX('+(10000-elapsed)/10000+')';
  document.body.classList.toggle('rush',state==='live'&&left<=3000);
}
function finish(){
  cancelAnimationFrame(frame);state='done';
  won=elapsed<10000&&chosen.length===2&&chosen.every(i=>board.mismatches.includes(i));
  streak=won?streak+1:0;
  if(won&&(!best()||elapsed<best()))try{localStorage.setItem(bestKey(),String(elapsed))}catch{}
  paint();
  if(won)celebrate();
}
function update(){
  elapsed=Math.min(10000,Math.floor(performance.now()-start));
  if(elapsed>=10000){finish();return false}
  clock();return true;
}
function tick(){if(state==='live'&&update())frame=requestAnimationFrame(tick)}
function choose(i){
  if(state!=='live'||!update())return;
  const row=$('orders').children[i],on=!chosen.includes(i);
  chosen=on?[...chosen,i]:chosen.filter(x=>x!==i);
  row.classList.toggle('sel',on);row.setAttribute('aria-pressed',String(on));
  row.lastElementChild.textContent=on?'✓':'';
  $('status').textContent=chosen.length+t(' / 2 selected',' / 2 elegidas');
  if(chosen.length===2)finish();
}
$('play').onclick=()=>{
  if(state==='live')return;
  if(state==='done'){
    seed=randomCode(Math.min(3,board.level+Number(won)));board=puzzle(seed);
    history.replaceState(null,'','?r='+seed+(es?'&lang=es':''));
  }
  document.querySelectorAll('.confetti').forEach(c=>c.remove());state='live';chosen=[];elapsed=0;paint();start=performance.now();tick();
};
document.addEventListener('keydown',e=>{
  if(e.repeat||$('sharing').open||state!=='live')return;
  if(/^[1-7]$/.test(e.key)&&Number(e.key)<=board.values.length)choose(Number(e.key)-1);
});
$('lang').onclick=()=>{es=!es;paint()};
function shareText(){
  return (state==='done'&&won?t('I found both in ','Encontré las dos en ')+seconds(elapsed)+t('. Can you beat me?', '. ¿Puedes ganarme?'):t('Same total, two wrong orders. Can you spot both in 10 seconds?', 'Mismo total, dos pedidos con error. ¿Los encuentras en 10 segundos?'))+' 🦊 Rowfox';
}
const fox=new Image();fox.src='data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSI1ODQiIGhlaWdodD0iMzYzIiB2aWV3Qm94PSIwIDAgNTg0IDM2MyI+PGcgdHJhbnNmb3JtPSJ0cmFuc2xhdGUoMCAwKSBzY2FsZSgxKSI+PHBhdGggZmlsbD0iI2ZmNGIwYiIgZD0iTTAgMzMyTDI2IDI4OEgyNjVMMjc4IDI1OEg2Nkw5MiAyMTRIMjk4TDMxMSAxODRIMTM1TDE2MSAxNDBIMjkzTDMzOCAwTDQwOCA4Nkw0NDcgMTBMNDc3IDE0OUw1MTQgMTkzTDU4NCAyMjZRNTY2IDI3MCA1MjYgMjcwSDQ3OFEzOTIgMjcwIDM1MSAzNjNRMzI4IDMzMiAyNzIgMzMyWiIvPjxwYXRoIGZpbGw9IiMxMjEzMTUiIGQ9Ik00NTUgMTcybDI1IDI1LTI1IDI1LTI1LTI1WiIvPjwvZz48L3N2Zz4K';
function drawCard(){
  const c=$('card').getContext('2d');
  c.fillStyle='#fff9ed';c.fillRect(0,0,1080,1080);
  function line(str,x,y,size,color='#151515',font='Arial',max=940){
    c.font='bold '+size+'px '+font;c.fillStyle=color;c.fillText(str,x,y,max);
  }
  if(fox.naturalWidth)c.drawImage(fox,70,76,125,78);
  line('Rowfox',200,142,65);line('#'+seed.toUpperCase(),737,132,43,'#151515','monospace');
  let score=state==='done'&&won;
  line(score?t('My time','Mi tiempo'):t('Spot the','Caza el'),64,369,168);
  line(score?seconds(elapsed):t('swap.','cambio.'),58,612,225,'#ed4507');
  line(score?t('Can you beat me?','¿Puedes ganarme?'):t('2 wrong rows. 10 seconds.','2 errores. 10 segundos.'),74,752,68);
  for(let i=0;i<40;i++){c.fillStyle='#171717';c.fillRect(70+i*23,841+23*(i%2),23,23)}
  line('danielfullsite.github.io/rowfox/swap/?r='+seed,70,982,35,'#151515','monospace');
}
$('share').onclick=()=>{
  const url=host+'?r='+seed+(state==='done'&&won?'&beat='+elapsed:hasRival()?'&beat='+rival:'')+(es?'&lang=es':'');
  $('link').value=url;$('shareTitle').textContent=t('Challenge a friend','Reta a alguien');
  $('copy').textContent=t('Copy challenge link','Copiar enlace del reto');
  $('download').textContent=t('Save PNG ↓','Guardar PNG ↓');
  $('native').textContent=t('Share ↗︎','Compartir ↗︎');$('native').hidden=!navigator.share;
  $('post').href='https://twitter.com/intent/tweet?text='+encodeURIComponent(shareText())+'&url='+encodeURIComponent(url);
  drawCard();$('download').href=$('card').toDataURL('image/png');$('sharing').showModal();
};
$('native').onclick=async()=>{try{await navigator.share({title:'Rowfox',text:shareText(),url:$('link').value})}catch(e){if(e.name!=='AbortError')$('copy').click()}};
$('copy').onclick=async()=>{
  try{await navigator.clipboard.writeText($('link').value);$('copy').textContent=t('Copied ✓','Copiado ✓')}
  catch{$('link').select();$('copy').textContent=t('Select and copy above','Copia el enlace de arriba')}
};
$('link').onclick=()=>$('link').select();
$('close').onclick=()=>$('sharing').close();
paint();

function celebrate(){
  if(matchMedia('(prefers-reduced-motion: reduce)').matches||!Element.prototype.animate)return;
  const box=$('ticket').getBoundingClientRect();
  for(let n=0;n<30;n++){
    const dot=document.createElement('i');
    dot.className='confetti';
    dot.style.left=(box.left+box.width*(n%2))+'px';
    dot.style.top=(box.top+box.height*.45)+'px';
    dot.style.background=['#ff5116','#ffb700','#111','#0c9460'][n%4];
    document.body.append(dot);
    const x=(n%2?-1:1)*(25+Math.random()*box.width*.65);
    dot.animate([{transform:'translateY(0)'},{transform:'translate('+x*.6+'px,-'+(50+Math.random()*160)+'px) rotate(260deg)',offset:.4},{transform:'translate('+x+'px,130px) rotate(550deg)',opacity:0}],{duration:670+Math.random()*380,easing:'ease-out'}).onfinish=()=>dot.remove();
  }
}
