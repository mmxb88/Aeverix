import json
from pathlib import Path
import tempfile
import unittest
from benchmark_process import compare, validate, workload


FIXTURE = '''#!/usr/bin/env python3
import json, sys
for line in sys.stdin:
    r=json.loads(line)
    if 'id' not in r: continue
    i=r['id']
    if i==1:
        result={'protocolVersion':'2025-11-25'}
    else:
        n=(i-2)%12+6
        v={k:{'type':'int','int':str(x)} for k,x in [('source',n),('sink',n*7)]}
        d={'records':{k:{'value':x} for k,x in v.items()}} if (i-2)%2 else {'values':v}
        result={'isError':False,'structuredContent':d}
    print(json.dumps({'id':i,'result':result}))
'''


class BenchmarkTest(unittest.TestCase):
    def test_workload(self):
        rows = [json.loads(x) for x in workload(12).splitlines()]
        self.assertEqual(len(rows), 14)
        self.assertEqual(rows[2]['params']['name'], 'aevrix_typedflow')
        self.assertEqual(rows[3]['params']['name'], 'aevrix_recordflow')

    def test_reject_short_output(self):
        with self.assertRaises(ValueError):
            validate(b'', 12)

    def test_pair_and_bad_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/'a', Path(tmp)/'b'
            for p in (a,b):
                p.write_text(FIXTURE)
                p.chmod(0o700)
            r = compare(a,b,12,3)
            self.assertEqual(r['status'], 'ok')
            self.assertEqual(len(r['samples']['after']), 3)
            self.assertGreater(r['summary']['before']['rss_kib']['min'], 0)
            b.write_text(FIXTURE.replace('n*7','n*8'))
            with self.assertRaisesRegex(ValueError,'incorrect task result'):
                compare(a,b,12,3)

    def test_bounds(self):
        with self.assertRaises(ValueError):
            compare('missing','missing',11,3)
        with self.assertRaises(ValueError):
            compare('missing','missing',12,2)


if __name__ == '__main__':
    unittest.main()
