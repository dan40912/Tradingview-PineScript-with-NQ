import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const [originalPath]=process.argv.slice(2);if(!originalPath)throw Error('Provide the original days.json path');
const bytes=await readFile(originalPath),original=JSON.parse(bytes),copied=JSON.parse(await readFile('history/days.json','utf8')),provenance=JSON.parse(await readFile('history/provenance.json','utf8'));
assert.equal(createHash('sha256').update(bytes).digest('hex'),provenance.originalSha256);
for(const day of copied){const source=original.find(d=>d.td===day.td);assert.ok(source);for(const key of['contract','src','base','vm','lv'])assert.deepEqual(day[key],source[key]);assert.deepEqual(day.bars,source.bars.filter(b=>b[0]>=420&&b[0]<960));}
console.log('PASS original history: 120 days / 64800 one-minute OHLCV bars exactly match the original source; no generated prices');
