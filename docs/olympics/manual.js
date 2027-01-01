'use strict';
const get = id => document.getElementById(id);
let test, cases, record;
function clearScore(){
  record = null;
  get('message').textContent = '';
  get('local').hidden = true;
}
get('reply').oninput = get('provider').onchange = clearScore;
get('reset').onclick = () => {clearScore(); get('reply').value = '';};
get('copyTest').onclick = async () => {
  try {
    await navigator.clipboard.writeText(test);
    get('status').textContent = 'Copied. Open a new chat and paste once.';
  } catch {
    get('status').textContent = 'Open View prompt and select all to copy manually.';
  }
};
get('score').onclick = () => {
  clearScore();
  const raw = get('reply').value;
  const lines = raw.trim().split(/\r?\n/);
  const matches = lines.map(line => /^(\d{2}) (PASS|FAIL)$/.exec(line));
  const message = get('message');
  if(matches.length !== 24 || matches.some((m,i) => !m || Number(m[1]) !== i+1)){
    message.textContent = 'Unscored. Expected 24 lines numbered 01 through 24 with one space and PASS or FAIL. Keep the original reply for review. Do not fix model output.';
    message.focus();
    return;
  }
  const answers = matches.map(m => m[2]);
  const misses = [];
  let accepted = 0, caught = 0;
  cases.forEach((c,i) => {
    if(c.expected !== answers[i]) misses.push(i+1);
    else if(c.expected === 'PASS') accepted++;
    else caught++;
  });
  record = {event:'manual-02-batch-01',service:get('provider').value,raw,accepted,caught,misses,verified:false};
  message.textContent = 'Local only · '+record.service+' · '+(accepted+caught)+'/24 correct. '+accepted+'/12 valid exports accepted. '+caught+'/12 errors caught.';
  get('misses').textContent = misses.length ? 'Missed cases — '+misses.join(', ') : 'All cases correct.';
  get('local').hidden = false;
  message.focus();
};
get('download').onclick = () => {
  if(!record) return;
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(record,null,2)],{type:'application/json'}));
  a.download = 'rowfox-'+record.service+'-unverified.json';
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1500);
};
Promise.all(['batch.txt','results.json'].map(async path=>{
  const r=await fetch(path);
  if(!r.ok) throw Error();
  return r.text();
})).then(([p,r])=>{
  test=p;
  cases=JSON.parse(r).cases;
  if(cases.length!==24 || (p.match(/^CASE /gm)||[]).length!==24) throw Error();
  get('copyTest').disabled=get('score').disabled=false;
}).catch(()=>{get('status').textContent='Could not load the test. Please reload.';});
