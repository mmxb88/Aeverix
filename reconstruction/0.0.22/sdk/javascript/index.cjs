'use strict';
const { spawnSync } = require('node:child_process');
const { realpathSync } = require('node:fs');
const ENGINES = ['reference','bytecode','isolated-reference','isolated-bytecode'];
class AevrixError extends Error {}
class Client {
  constructor(executable, {timeoutMs=5000}={}) {
    this.executable=realpathSync(executable);
    if (!Number.isInteger(timeoutMs)||timeoutMs<1||timeoutMs>60000) throw new TypeError('invalid timeout');
    this.timeoutMs=timeoutMs;
  }
  run(code,{engine='bytecode',budget=10000,allowEmit=false,outputBytes=65536,listElements=4096}={}) {
    if(typeof allowEmit!=='boolean') throw new TypeError('allowEmit must be boolean');
    if(!Number.isInteger(outputBytes)||outputBytes<0||outputBytes>65536||!Number.isInteger(listElements)||listElements<0||listElements>4096) throw new TypeError('invalid output or list budget');
    if(typeof code!=='string'||!Number.isInteger(budget)||budget<1||budget>10000||!ENGINES.includes(engine)) throw new TypeError('invalid source, engine or budget');
    const source=Buffer.from(code,'utf8');
    if(source.length>65536||source.toString('utf8')!==code) throw new TypeError('invalid UTF-8 or source length');
    const p=spawnSync(this.executable,['-stdin','-engine',engine,'-budget',String(budget),'-output-bytes',String(outputBytes),'-list-elements',String(listElements),...(allowEmit?['-allow-emit']:[])],{input:source,timeout:this.timeoutMs,maxBuffer:65536,shell:false,windowsHide:true,killSignal:'SIGKILL'});
    if(p.error||p.status!==0||p.stdout.length>outputBytes||p.stderr.length) throw new AevrixError(p.stderr?.subarray(0,1024).toString('utf8')||'native execution failed or timed out');
    return p.stdout;
  }
}
module.exports={Client,AevrixError};
