/* Rowfox browser engine: exact CSV comparison, intentionally smaller than Python CLI. */
(function (global) {
  "use strict";
  const LIMIT = 1024 * 1024, MAX_ROWS=5000, MAX_COLS=200;
  const fail = (msg) => { throw new Error(msg); };
  function parseCSV(text) {
    if(typeof text!=="string" || new TextEncoder().encode(text).length>LIMIT)fail("CSV must be at most 1 MiB.");
    if(text.charCodeAt(0)===0xFEFF)text=text.slice(1);
    const rows=[];let row=[],cell="",state=0,started=false;
    function pushCell(){row.push(cell);cell="";state=0;started=true;if(row.length>MAX_COLS)fail("Too many columns.");}
    function pushRow(){pushCell();rows.push(row);row=[];started=false;if(rows.length>MAX_ROWS+1)fail("Too many rows.");}
    for(let i=0;i<text.length;i++){
      const ch=text[i],next=text[i+1];
      if(state===1){
        if(ch==='"'&&next==='"'){cell+='"';i++;}
        else if(ch==='"')state=2;
        else cell+=ch;
        started=true;continue;
      }
      if(ch==="," ){pushCell();continue;}
      if(ch==="\r"||ch==="\n"){if(ch==="\r"&&next==="\n")i++;pushRow();continue;}
      if(state===2)fail("Unexpected character after a quoted cell.");
      if(ch==='"'){if(cell.length)fail("Unexpected quote in an unquoted cell.");state=1;started=true;continue;}
      cell+=ch;started=true;
    }
    if(state===1)fail("Unclosed quote.");
    if(started||row.length||cell.length)pushRow();
    if(rows.length<2)fail("A header and at least one row are required.");
    const cols=rows.shift();
    if(cols.some(c=>!c.trim())||new Set(cols).size!==cols.length)fail("Headers must be nonempty and unique.");
    const data=rows.map(r=>{if(r.length!==cols.length)fail("Row width differs from header.");return new Map(cols.map((k,i)=>[k,r[i]]));});
    return {cols,data};
  }
  const SCALE=10n**30n;
  function decimal(s){
    if(typeof s!=="string"||s.trim()!==s||!/^[-+]?[0-9]{1,60}(\.[0-9]{1,30})?$/.test(s))fail("Numeric cells must be plain decimals.");
    let sign=s[0]==="-"?-1n:1n;
    let p=s.replace(/^[-+]/,"").split(".");
    return sign*(BigInt(p[0])*SCALE+BigInt((p[1]||"").padEnd(30,"0")));
  }
  function format(n){let sign=n<0n?"-":"";if(n<0n)n=-n;let frac=(n%SCALE).toString().padStart(30,"0").replace(/0+$/,"");return sign+(n/SCALE).toString()+(frac?"."+frac:"");}
  function compareCSV(source,candidate,key,numeric){
    let a=parseCSV(source),b=parseCSV(candidate);
    if(!key||numeric.includes(key)||new Set(numeric).size!==numeric.length)fail("Choose one key and unique numeric columns.");
    function index(t){
      if(!t.cols.includes(key))fail("Key column missing.");
      let m=new Map();
      for(let row of t.data){let k=row.get(key);if(!k.trim()||m.has(k))fail("Blank or duplicate key.");m.set(k,row);}
      return m;
    }
    let left=index(a),right=index(b);
    if(numeric.some(f=>!a.cols.includes(f)||!b.cols.includes(f)))fail("Numeric column missing.");
    let columns=a.cols.filter(c=>c!==key&&b.cols.includes(c));if(!columns.length)fail("No shared value columns.");
    let totals=numeric.map(f=>{
      let x=0n,y=0n;for(let r of left.values())x+=decimal(r.get(f));for(let r of right.values())y+=decimal(r.get(f));
      return {field:f,source:format(x),candidate:format(y),equal:x===y};
    });
    let findings=[],findingCount=0,changed=new Set(),missing=0,added=0,matched=0;
    const emit=f=>{findingCount++;if(findings.length<5000)findings.push(f);};
    for(let c of a.cols)if(!b.cols.includes(c))emit({code:"MISSING_COLUMN",field:c});
    for(let c of b.cols)if(!a.cols.includes(c))emit({code:"ADDED_COLUMN",field:c});
    for(let k of Array.from(left.keys()).sort())if(!right.has(k)){missing++;emit({code:"MISSING_ROW",row:k});}
    for(let k of Array.from(right.keys()).sort())if(!left.has(k)){added++;emit({code:"ADDED_ROW",row:k});}
    for(let k of Array.from(left.keys()).sort()){
      if(!right.has(k))continue;
      matched++;
      for(let c of columns){
        let x=left.get(k).get(c),y=right.get(k).get(c);
        if(numeric.includes(c)?decimal(x)!==decimal(y):x!==y){changed.add(k);emit({code:"CHANGED_CELL",row:k,field:c,expected:x,actual:y});}
      }
    }
    const result={schema:"reportrift.browser.csv.v1",status:findingCount?"FAIL":"PASS",source_rows:left.size,candidate_rows:right.size,matched_rows:matched,missing_rows:missing,added_rows:added,changed_rows:changed.size,totals,findings,scope:"Exact CSV row comparison; numeric columns exact decimals. No source authentication, semantic review or contract receipt."};
    if(findingCount>findings.length){result.findings_total=findingCount;result.findings_truncated=true;}
    return result;
  }
  const api={parseCSV,compareCSV,format,decimal};
  if(typeof module!=="undefined"&&module.exports)module.exports=api;
  else global.Rowfox=global.ReportRift=api;
})(typeof globalThis!=="undefined"?globalThis:this);
