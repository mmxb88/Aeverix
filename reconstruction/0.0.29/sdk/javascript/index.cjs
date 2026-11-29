'use strict';
const { spawnSync } = require('node:child_process');
const { realpathSync } = require('node:fs');
const { TextDecoder } = require('node:util');
const ENGINES = ['reference','bytecode','auto','isolated-reference','isolated-bytecode'];
const MAX_JSON = 4 * 1024 * 1024;
class AevrixError extends Error {}
function int64(s) {
  if (typeof s !== 'string' || s.length>20 || !/^(?:0|-?[1-9][0-9]*)$/.test(s) || /\s/.test(s)) throw new Error('invalid int64');
  const n=BigInt(s);
  if(n<-(1n<<63n)||n>=(1n<<63n)) throw new Error('int64 range');
  return n;
}
function exact(o, keys) {
  return o!==null && typeof o==='object' && !Array.isArray(o) && Object.keys(o).length===keys.length && keys.every(k=>Object.hasOwn(o,k));
}
function decodeReport(raw,budget) {
  try {
    if(raw.length>MAX_JSON) throw new Error('response limit');
    const d=JSON.parse(new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(raw));
    if(!exact(d,['schema','status','steps','values'])||d.schema!=='aevrix.result.v1'||d.status!=='ok'||!Number.isInteger(d.steps)||d.steps<0||d.steps>budget||!Array.isArray(d.values)||d.values.length>d.steps) throw new Error('invalid report');
    const values=d.values.map(v=>{
      if(exact(v,['type','int'])&&v.type==='int') return int64(v.int);
      if(exact(v,['type','bool'])&&v.type==='bool'&&typeof v.bool==='boolean') return v.bool;
      if(exact(v,['type','string'])&&v.type==='string'&&typeof v.string==='string'&&Buffer.from(v.string,'utf8').toString('utf8')===v.string) return v.string;
      if(exact(v,['type','string_base64'])&&v.type==='string'&&typeof v.string_base64==='string') {
        const b=Buffer.from(v.string_base64,'base64');
        if(b.toString('base64')!==v.string_base64) throw new Error('invalid base64');
        return b;
      }
      if(exact(v,['type','ints'])&&v.type==='ints'&&Array.isArray(v.ints)&&v.ints.length<=4096) return v.ints.map(int64);
      throw new Error('invalid value');
    });
    return {steps:d.steps,values};
  } catch(e) { throw new AevrixError('invalid structured native response',{cause:e}); }
}
class Client {
  constructor(executable, {timeoutMs=5000}={}) {
    this.executable=realpathSync(executable);
    if (!Number.isInteger(timeoutMs)||timeoutMs<1||timeoutMs>60000) throw new TypeError('invalid timeout');
    this.timeoutMs=timeoutMs;
  }
  #run(code,{engine='bytecode',budget=10000,allowEmit=false,outputBytes=65536,listElements=4096,timeoutMs=0}={},structured=false) {
    if(typeof allowEmit!=='boolean') throw new TypeError('allowEmit must be boolean');
    if(!Number.isInteger(outputBytes)||outputBytes<0||outputBytes>65536||!Number.isInteger(listElements)||listElements<0||listElements>4096) throw new TypeError('invalid output or list budget');
    if(!Number.isInteger(timeoutMs)||timeoutMs<0||timeoutMs>60000) throw new TypeError('invalid cooperative timeout');
    if(typeof code!=='string'||!Number.isInteger(budget)||budget<1||budget>10000||!ENGINES.includes(engine)) throw new TypeError('invalid source, engine or budget');
    if(structured&&!ENGINES.slice(0,3).includes(engine)) throw new TypeError('structured results require a direct engine');
    const source=Buffer.from(code,'utf8');
    if(source.length>65536||source.toString('utf8')!==code) throw new TypeError('invalid UTF-8 or source length');
    const p=spawnSync(this.executable,['-stdin','-engine',engine,'-budget',String(budget),'-output-bytes',String(outputBytes),'-list-elements',String(listElements),...(timeoutMs?['-timeout-ms',String(timeoutMs)]:[]),...(allowEmit?['-allow-emit']:[]),...(structured?['-json']:[])],{input:source,timeout:this.timeoutMs,maxBuffer:structured?MAX_JSON:65536,shell:false,windowsHide:true,killSignal:'SIGKILL'});
    if(p.error||p.status!==0||p.stdout.length>(structured?MAX_JSON:outputBytes)||p.stderr.length) throw new AevrixError(p.stderr?.subarray(0,1024).toString('utf8')||'native execution failed or timed out');
    return structured?decodeReport(p.stdout,budget):p.stdout;
  }
  run(code,options={}) { return this.#run(code,options); }
  runStructured(code,options={}) { return this.#run(code,options,true); }
  runValues(code,options={}) { return this.runStructured(code,options).values; }
}
module.exports={Client,AevrixError};
