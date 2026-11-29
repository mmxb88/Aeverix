"""Positive and negative tests for the bounded offline archive audit."""
import io, json, pathlib, sys, tarfile, tempfile
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
from publication_preflight import audit
archive=pathlib.Path(sys.argv[1]); report=audit(archive); assert not report['public_ready']; print('positive checks:',report['count'])
with tarfile.open(archive,'r:gz') as t: files={m.name:t.extractfile(m).read() for m in t}
with tempfile.TemporaryDirectory() as d:
    def reject(label, mutation):
        items=list(files.items()); mutation(items)
        p=pathlib.Path(d)/'bad.tgz'
        with tarfile.open(p,'w:gz') as t:
            for name,data in items:
                m=tarfile.TarInfo(name);m.size=len(data);t.addfile(m,io.BytesIO(data))
        try: audit(p)
        except ValueError: print('PASS refusal',label);return
        raise AssertionError(label)
    def change(items,name,func):
        i=next(i for i,(n,_) in enumerate(items) if n==name);items[i]=(name,func(items[i][1]))
    reject('unexpected file',lambda a:a.append(('package/professional/private.txt',b'x')))
    reject('path traversal',lambda a:a.append(('package/../private.txt',b'x')))
    reject('duplicate entry',lambda a:a.append(a[0]))
    reject('missing entry',lambda a:a.pop())
    reject('tampered binary',lambda a:change(a,'package/bin/linux-amd64/aevrix-mcp',lambda b:b[:-1]+bytes([b[-1]^1])))
    reject('tampered launcher',lambda a:change(a,'package/launcher.cjs',lambda b:b+b'\n'))
    reject('duplicate JSON key',lambda a:change(a,'package/package.json',lambda b:b.replace(b'{',b'{"name":"wrong",',1)))
    reject('removed private guard',lambda a:change(a,'package/package.json',lambda b:b.replace(b'"private": true',b'"private": false')))
    reject('missing Go notice',lambda a:change(a,'package/GO-NOTICES.txt',lambda b:b'not a notice'))
print('9 negative checks passed')
