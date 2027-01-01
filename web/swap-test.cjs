// Run with node web/swap-test.cjs. Only the puzzle generator needs the CSV engine.
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const vm = require('node:vm');
const root = join(__dirname, '..', 'docs', 'swap');
const js = readFileSync(join(root,'game.js'),'utf8');
const puzzle = vm.runInNewContext(js.slice(js.indexOf('function puzzle('),js.indexOf('let state='))+'\npuzzle', {Rowfox:require(join(root,'engine.js'))});
for (let level=1;level<=3;level++) {
  for (let i=0;i<1000;i++) {
    const code = level + ((Math.imul(i,2654435761)>>>0)%36**6).toString(36).padStart(6,'0');
    const round = puzzle(code);
    assert.deepEqual(round,puzzle(code));
    assert.equal(round.values.length,4+level);
    assert.equal(new Set(round.values).size,round.values.length);
    assert.deepEqual([...round.values].sort(),[...round.out].sort());
    assert.equal(round.mismatches.length,2);
    for (const n of round.mismatches) assert.notEqual(round.values[n],round.out[n]);
  }
}
console.log('3,000 reproducible swaps passed.');
