import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {readStableFile, verifyMemoryCeiling, decodeHex} from './wasm-evidence.mjs';

test('bounded regular file read rejects oversized and symbolic files',()=>{
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'ap117-'));
  try{
    const good=path.join(dir,'good'),link=path.join(dir,'link');
    fs.writeFileSync(good,Buffer.from([1,2,3,4]));
    fs.symlinkSync(good,link);
    assert.deepEqual(readStableFile(good,4),Buffer.from([1,2,3,4]));
    for(const [name,max] of [[good,3],[good,true],[link,4],[dir,4]])
      assert.throws(()=>readStableFile(name,max));
  }finally{fs.rmSync(dir,{recursive:true,force:true});}
});

test('memory ceiling must reject even one page above the exact boundary',()=>{
  const correct=new WebAssembly.Memory({initial:4,maximum:1024});
  verifyMemoryCeiling(correct,64*1024*1024);
  const tooLarge=new WebAssembly.Memory({initial:4,maximum:1025});
  assert.throws(()=>verifyMemoryCeiling(tooLarge,64*1024*1024));
  const tooSmall=new WebAssembly.Memory({initial:4,maximum:1023});
  assert.throws(()=>verifyMemoryCeiling(tooSmall,64*1024*1024));
});

test('hex decoder rejects truncation and noncanonical input',()=>{
  assert.deepEqual(decodeHex('00ff',2),Buffer.from([0,255]));
  assert.deepEqual(decodeHex('',1),Buffer.alloc(0));
  for(const value of ['0','00z1','00FF','aa bb','a\\n','000000',null])
    assert.throws(()=>decodeHex(value,2));
});
