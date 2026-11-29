#!/usr/bin/env node
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const {spawn} = require('node:child_process');
const target = `${process.platform}-${process.arch}`;
const supported = {'linux-x64':'linux-amd64/aevrix-mcp','win32-x64':'windows-amd64/aevrix-mcp.exe','darwin-arm64':'darwin-arm64/aevrix-mcp'};
function fail(msg){console.error(`AEVRIX: ${msg}`);process.exit(1);}
const rel = supported[target];
if (!rel) fail(`unsupported platform ${target}`);
const args=process.argv.slice(2);
if(args.length>1 || (args.length===1 && args[0]!=='--allow-emit')) fail('unexpected arguments');
const executable=path.join(__dirname,'bin',rel);
try {
 const manifest=JSON.parse(fs.readFileSync(path.join(__dirname,'manifest.json'),'utf8'));
 const digest=crypto.createHash('sha256').update(fs.readFileSync(executable)).digest('hex');
 if (digest!==manifest[rel]) fail('binary integrity mismatch');
} catch (_) {fail('missing or unreadable distribution');}
const child=spawn(executable,args,{stdio:'inherit',shell:false,windowsHide:true});
child.on('error',()=>fail('could not launch native server'));
child.on('exit',(code,signal)=>{process.exitCode=code ?? (signal ? 1 : 0);});
for(const sig of ['SIGINT','SIGTERM']) process.on(sig,()=>{child.kill(sig);});
