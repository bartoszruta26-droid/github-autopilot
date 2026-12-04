// AP-117 local Node evidence helpers; no external effects beyond bounded reads.
import fs from 'node:fs';
import assert from 'node:assert/strict';

export function readStableFile(path, maxBytes) {
  assert(Number.isSafeInteger(maxBytes)&&maxBytes>0&&maxBytes<=32*1024*1024);
  const {O_RDONLY,O_NOFOLLOW,O_NONBLOCK}=fs.constants;
  assert(Number.isInteger(O_NOFOLLOW)&&Number.isInteger(O_NONBLOCK),'Required descriptor flags unavailable');
  const fd=fs.openSync(path,O_RDONLY|O_NOFOLLOW|O_NONBLOCK);
  const fields=['dev','ino','mode','size','mtimeNs','ctimeNs'];
  const same=(a,b)=>fields.every(k=>a[k]===b[k]);
  try {
    const before=fs.fstatSync(fd,{bigint:true});
    assert(before.isFile()&&before.size>0n&&before.size<=BigInt(maxBytes),'Bounded regular file required');
    const data=Buffer.alloc(Number(before.size));
    let offset=0;
    while(offset<data.length){
      const count=fs.readSync(fd,data,offset,data.length-offset,null);
      assert(count>0,'File truncated during read');
      offset+=count;
    }
    assert.equal(fs.readSync(fd,Buffer.alloc(1),0,1,null),0,'File grew during read');
    assert(same(before,fs.fstatSync(fd,{bigint:true}))&&same(before,fs.lstatSync(path,{bigint:true})),
      'File changed during read');
    return data;
  } finally { fs.closeSync(fd); }
}

export function verifyMemoryCeiling(memory, ceiling) {
  const page=65536;
  assert(memory instanceof WebAssembly.Memory&&memory.buffer instanceof ArrayBuffer);
  assert(Number.isSafeInteger(ceiling)&&ceiling>0&&ceiling%page===0&&ceiling<=64*1024*1024);
  const current=memory.buffer.byteLength;
  assert(current<=ceiling&&current%page===0);
  const remaining=(ceiling-current)/page;
  // Testing a fixed grow(1024) is insufficient when the initial memory is nonzero.
  assert.throws(()=>memory.grow(remaining+1),RangeError);
  if(remaining) memory.grow(remaining);
  assert.equal(memory.buffer.byteLength,ceiling);
  assert.throws(()=>memory.grow(1),RangeError);
}

export function decodeHex(value,maxBytes){
  assert(Number.isSafeInteger(maxBytes)&&maxBytes>=0&&maxBytes<=2*1024*1024);
  assert(typeof value==='string'&&value.length<=2*maxBytes&&value.length%2===0&&/^[0-9a-f]*$/.test(value));
  return Buffer.from(value,'hex');
}
