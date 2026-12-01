//go:build windows

package core

import (
 "math/bits"
 "runtime"
 "syscall"
 "unsafe"
)

type desktopWindowsMemoryStatus struct {
 length,load uint32
 totalPhys,availPhys,totalCommit,availCommit,totalVirtual,availVirtual,extended uint64
}

var desktopKernel32=syscall.NewLazyDLL("kernel32.dll")
var desktopMemoryProc=desktopKernel32.NewProc("GlobalMemoryStatusEx")
var desktopJobProc=desktopKernel32.NewProc("IsProcessInJob")
var desktopAffinityProc=desktopKernel32.NewProc("GetProcessAffinityMask")

// Read-only probe. A process in any Job Object is conservatively unknown;
// nested quotas and other restrictions are not inferred. The all-ones
// current-process pseudo-handle requires no resource acquisition/close.
func probeDesktopResources()ResourceSample{
 fallback:=ResourceSample{CPUs:1}
 if desktopMemoryProc.Find()!=nil||desktopJobProc.Find()!=nil||desktopAffinityProc.Find()!=nil{return fallback}
 process:=^uintptr(0)
 var inJob uint32
 ok,_,_:=desktopJobProc.Call(process,0,uintptr(unsafe.Pointer(&inJob)))
 if ok==0||inJob!=0{return fallback}
 var procMask,systemMask uintptr
 ok,_,_=desktopAffinityProc.Call(process,uintptr(unsafe.Pointer(&procMask)),uintptr(unsafe.Pointer(&systemMask)))
 if ok==0||procMask==0||systemMask==0||procMask & ^systemMask !=0{return fallback}
 var status desktopWindowsMemoryStatus
 status.length=uint32(unsafe.Sizeof(status))
 if status.length!=64{return fallback}
 ok,_,_=desktopMemoryProc.Call(uintptr(unsafe.Pointer(&status)))
 if ok==0||status.totalPhys==0||status.totalCommit==0||status.totalVirtual==0||status.availPhys>status.totalPhys||status.availCommit>status.totalCommit||status.availVirtual>status.totalVirtual||status.load>100{return fallback}
 // Physical availability, commit headroom and virtual address headroom
 // are separate constraints. Use their minimum, not their sum.
 cpu:=min(runtime.GOMAXPROCS(0),bits.OnesCount64(uint64(procMask)))
 return desktopResourceSample(cpu,min(status.availPhys,status.availCommit,status.availVirtual),status.totalPhys,true)
}
