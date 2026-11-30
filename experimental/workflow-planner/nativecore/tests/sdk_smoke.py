import pathlib, sys, unittest, subprocess, tempfile
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'sdk/python'))
from aeverix import Client,AevrixError
cli=sys.argv.pop(1)
class SDK(unittest.TestCase):
    def test_parity(self):
        c=Client(cli)
        for engine in ('reference','bytecode','auto','isolated-reference','isolated-bytecode'):
            for code,out in [('emit 6*7;',b'42\n'),('emit "\\xff";',b'\xff\n'),('emit "é";',b'\xc3\xa9\n'),('fn f(n:int)->int { if n <= 1 { return 1; } return n*f(n-1); } emit f(6);',b'720\n'),('let a=1;',b''),('emit ints(1,2);',b'[1, 2]\n')]:
                with self.subTest(engine=engine,code=code): self.assertEqual(c.run(code,allow_emit=True,engine=engine),out)
            for code,budget in [('emit 1/0;',100),('emit 1;',1),('emit 9223372036854775807+1;',100),('emit readFile("x");',100),('emit at(ints(),0);',100)]:
                with self.subTest(engine=engine,code=code),self.assertRaises(AevrixError): c.run(code,allow_emit=True,engine=engine,budget=budget)
    def test_limits(self):
        c=Client(cli)
        for engine in ('reference','bytecode','auto','isolated-reference','isolated-bytecode'):
            self.assertEqual(c.run('emit 42;',engine=engine,allow_emit=True,output_bytes=3,list_elements=0),b'42\n')
            with self.assertRaisesRegex(AevrixError,'output limit'): c.run('emit 42;',engine=engine,allow_emit=True,output_bytes=2)
            with self.assertRaisesRegex(AevrixError,'list element budget exhausted'): c.run('let x=ints(1);',engine=engine,list_elements=0)
        for opts in ({'output_bytes':65537},{'list_elements':4097},{'output_bytes':False}):
            with self.assertRaises(ValueError): c.run('let x=1;',**opts)
    def test_input(self):
        c=Client(cli)
        for code,opts in [('x'*65537,{}),('é'*32769,{}),('emit 1;',{'budget':True}),('emit 1;',{'budget':0}),('emit 1;',{'budget':10001}),('emit 1;',{'engine':'bad'}),(None,{})]:
            with self.subTest(opts=opts),self.assertRaises(ValueError): c.run(code,**opts)
    def test_timeout(self):
        with tempfile.TemporaryDirectory() as d:
            slow=pathlib.Path(d)/'slow';slow.write_text('#!/bin/sh\nexec /bin/sleep 3\n');slow.chmod(0o700)
            with self.assertRaises(AevrixError): Client(slow,timeout=0.05).run('emit 1;')
    def test_cli(self):
        for args,data in [(['-stdin','extra'],b'emit 1;'),(['-stdin'],b'x'*65537)]:
            p=subprocess.run([cli,*args],input=data,capture_output=True,timeout=5)
            self.assertNotEqual(p.returncode,0);self.assertEqual(p.stdout,b'')
if __name__=='__main__':unittest.main(verbosity=2)
