"""Offline checks plus HTTP loopback smoke; no public network access."""
from pathlib import Path
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from functools import partial
from urllib.request import build_opener, ProxyHandler
import json
import re

root = Path(__file__).resolve().parents[1] / 'website'
class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags=[]; self.ids=[]; self.links=[]; self.configs=[]; self.code=None
    def handle_starttag(self, tag, attrs):
        a=dict(attrs); self.tags.append((tag,a))
        if 'id' in a: self.ids.append(a['id'])
        if tag=='a': self.links.append(a.get('href',''))
        if tag=='code': self.code=''
    def handle_data(self,data):
        if self.code is not None:self.code+=data
    def handle_endtag(self,tag):
        if tag=='code' and self.code is not None:
            self.configs.append(self.code);self.code=None
html=(root/'index.html').read_text(); css=(root/'style.css').read_text()
p=Page();p.feed(html);p.close()
checks=0
def check(ok,name):
    global checks
    assert ok,name
    checks+=1;print('PASS:',name)
check({x.name for x in root.iterdir()}=={'index.html','style.css'},'public allowlist')
check(not re.search(r'(?:sk|rk)_(?:test|live)_|whsec_',html+css),'no credential prefixes')
check(not any(t in {'script','form','iframe','object','embed'} for t,a in p.tags),'no active content or checkout')
check(not any(k.startswith('on') for t,a in p.tags for k in a),'no inline events')
check(not re.search(r'url\s*\(|@import',css,re.I),'no external CSS dependencies')
check(len(p.ids)==len(set(p.ids)),'unique IDs')
check(all(x[1:] in p.ids for x in p.links if x.startswith('#')),'valid anchors')
check(set(x for x in p.links if not x.startswith('#'))=={'https://registry.modelcontextprotocol.io/v0.1/servers/io.github.mmxb88%2Faeverix/versions/0.0.29','https://www.npmjs.com/package/aeverix-mcp/v/0.0.29'},'exact external link allowlist')
check(any(t=='link' and a.get('href')=='style.css' for t,a in p.tags),'local stylesheet')
check(any(t=='meta' and a.get('name')=='viewport' for t,a in p.tags),'mobile viewport')
check(sum(t=='h1' for t,a in p.tags)==1,'single main heading')
check(any(t=='html' and a.get('lang')=='en' for t,a in p.tags),'language declared')
check(any(t=='meta' and a.get('http-equiv')=='Content-Security-Policy' and "default-src 'none'" in a.get('content','') for t,a in p.tags),'restrictive CSP')
check('npm install --ignore-scripts --save-exact aeverix-mcp@0.0.29' in p.configs,'pinned install')
c=[json.loads(x) for x in p.configs if x.startswith('{')]
check(c[0]['mcpServers']['aevrix']['command']=='node','Claude configuration JSON')
check(c[1]['servers']['aevrix']['type']=='stdio','VS Code configuration JSON')
check('not bundled in the MCP package' in html and 'Private commercial preview' in html,'private/public separation')
check('Output is denied by default' in html and '--allow-emit' in html and 'Tool requests cannot grant this permission' in html,'host grant documented')
check('npm latest may still point to 0.0.9' in html,'pinned release versus latest')
check('Sandbox price only' in html and 'No checkout' in html,'sandbox pricing notice')
check('not a complete security sandbox' in html,'security scope')
check('@media(max-width:540px)' in css and 'prefers-reduced-motion' in css,'responsive and motion rules present')
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
with ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(root))) as server:
    thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        opener=build_opener(ProxyHandler({}))
        for path,kind in [('index.html','text/html'),('style.css','text/css')]:
            with opener.open(f'http://127.0.0.1:{server.server_port}/{path}',timeout=3) as r:
                check(r.status==200 and r.headers.get_content_type()==kind,'HTTP '+path+' status and MIME')
                check(r.read()==(root/path).read_bytes(),'HTTP '+path+' exact bytes')
    finally:server.shutdown();thread.join()
print(f'{checks} checks passed. No browser-layout or public HTTP claim.')
