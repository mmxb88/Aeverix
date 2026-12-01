//go:build darwin

package core

import (
 "runtime"
 "syscall"
)

// Native sysctl reads only. Kernel keys can be unavailable or denied;
// fail closed rather than launch a shell or assume installed RAM is free.
// Free pages are conservative host evidence, not a per-process limit.
func probeDesktopResources()ResourceSample{
 fallback:=ResourceSample{CPUs:1}
 cpu,e:=syscall.SysctlUint32("hw.logicalcpu")
 if e!=nil||cpu==0{return fallback}
 page,e:=syscall.SysctlUint32("hw.pagesize")
 if e!=nil{return fallback}
 total,e:=syscall.SysctlUint32("vm.pages")
 if e!=nil{return fallback}
 free,e:=syscall.SysctlUint32("vm.page_free_count")
 if e!=nil{return fallback}
 available,ok:=desktopFreePageBytes(page,free,total)
 if !ok{return fallback}
 return desktopResourceSample(min(runtime.GOMAXPROCS(0),int(min(cpu,uint32(MaxSchedulerWorkers)))),available,uint64(page)*uint64(total),true)
}
