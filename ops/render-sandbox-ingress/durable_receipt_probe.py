"""One-shot synthetic receipt proof on the existing Render Sandbox volume."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time

SOURCE_SHA = "d59bdb9e86d64099f7954555f4998e83453b80dcaeb0cf9f47b12475d19df64f"
SERVICE = "srv-dc69lbh5efls73avjf50"
MOUNT = Path("/var/data")

def exercise(mount, source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA:
        raise ValueError("unexpected receipt source")
    symbols = {}
    exec(compile(source, "pinned_sandbox_webhooks.py", "exec"), symbols)
    inbox_cls, rejected = symbols["Inbox"], symbols["Rejected"]
    with tempfile.TemporaryDirectory(dir=mount, prefix="aevrix-receipt-probe-") as name:
        root = Path(name)
        if root.stat().st_mode & 0o077:
            raise ValueError("not a private workspace")
        receipt = root / "synthetic.sqlite"
        inbox = inbox_cls.create(receipt)
        start = int(time.time())
        secret = "whsec_" + secrets.token_hex(24)
        simulated_event = {"object":"event","livemode":False,"id":"evt_SyntheticDiskProbe",
            "type":"checkout.session.completed","data":{"object":{"object":"checkout.session",
            "livemode":False,"id":"cs_test_SyntheticDiskProbe"}}}
        body = json.dumps(simulated_event, indent=2).encode()
        prefix = str(start).encode()
        mac = hmac.new(secret.encode(),prefix+b"." + body,hashlib.sha256).hexdigest()
        signature = f"t={start},v1={mac}"
        if inbox.receive(body,signature,secret,now=start) != "queued":
            raise ValueError("commit not acknowledged")
        if inbox_cls(receipt).receive(body,signature,secret,now=start) != "duplicate":
            raise ValueError("duplicate not recognized")
        try:
            inbox.receive(body+b" ",signature,secret,now=start)
        except rejected:
            pass
        else:
            raise ValueError("changed receipt accepted")
        inspect = ("import sqlite3,sys; from pathlib import Path; "
                   "p=Path(sys.argv[1]); c=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True); "
                   "row=c.execute('SELECT event_id,kind,object_id FROM receipts').fetchall(); "
                   "assert row==[('evt_SyntheticDiskProbe','checkout.session.completed','cs_test_SyntheticDiskProbe')]; "
                   "assert c.execute('PRAGMA integrity_check').fetchone()==('ok',)")
        subprocess.run([sys.executable,"-I","-B","-c",inspect,str(receipt)],
                       check=True,timeout=5,capture_output=True)
        raw = receipt.read_bytes()
        if any(x in raw for x in (body,secret.encode(),signature.encode())) or receipt.stat().st_mode & 0o077:
            raise ValueError("unexpected receipt retention or permissions")
        return dict(status="ok",mode="synthetic",queued=1,duplicates=1,rows=1,
                    changed_receipt_refused=True,independent_process_verified=True,
                    raw_retained=False,stripe_calls=0,webhook_armed=False)

def main(source):
    os.umask(0o077)
    mount_proven=any(len(f:=line.split())>5 and f[4]==str(MOUNT)
                     for line in Path("/proc/self/mountinfo").read_text().splitlines())
    if (os.environ.get("RENDER")!="true" or os.environ.get("RENDER_SERVICE_TYPE")!="pserv"
            or os.environ.get("RENDER_SERVICE_ID")!=SERVICE or not mount_proven
            or not stat.S_ISDIR(MOUNT.lstat().st_mode)):
        raise ValueError("private Render Sandbox mount required")
    proof=exercise(MOUNT,source)
    proof["persistent_mount_verified"]=True
    print("AEVRIX_DURABLE_RECEIPT "+json.dumps(proof,sort_keys=True),flush=True)
