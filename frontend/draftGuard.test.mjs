import test from 'node:test';
import assert from 'node:assert/strict';
import {createDraftGuard} from './src/draftGuard.mjs';
test('clean navigation does not prompt',()=>{const g=createDraftGuard(()=>{throw Error('unexpected prompt')});assert.equal(g.allow(),true);assert.equal(g.pending(),false)});
test('declining discard preserves draft',()=>{const g=createDraftGuard(()=>false);g.set(Symbol(),true,false);assert.equal(g.allow(),false);assert.equal(g.pending(),true)});
test('accepting discard permits navigation without clearing mounted draft',()=>{const g=createDraftGuard(()=>true);g.set(Symbol(),true,false);assert.equal(g.allow(),true);assert.equal(g.pending(),true)});
test('busy blocks even when clean',()=>{const g=createDraftGuard(()=>{throw Error('unexpected prompt')});g.set(Symbol(),false,true);assert.equal(g.allow(),false);assert.equal(g.pending(),true)});
test('saving or unmounting clears only own entry',()=>{const g=createDraftGuard(()=>false),a=Symbol(),b=Symbol();g.set(a,true,false);g.set(b,true,false);g.set(a,false,false);assert.equal(g.pending(),true);g.remove(b);assert.equal(g.allow(),true)});
