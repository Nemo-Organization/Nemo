import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import ts from 'typescript';
const source = fs.readFileSync('src/features/transfer/components/new-transfer/assessment-state.ts', 'utf8');
const subject = {};
vm.runInNewContext(ts.transpile(source, { module: ts.ModuleKind.CommonJS }), { exports: subject });
const original = { id: 'a', status: 'READY', assessment: { id: 'old', decision: 'WARN' } };
const replacement = { ...original, assessment: { id: 'new', decision: 'WARN' } };
const changedStatus = { ...original, status: 'SUCCEEDED' };
const different = { ...original, id: 'b' };
assert.equal(subject.requiresAcknowledgement(original), true);
assert.equal(subject.requiresAcknowledgement({ ...original, status: 'DRAFT' }), true);
assert.equal(subject.requiresAcknowledgement({ ...original, status: 'RISK_HELD' }), false);
assert.equal(subject.replaceIfCurrent(original, original, replacement, true), replacement);
for (const latest of [changedStatus, different, null]) {
  assert.equal(subject.replaceIfCurrent(latest, original, replacement, true), latest);
}
assert.equal(subject.replaceIfCurrent(original, original, replacement, false), original);
console.log('Assessment state regressions passed');
