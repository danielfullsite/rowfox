// Check the browser engine against the same labeled CSV inputs as Python.
const {compareCSV} = require("./engine.js");
const assert = require("node:assert/strict");
const {execFileSync} = require("node:child_process");
const data = execFileSync(process.env.PYTHON || "python", ["-m", "web.cases"], {encoding:"utf8"});
const counts = {PASS:0, FAIL:0, INVALID:0};
const unique = new Set();
for(const line of data.trim().split("\n")){
  const [n, name, expected, a, b] = JSON.parse(line);
  unique.add(b);
  let actual;
  try { actual = compareCSV(a,b,"id",["amount"]).status; }
  catch(e){
    if(!["Blank or duplicate key.","Numeric cells must be plain decimals."].includes(e.message))throw e;
    actual="INVALID";
  }
  assert.equal(actual,expected,name+" "+n);
  counts[actual]++;
}
assert.equal(unique.size,1100);
assert.deepEqual(counts,{PASS:100,FAIL:700,INVALID:300});
console.log("Python and browser CSV checks",counts);
