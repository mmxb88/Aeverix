// Official legacy v1 SDK smoke test. Run only after installing SDK and candidate in a disposable directory.
// Syntax checked locally; SDK integration not yet executed.
import assert from 'node:assert/strict';
import path from 'node:path';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StdioClientTransport } from '@modelcontextprotocol/sdk/client/stdio.js';
const launcher=path.resolve(process.argv[2] || 'node_modules/aeverix-mcp/launcher.cjs');
const client=new Client({name:'aeverix-sdk-smoke',version:'1.0.0'});
const transport=new StdioClientTransport({command:process.execPath,args:[launcher]});
try {
  await client.connect(transport);
  assert.equal(client.getServerVersion()?.version,'0.0.9');
  const list=await client.listTools();
  assert.ok(list.tools.some(t=>t.name==='aevrix_run'));
  for (const engine of ['reference','bytecode']) {
    const r=await client.callTool({name:'aevrix_run',arguments:{code:'emit 6*7;',engine}});
    assert.equal(r.isError,false);
    assert.equal(r.content[0].type,'text');
    assert.equal(r.content[0].text,'42\n');
  }
  const bad=await client.callTool({name:'aevrix_run',arguments:{code:'emit 1/0;'}});
  assert.equal(bad.isError,true);
  console.log('PASS official legacy SDK handshake, tool discovery, two engines, program failure');
} finally { await client.close(); }
