"""Client download control; enabled only with the explicit protected relay."""
from base64 import b64encode
from hashlib import sha256
from .live_artifact_pin import CANDIDATE_SHA256

SCRIPT = (b'''(() => {
  const button = document.getElementById("license-download");
  const status = document.getElementById("delivery-status");
  const downloads = document.getElementById("delivery-files");
  if (!button || !status || !downloads) return;
  let urls = [];
  const clear = () => {
    for (const url of urls) URL.revokeObjectURL(url);
    urls = [];
    downloads.replaceChildren();
  };
  window.addEventListener("pagehide", clear);
  const expected = "''' + CANDIDATE_SHA256.encode("ascii") + b'''";
  button.addEventListener("click", async () => {
    if (button.disabled) return;
    button.disabled = true;
    clear();
    status.textContent = "Verification de votre licence en cours.";
    const options = {credentials: "same-origin", redirect: "error", cache: "no-store"};
    try {
      const licenseReply = await fetch("/v1/live/license", {...options,method:"POST"});
      if (licenseReply.status !== 200 || licenseReply.headers.get("Content-Type") !== "application/json") throw Error();
      const {license} = await licenseReply.json();
      if (typeof license !== "string" || !/^[A-Za-z0-9_-]{1,1900}\\.[A-Za-z0-9_-]{1,100}$/.test(license)) throw Error();
      const archiveReply = await fetch("/v1/live/download",
        {...options,headers:{"X-Aevrix-License":license}});
      const {status: code, headers} = archiveReply;
      if (code !== 200 || headers.get("Content-Type") !== "application/zip" ||
          headers.get("X-Archive-SHA256") !== expected) throw Error();
      if (headers.get("Content-Encoding")) throw Error();
      const length = Number(headers.get("Content-Length"));
      if (!Number.isSafeInteger(length) || length < 1 || length > 131072) throw Error();
      const bytes = await archiveReply.arrayBuffer();
      if (bytes.byteLength !== length) throw Error();
      const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
      if (Array.from(hash, n => n.toString(16).padStart(2,"0")).join("") !== expected) throw Error();
      const save = (data,name) => {
        const url = URL.createObjectURL(data);
        const link = document.createElement("a");
        link.href = url; link.download = name;
        link.textContent = name;
        downloads.append(link, document.createElement("br"));
        urls.push(url);
      };
      save(new Blob([bytes],{type:"application/zip"}),"aevrix-professional.zip");
      save(new Blob([license+"\\n"],{type:"text/plain"}),"aevrix-professional.license");
      status.textContent = "Archive verifiee. Telechargez le logiciel et sa licence ci-dessous.";
    } catch {
      clear();
      status.textContent = "Remise indisponible. Aucun paiement ne sera relance.";
    } finally { button.disabled = false; }
  });
})();''')
HASH = b64encode(sha256(SCRIPT).digest()).decode("ascii")
HTML = (b'<section><h2>Votre licence</h2><button type="button" id="license-download">'
        b'T&eacute;l&eacute;charger mon logiciel et ma licence</button><p id="delivery-status" role="status" '
        b'aria-live="polite"></p><div id="delivery-files"></div></section><script>'+SCRIPT+b'</script>')
