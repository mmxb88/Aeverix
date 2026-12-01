package core

// A desktop observation is advisory host telemetry, not an enforceable
// process limit. Opt-in must be supplied by trusted host code which knows
// its own restrictions. Keep SystemResources and existing defaults unchanged.
func desktopResourceSample(cpus int, available, ceiling uint64, trusted bool) ResourceSample {
 if !trusted || cpus<1 || ceiling==0 || available>ceiling {
  return ResourceSample{CPUs:1}
 }
 return ResourceSample{CPUs:min(cpus,MaxSchedulerWorkers),Headroom:available,MemoryKnown:true}
}

// Page counts are uint32 from Darwin sysctl. Validate the reported page
// size and count before multiplication. Free pages only: do not count
// reclaimable, compressed, swap or speculative memory as guaranteed.
func desktopFreePageBytes(pageSize,free,total uint32)(uint64,bool){
 if pageSize<4096||pageSize>65536||pageSize&(pageSize-1)!=0||total==0||free>total{return 0,false}
 return uint64(pageSize)*uint64(free),true
}

// Host ceiling must be independently supplied as remaining allocation
// headroom, never inferred from total installed memory. A known zero means
// no optional resources. Unknown ceilings fail closed.
func desktopConstrainedSample(s ResourceSample,headroom uint64,known bool)ResourceSample{
 if !known||!s.MemoryKnown||s.CPUs<1{return ResourceSample{CPUs:1}}
 s.Headroom=min(s.Headroom,headroom)
 return s
}
