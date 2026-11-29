// Trusted local runner for the supplied AEVRIX module, not arbitrary WASM.
// Stage bounded stdin in a regular file to avoid EAGAIN from WASI pipe reads.
import { readFileSync, writeFileSync, mkdtempSync, openSync, closeSync, rmSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { WASI } from 'node:wasi';
const [file, ...args] = process.argv.slice(2);
if (!file) throw new Error('usage: node --no-warnings tests/run_wasi.mjs module.wasm [flags]');
const maxInput = 65537;
// At most 10000 trace events plus escaped output (up to 256 KiB raw).
const trace = args.some(a => ["-trace", "--trace", "-trace=true", "--trace=true"].includes(a));
const maxOutput = trace ? 4 * 1024 * 1024 : 262144;
let size = 0;
const chunks = [];
for await (const chunk of process.stdin) {
  const part = chunk.subarray(0, maxInput-size);
  chunks.push(part); size += part.length;
  if (size === maxInput) break;
}
const dir = mkdtempSync(join(tmpdir(), 'aevrix-wasi-'));
const fds = [];
const fd = (name, flags) => { const n = openSync(join(dir,name), flags, 0o600); fds.push(n); return n; };
try {
  writeFileSync(join(dir,'input'), Buffer.concat(chunks,size), {mode:0o600, flag:'wx'});
  const wasi = new WASI({version:'preview1', args:['aevrix-wasi', ...args], env:{}, preopens:{}, returnOnExit:true,
    stdin:fd('input','r'), stdout:fd('output','wx'), stderr:fd('error','wx')});
  const module = await WebAssembly.compile(readFileSync(file));
  const instance = await WebAssembly.instantiate(module, wasi.getImportObject());
  const code = wasi.start(instance);
  // This runner trusts the supplied AEVRIX module; these checks bound replay,
  // not arbitrary guest disk writes or memory consumption.
  for (const [name, stream] of [['output', process.stdout], ['error', process.stderr]]) {
    const p = join(dir,name);
    if (statSync(p).size > (name === 'output' ? maxOutput : 65536)) throw new Error('guest response exceeds replay cap');
    stream.write(readFileSync(p));
  }
  process.exitCode = code;
} finally {
  for (const n of fds) closeSync(n);
  rmSync(dir,{recursive:true,force:true});
}
