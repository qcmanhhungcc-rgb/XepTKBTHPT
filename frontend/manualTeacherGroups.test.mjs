import test from 'node:test';
import assert from 'node:assert/strict';
import {manualTeacherGroups as group} from './src/manualTeacherGroups.mjs';
const teachers=[{id:1,name:'Nguyễn An',subject_id:2,department_id:1},{id:2,name:'Trần Bình',subject_id:1,department_id:1},{id:3,name:'Lê Cường',subject_id:2},{id:4,name:'Đỗ Dũng',subject_id:99}];
const subjects=[{id:1,name:'Toán'},{id:2,name:'Tin học'}], departments=[{id:1,name:'Toán - Tin'}];
test('subject groups are contiguous, complete and missing subject is last',()=>{const g=group(teachers,subjects,departments,'subject');assert.deepEqual(g.map(x=>x.label),['Tin học','Toán','Chưa khai báo môn']);assert.deepEqual(g.flatMap(x=>x.teachers.map(t=>t.id)),[1,3,2,4]);});
test('department grouping retains unassigned teachers',()=>assert.deepEqual(group(teachers,subjects,departments,'department').map(x=>x.teachers.length),[2,2]));
test('flat mode preserves input order',()=>assert.deepEqual(group(teachers,subjects,departments,'flat')[0].teachers,teachers));
test('accent insensitive name and group search',()=>{assert.equal(group(teachers,subjects,departments,'subject','nguyen an')[0].teachers[0].id,1);assert.equal(group(teachers,subjects,departments,'subject','tin hoc')[0].teachers.length,2);assert.deepEqual(group(teachers,subjects,departments,'subject','xyz'),[]);});
