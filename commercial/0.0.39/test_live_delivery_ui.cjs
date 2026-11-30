const {execFileSync}=require("node:child_process");
const vm=require("node:vm");
const assert=require("node:assert/strict");
const {webcrypto, createHash}=require("node:crypto");
const fixture=JSON.parse(execFileSync("python",["-B","-c",'import base64,json; from pathlib import Path; from build_live_package import build; from server.live_delivery_ui import SCRIPT; print(json.dumps([base64.b64encode(build(Path.cwd())).decode(),SCRIPT.decode()]))'],{encoding:"utf8"}));
const archive=Buffer.from(fixture[0],"base64");
const digest=createHash("sha256").update(archive).digest("hex");
const script=fixture[1];

async function run(corrupt) {
  let click,hide,links=[],requests=[],revoked=[];
  const token="payload.signature";
  const button={disabled:false,addEventListener:(name,cb)=>{assert.equal(name,"click");click=cb;}};
  const status={textContent:""};
  const downloads={replaceChildren:()=>links=[],append:(x)=>links.push(x)};
  const body=new Uint8Array(archive);
  if(corrupt)body[0]^=1;
  const fetch=async (path, options)=>{
    requests.push(path);
    assert.equal(options.credentials,"same-origin");
    assert.equal(options.redirect,"error");
    if(path==="/v1/live/license"){
      assert.equal(options.method,"POST");
      return new Response(JSON.stringify({license:token}),{headers:{"Content-Type":"application/json"}});
    }
    assert.equal(path,"/v1/live/download");
    assert.equal(options.headers["X-Aevrix-License"],token);
    return new Response(body,{headers:{"Content-Type":"application/zip","Content-Length":String(body.length),"X-Archive-SHA256":digest}});
  };
  const controls={"license-download":button,"delivery-status":status,"delivery-files":downloads};
  let urls=0;
  vm.runInNewContext(script,{
    document:{getElementById:x=>controls[x],createElement:()=>({})},
    window:{addEventListener:(name,fn)=>{assert.equal(name,"pagehide");hide=fn;}},
    fetch,crypto:webcrypto,Blob,URL:{createObjectURL:()=>`blob:fixture-${++urls}`,revokeObjectURL:x=>revoked.push(x)}
  });
  const pending=click();
  assert.equal(button.disabled,true);
  await click();
  await pending;
  assert.deepEqual(requests,["/v1/live/license","/v1/live/download"]);
  assert.equal(button.disabled,false);
  if(corrupt) {
    assert.deepEqual(links,[]);
    assert.match(status.textContent,/Remise indisponible/);
  } else {
    assert.deepEqual(links.map(e=>e.download),["aevrix-professional.zip","aevrix-professional.license"]);
    assert.match(status.textContent,/Archive verifiee/);
    hide();
    assert.deepEqual(links,[]);
    assert.equal(revoked.length,2);
  }
}
(async()=>{await run(false);await run(true);console.log("browser logic: verified files only; corruption refused; repeated click suppressed");})().catch(e=>{console.error(e);process.exitCode=1;});
