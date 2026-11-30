#!/usr/bin/python3
import pathlib,resource,subprocess,sys
assert sys.argv[1:4]==["-f","%M %U %S","-o"]
p=subprocess.run(sys.argv[5:],check=False)
u=resource.getrusage(resource.RUSAGE_CHILDREN)
pathlib.Path(sys.argv[4]).write_text(f"{u.ru_maxrss} {u.ru_utime:.9f} {u.ru_stime:.9f}\n")
raise SystemExit(p.returncode)