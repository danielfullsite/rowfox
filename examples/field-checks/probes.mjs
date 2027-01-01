// Called after Python has checked the source digests. Node 24, no npm install.
import assert from 'node:assert/strict'
import {readFileSync, writeFileSync} from 'node:fs'
import {join} from 'node:path'
import {pathToFileURL} from 'node:url'
const [, , name, dir] = process.argv
const read = p => readFileSync(join(dir,p),'utf8')
async function run(code) {
  const path = join(dir,'probe.mts')
  writeFileSync(path,code)
  return import(pathToFileURL(path).href)
}
function check(expected,actual,key) {
  console.log(JSON.stringify({expected,actual,key}))
}
if (name === 'contrideck') {
  const src = read('Analytics.tsx')
  const {send} = await run(`
    const outcomes=()=>({}), document={createElement:()=>({click(){}})}
    let captured
    const URL={createObjectURL(blob){captured=blob;return 'local'}}
    const setTimeout=()=>{}
    ${src.slice(src.indexOf('function exportData('),src.indexOf('function Trend('))}
    export function send(rows,format){exportData(rows,format,'Demo');return captured.text()}
  `)
  const header='cohort repo number type state ci review merge created mergedAt updated url'.split(' ')
  const row={repo:'=a,"b"\nc',number:1,type:'pr',state:'open',ci:' ok',review:'@r',
             merge:'-x',created:'a',mergedAt:null,updated:'b',url:'+u'}
  assert.deepEqual(JSON.parse(await send([row],'json')),[{cohort:'Demo',...row}])
  assert.throws(()=>send([],'csv'),TypeError)
  check([header,['Demo',"'"+row.repo,'1','pr','open',"' ok","'@r","'-x",'a','','b',"'+u"]],
         await send([row],'csv'),'number')
}
if (name === 'agent') {
  const {buildCsv}=await run(read('csv.ts'))
  const rows=['=1','+1','-42','@x','a, "b"\r\nc'].map((text,i)=>({id:i+1,text,amount:-42}))
  const header=['id','text','amount']
  const columns=header.map(header=>({header,value:r=>r[header],textual:header==='text'}))
  assert.equal(buildCsv([],columns),'id,text,amount')
  const actual=buildCsv(rows,columns)
  assert.ok(actual.includes("\r\n3,'-42,-42\r\n"))
  check([header,...rows.map((r,i)=>[String(r.id),i<4?"'"+r.text:r.text,'-42'])],actual,'id')
}
if (name === 'slotly') {
  writeFileSync(join(dir,'csv.mts'),read('csv.ts'))
  const {serializeContactsCsv:save,parseContactsCsv:parse}=await run(
    read('contacts-csv.ts').replace('@/lib/csv','./csv.mts'))
  const c={name:'Zoë, "Lee"',email:'a@example.org',phone:'123',company:'',notes:'a\nb'}
  assert.deepEqual(parse('\ufeff'+save([c])+'\n\n'),[c])
  const international={...c,email:'A@example.org',phone:'+12025550123'}
  assert.deepEqual(parse(save([international])),[{...c,phone:"'+12025550123"}])
  check([Object.keys(c),Object.values(c)],save([c]),'email')
}
if (name === 'spektra') {
  const src=read('export.js')
  const {lines}=await run(`
    const S={frame:{wl:[500,501],inten:[5,9],meta:{time:new Date(0),model:'A',serial:'B',
          intMs:10,avg:2,boxcar:0,darkMs:null}}}
    const energySpectrum=()=>({offset:1,factor:[2,NaN]}), nmToEv=x=>1250/x
    export let lines
    function download(data,prefix){if(prefix==='spectrum') lines=data}
    ${src.slice(src.indexOf('function metaHeader'),src.indexOf('const stamp'))}
    ${src.slice(src.indexOf('export function exportSpectrum'),src.indexOf('/** The plot'))}
    exportSpectrum()
  `)
  assert.equal(lines[1],'# acquired: 1970-01-01T00:00:00.000Z')
  assert.equal(lines[6],'# dark_subtracted: no')
  assert.equal(lines[11],'501,'+1250/501+',9,')
  check([['wavelength_nm','energy_ev','intensity','intensity_per_mev'],
         ['500','2.5','5','8'],['501',String(1250/501),'9','']],lines.slice(9).join('\n')+'\n','wavelength_nm')
}
if (name === 'sidebarr') {
  const {parseCsv}=await run(read('csv.ts'))
  const input='id,note\r\n1,"a, ""b""\r\nc"\r\n2,\r\n'
  assert.deepEqual(parseCsv(''),[])
  assert.deepEqual(parseCsv('""\r\n'),[])
  const parsed=parseCsv(input)
  assert.deepEqual(parsed,[['id','note'],['1','a, "b"\r\nc'],['2','']])
  check(parsed,input,'id')
}
