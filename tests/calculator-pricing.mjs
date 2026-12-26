import assert from 'node:assert/strict';
import { directions, toByn, validRate } from '../src/site/calculator-pricing.js';
assert.equal(directions.length, 8);
for (const d of directions) {
  assert.ok(d.tariffs.some(p => p.id === '4'));
  assert.equal(new Set(d.tariffs.map(p => p.id)).size,d.tariffs.length);
  for (const p of d.tariffs) assert.ok(toByn(p.usd) > 0);
}
assert.deepEqual(directions[0].tariffs.map(p => toByn(p.usd)),[35,60,215,395,580,795,80,285,525,770]);
assert.deepEqual(directions[6].tariffs.map(p => toByn(p.usd)),[30,98]);
assert.deepEqual(directions[7].tariffs.map(p => toByn(p.usd)),[35,115]);
assert.equal(validRate(NaN),false);
assert.equal(validRate(0),false);
console.log('Calculator pricing OK');
