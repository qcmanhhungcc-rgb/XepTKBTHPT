import test from 'node:test';
import assert from 'node:assert/strict';
import {manualTeacherGroups as group} from './src/manualTeacherGroups.mjs';
import {createDraftGuard} from './src/draftGuard.mjs';

test('teacher search retains distinct IDs for duplicate short names across grouping modes',()=>{
  const teachers=[{id:1,name:'Nguyễn Văn Hùng',short_name:'Hùng',subject_id:1,department_id:1},{id:2,name:'Trần Văn Hùng',short_name:'Hùng',subject_id:2,department_id:1}];
  const subjects=[{id:1,name:'Tin học'},{id:2,name:'Toán'}];
  for(const mode of ['subject','department','flat']) {
    const ids=group(teachers,subjects,[{id:1,name:'Toán - Tin'}],mode,'hung').flatMap(g=>g.teachers.map(t=>t.id));
    assert.deepEqual(ids.sort(),[1,2]);
  }
  assert.deepEqual(group(teachers,subjects,[],'subject','hung tin hoc').flatMap(g=>g.teachers.map(t=>t.id)),[1]);
});
test('saving one matrix cannot bypass another dirty or busy matrix',()=>{
  let prompts=0;
  const guard=createDraftGuard(()=>{prompts++;return false;});
  guard.set('plan',true,false);guard.set('assignment',true,true);
  guard.set('plan',false,false);
  assert.equal(guard.allow(),false);assert.equal(prompts,0);
  guard.set('assignment',true,false);
  assert.equal(guard.allow(),false);assert.equal(prompts,1);
  guard.remove('assignment');assert.equal(guard.allow(),true);
});
