#!/usr/bin/env python3
"""Read-only OpenCL platform probe; no kernel execution."""
import ctypes as c, ctypes.util, json, sys

def probe():
    name=ctypes.util.find_library('OpenCL')
    if not name: return {'status':'loader_missing','platforms':0}
    lib=(c.WinDLL if sys.platform=='win32' else c.CDLL)(name)
    f=lib.clGetPlatformIDs
    f.argtypes=[c.c_uint,c.c_void_p,c.POINTER(c.c_uint)]
    f.restype=c.c_int
    n=c.c_uint(); rc=f(0,None,c.byref(n))
    if rc==-1001 or (rc==0 and n.value==0): return {'status':'no_platform','platforms':0,'code':rc}
    if rc: raise RuntimeError(f'clGetPlatformIDs returned {rc}')
    return {'status':'platform_detected_not_validated','platforms':n.value}
if __name__=='__main__':
    try: print(json.dumps(probe(),sort_keys=True))
    except (OSError,RuntimeError,AttributeError) as e:
        print(json.dumps({'status':'probe_error','error':str(e)})); sys.exit(2)
