import {test} from 'node:test';
import assert from 'node:assert/strict';
import {matchesSearch,norm} from './src/search.mjs';
test('Vietnamese accents and uppercase',()=>assert.equal(norm(' ĐẶNG '),'dang'));
test('unordered tokens across fields',()=>assert.ok(matchesSearch('hung nguyen','Nguyễn Văn Hùng','GV01')));
test('short name and code',()=>assert.ok(matchesSearch('gv01 hung','Nguyễn Văn Hùng','Hùng','GV01')));
test('missing token',()=>assert.equal(matchesSearch('hung xyz','Hùng'),false));
test('empty query and null fields',()=>assert.ok(matchesSearch('  ',null,undefined)));
