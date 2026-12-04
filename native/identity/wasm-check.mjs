// AP-117: trusted local fixture; no host calls from the WebAssembly module.
import {readStableFile,verifyMemoryCeiling,decodeHex} from './wasm-evidence.mjs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const [oraclePath,sourceSha,...paths]=process.argv.slice(2);
assert.match(sourceSha,/^[0-9a-f]{40}$/);
assert.equal(paths.length,2);
const digest=b=>createHash('sha256').update(b).digest('hex');
const oracleBytes=readStableFile(oraclePath,32*1024*1024);
const oracle=JSON.parse(oracleBytes);
assert.equal(oracle.schema,'AP117-ORACLE-1');
const MAX=1048576, MEMORY=64*1024*1024;
const summary=values=>{
  const sorted=[...values].sort((a,b)=>a-b);
  return {samples:values.length,medianNs:sorted[Math.floor(values.length/2)],
    p95Ns:sorted[Math.ceil(.95*values.length)-1],rawNs:values};
};
const reports=[];
for(const [i,path] of paths.entries()){
  const raw=readStableFile(path,16*1024*1024);
  assert(WebAssembly.validate(raw));
  const module=new WebAssembly.Module(raw);
  assert.deepEqual(WebAssembly.Module.imports(module),[]);
  const {exports:e}=new WebAssembly.Instance(module,{});
  assert.equal(e.apnc_abi_version(),1);
  assert.equal(e.apnc_wasm_capacity(),MAX);
  assert(e.memory.buffer instanceof ArrayBuffer&&e.memory.buffer.byteLength<=MEMORY);
  const a=e.apnc_wasm_input_ptr(),b=e.apnc_wasm_output_ptr();
  assert(Number.isInteger(a)&&Number.isInteger(b)&&a>=0&&b>=0&&Math.abs(a-b)>=MAX);
  assert(Math.max(a,b)+MAX<=e.memory.buffer.byteLength);
  const run=(input,reuse)=>{
    if(input.length>MAX) return null;
    new Uint8Array(e.memory.buffer,a,input.length).set(input);
    const n=e.apnc_wasm_run(input.length,reuse);
    assert(Number.isInteger(n)&&(n===-2||n>=6&&n<=MAX));
    assert(e.memory.buffer.byteLength<=MEMORY&&Math.max(a,b)+MAX<=e.memory.buffer.byteLength);
    return n===-2?null:Buffer.from(new Uint8Array(e.memory.buffer,b,n));
  };
  assert.equal(e.apnc_wasm_run(MAX+1,0),-3);
  assert.equal(e.apnc_wasm_run(0,2),-3);
  let count=0;
  for(const c of oracle.cases){
    // The oracle includes MAGIC + MAX bytes as a deliberately invalid frame.
    const input=decodeHex(c.input,MAX+6);
    const expected=c.output===null?null:decodeHex(c.output,MAX);
    for(const reuse of [0,1]){
      assert.deepEqual(run(input,reuse),expected);
      count++;
    }
  }
  const workloads=[];
  for(const w of oracle.workloads){
    const input=decodeHex(w.input,MAX),expected=decodeHex(w.output,MAX);
    const variants=[];
    for(const reuse of [0,1]){
      for(let j=0;j<3;j++) assert.deepEqual(run(input,reuse),expected);
      const samples=[];
      for(let j=0;j<11;j++){
        const start=process.hrtime.bigint();
        const out=run(input,reuse);
        const ns=Number(process.hrtime.bigint()-start);
        assert.deepEqual(out,expected);
        assert(ns>0);samples.push(ns);
      }
      variants.push({reuse,...summary(samples)});
    }
    workloads.push({requests:w.requests,unique:w.unique,pathPayloadBytes:w.width,variants});
  }
  const peak=e.memory.buffer.byteLength;
  assert(peak<=MEMORY);
  // A separate instance tests the enforced maximum without disturbing timings.
  const test=new WebAssembly.Instance(module,{}).exports.memory;
  verifyMemoryCeiling(test,MEMORY);
  reports.push({build:i===0?'baseline':'simd128-enabled',wasmSha256:digest(raw),
    wasmBytes:raw.length,imports:0,verifiedCases:count,peakLinearMemoryBytes:peak,
    memoryCeilingBytes:MEMORY,workloads,actualSimdInstructionExecutionVerified:false});
}
console.log(JSON.stringify({schema:'AP117-WASM-1',sourceSha,observation:'SYNTHETIC',
  oracleSha256:digest(oracleBytes),runtime:process.version,architecture:process.arch,
  reports,productionEnabled:false,hostSpeedup:null,
  browserCspVerified:false,sharedMemoryVerified:false,
  timingScope:'host input copy + synchronous wasm call + host output copy; oracle check excluded'}));
