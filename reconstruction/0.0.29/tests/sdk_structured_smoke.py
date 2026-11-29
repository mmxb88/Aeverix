"""Native SDK integration and malformed report tests (Linux)."""
import json, pathlib, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'sdk/python'))
from aeverix import Client, AevrixError
cli = sys.argv.pop(1)
class StructuredSDK(unittest.TestCase):
    def test_values(self):
        c = Client(cli)
        for engine in ('reference','bytecode','auto'):
            with self.subTest(engine=engine):
                r = c.run_structured('emit 9223372036854775807; emit -9223372036854775807-1; emit false; emit true; emit "é"; emit "\\xff"; emit ints(1,-2); emit ints(); emit "";', engine=engine, allow_emit=True, timeout_ms=1000)
                self.assertEqual(r['values'], [9223372036854775807,-9223372036854775808,False,True,'é',b'\xff',[1,-2],[],''])
                self.assertIs(type(r['values'][0]), int)
                self.assertIs(type(r['values'][2]), bool)
                self.assertGreater(r['steps'], 0)
                self.assertEqual(c.run_values('',engine=engine),[])
                self.assertEqual(c.run_values('emit 42;',engine=engine,allow_emit=True,output_bytes=3),[42])
                self.assertEqual(c.run('emit 42;',engine=engine,allow_emit=True,timeout_ms=1000),b'42\n')
                for code,opts in [('emit 1;',{}),('emit 1; assert false;',{'allow_emit':True}),('emit 1;',{'allow_emit':True,'budget':1}),('emit 42;',{'allow_emit':True,'output_bytes':2}),('emit ints(1);',{'allow_emit':True,'list_elements':0})]:
                    with self.assertRaises(AevrixError): c.run_values(code,engine=engine,**opts)
                for opts in [{'timeout_ms':True},{'timeout_ms':-1},{'timeout_ms':60001}]:
                    with self.assertRaises(ValueError): c.run_values('',engine=engine,**opts)
        with self.assertRaises(ValueError): c.run_values('',engine='isolated-bytecode')
    def test_large_and_no_shared_state(self):
        c = Client(cli)
        for engine in ('reference','bytecode','auto'):
            r=c.run_values('repeat 3000 { emit ""; }',engine=engine,allow_emit=True)
            self.assertEqual(r,['']*3000)
            r[0]='changed'
            self.assertEqual(c.run_values('emit "";',engine=engine,allow_emit=True),[''])
    def test_bad_wire(self):
        valid={'schema':'aevrix.result.v1','status':'ok','steps':2,'values':[{'type':'int','int':'1'}]}
        bad=[b'not JSON', b'\xff', b'{"schema":"aevrix.result.v1","schema":"aevrix.result.v1","status":"ok","steps":0,"values":[]}', b' '* (4*1024*1024+1)]
        for value in [{'type':'int','int':'9223372036854775808'},{'type':'int','int':'-0'},{'type':'int','int':1},{'type':'bool','bool':1},{'type':'string','string':'\ud800'},{'type':'string','string_base64':'/x=='},{'type':'ints','ints':['1','x']},{'type':'other','int':'1'},{'type':'int','int':'1','bool':True}]:
            bad.append(json.dumps(dict(valid,values=[value])).encode())
        bad.extend(json.dumps(dict(valid,**v)).encode() for v in [{'steps':10001},{'steps':True},{'status':'error'},{'schema':'unknown'},{'values':[],'extra':1}])
        with tempfile.TemporaryDirectory() as d:
            script=pathlib.Path(d)/'fake'; data=pathlib.Path(d)/'data'
            script.write_text('#!/bin/sh\ncat "$(dirname "$0")/data"\n');script.chmod(0o700)
            c=Client(script)
            for raw in bad:
                data.write_bytes(raw)
                with self.assertRaises(AevrixError): c.run_values('')
            data.write_bytes(json.dumps(valid).encode()); self.assertEqual(c.run_values(''),[1])
    def test_timeout(self):
        with tempfile.TemporaryDirectory() as d:
            script=pathlib.Path(d)/'slow';script.write_text('#!/bin/sh\nexec /bin/sleep 3\n');script.chmod(0o700)
            with self.assertRaises(AevrixError): Client(script,timeout=0.05).run_values('')
if __name__=='__main__': unittest.main(verbosity=2)
