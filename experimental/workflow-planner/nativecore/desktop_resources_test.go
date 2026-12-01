package core

import "testing"

func TestDesktopResourceSampleValidation(t *testing.T){
 for _,tc:=range []struct{cpu int;available,ceiling uint64;trusted bool;want ResourceSample}{
 {8,128<<20,1<<30,true,ResourceSample{4,128<<20,true}},
 {2,0,1<<30,true,ResourceSample{2,0,true}},
 {0,1,2,true,ResourceSample{CPUs:1}},
 {2,3,2,true,ResourceSample{CPUs:1}},
 {2,0,0,true,ResourceSample{CPUs:1}},
 {4,1<<30,1<<30,false,ResourceSample{CPUs:1}},
 }{
 if got:=desktopResourceSample(tc.cpu,tc.available,tc.ceiling,tc.trusted);got!=tc.want{t.Fatal(tc,got)}
 }
}

func TestDesktopFreePageBytes(t *testing.T){
 for _,tc:=range []struct{page,free,total uint32;bytes uint64;ok bool}{
 {4096,100,1000,409600,true},{16384,100,1000,1638400,true},
 {65536,^uint32(0),^uint32(0),uint64(65536)*uint64(^uint32(0)),true},
 {4096,0,1000,0,true},{0,1,2,0,false},{8193,1,2,0,false},{131072,1,2,0,false},{4096,3,2,0,false},{4096,0,0,0,false},
 }{
 if b,ok:=desktopFreePageBytes(tc.page,tc.free,tc.total);b!=tc.bytes||ok!=tc.ok{t.Fatal(tc,b,ok)}
 }
}

func TestDesktopResourceConstrainedPlanning(t *testing.T){
 s:=ResourceSample{4,512<<20,true}
 for _,tc:=range []struct{limit uint64;known bool;workers,cache int;scratch bool}{
 {0,false,1,0,false},{0,true,1,0,false},{64<<20,true,1,0,false},
 {192<<20,true,4,4,false},{224<<20,true,4,16,false},{256<<20,true,4,16,true},
 {1<<30,true,4,16,true},
 }{
 z:=desktopConstrainedSample(s,tc.limit,tc.known)
 p,e:=planCoordinatedResources(z,4,16,0)
 if e!=nil||p!=(coordinatedResourceTargets{tc.workers,tc.cache,tc.scratch}){t.Fatal(tc,z,p,e)}
 }
 if z:=desktopConstrainedSample(ResourceSample{CPUs:1},1<<30,true);z!=(ResourceSample{CPUs:1}){t.Fatal(z)}
}

func TestDesktopResourceProbeContract(t *testing.T){
 s:=probeDesktopResources()
 if s.CPUs<1||s.CPUs>MaxSchedulerWorkers||!s.MemoryKnown&&s!=(ResourceSample{CPUs:1}){t.Fatal(s)}
 // Native availability is not asserted on restricted systems.
 // A successful probe still needs an independently known host ceiling.
 if got:=desktopConstrainedSample(s,0,false);got!=(ResourceSample{CPUs:1}){t.Fatal(got)}
}
