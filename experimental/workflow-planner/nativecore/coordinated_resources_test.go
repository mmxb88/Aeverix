package core

import "testing"

func TestCoordinatedResourceTargetsBoundaries(t *testing.T) {
	for _, tc := range []struct {
		name string
		s ResourceSample
		workers, cache, active int
		want coordinatedResourceTargets
	}{
		{"unknown",ResourceSample{4,1<<40,false},4,16,0,coordinatedResourceTargets{1,0,false}},
		{"low",ResourceSample{4,16<<20,true},4,16,4,coordinatedResourceTargets{1,0,false}},
		{"invalid cpu",ResourceSample{0,1<<40,true},4,16,0,coordinatedResourceTargets{1,0,false}},
		{"draining",ResourceSample{2,1<<40,true},4,16,4,coordinatedResourceTargets{2,0,false}},
		{"base only",ResourceSample{4,160<<20,true},4,16,4,coordinatedResourceTargets{4,0,false}},
		{"below cache",ResourceSample{4,(192<<20)-1,true},4,16,0,coordinatedResourceTargets{4,0,false}},
		{"small cache",ResourceSample{4,192<<20,true},4,16,0,coordinatedResourceTargets{4,4,false}},
		{"below full cache",ResourceSample{4,(224<<20)-1,true},4,16,0,coordinatedResourceTargets{4,4,false}},
		{"full cache",ResourceSample{4,224<<20,true},4,16,0,coordinatedResourceTargets{4,16,false}},
		{"below scratch",ResourceSample{4,(256<<20)-1,true},4,16,0,coordinatedResourceTargets{4,16,false}},
		{"scratch",ResourceSample{4,256<<20,true},4,16,0,coordinatedResourceTargets{4,16,true}},
		{"cache disabled",ResourceSample{4,192<<20,true},4,0,0,coordinatedResourceTargets{4,0,true}},
		{"small configured cache",ResourceSample{4,224<<20,true},4,2,0,coordinatedResourceTargets{4,2,true}},
		{"host worker cap",ResourceSample{4,128<<20,true},1,16,1,coordinatedResourceTargets{1,16,false}},
		{"single worker no cache",ResourceSample{1,96<<20,true},1,0,1,coordinatedResourceTargets{1,0,true}},
		{"max uint",ResourceSample{100,^uint64(0),true},4,16,0,coordinatedResourceTargets{4,16,true}},
	}{
		got,e:=planCoordinatedResources(tc.s,tc.workers,tc.cache,tc.active)
		if e!=nil||got!=tc.want {t.Fatal(tc.name,got,e,tc.want)}
	}
}

func TestCoordinatedResourceTargetsRejectConfiguration(t *testing.T) {
	for _,c:=range [][3]int{{0,16,0},{5,16,0},{4,-1,0},{4,17,0},{4,16,-1},{4,16,5}} {
		got,e:=planCoordinatedResources(ResourceSample{4,1<<40,true},c[0],c[1],c[2])
		if e==nil||got!=(coordinatedResourceTargets{}){t.Fatal(c,got,e)}
	}
}

func TestCoordinatedResourceTargetsGrid(t *testing.T) {
	// 5 CPU values, 2 evidence states, 4 worker ceilings, 17 cache
	// ceilings, 5 active counts, 65 headroom values: 221000 cases.
	for cpus:=0;cpus<=4;cpus++ {
		for _,known:=range []bool{false,true} {
			for w:=1;w<=MaxSchedulerWorkers;w++ {
				for cache:=0;cache<=MaxCacheEntries;cache++ {
					for active:=0;active<=MaxSchedulerWorkers;active++ {
						for m:=0;m<=64;m++ {
							s:=ResourceSample{cpus,uint64(m)*(8<<20),known}
							p,e:=planCoordinatedResources(s,w,cache,active)
							if e!=nil||p.workers<1||p.workers>w||p.workers>AdaptiveWorkers(s)||p.cacheEntries<0||p.cacheEntries>cache {t.Fatal(s,w,cache,active,p,e)}
							if cpus<1||!known||active>p.workers {
								if p.cacheEntries!=0||p.allowScratch{t.Fatal("optional work under unknown or draining state",s,p)}
								continue
							}
							required:=uint64(p.workers+1)*workerAllowance
							switch {
							case p.cacheEntries>4:
								required+=2*workerAllowance
							case p.cacheEntries>0:
								required+=workerAllowance
							}
							if p.allowScratch{required+=workerAllowance}
							if (p.cacheEntries>0||p.allowScratch)&&required>s.Headroom{t.Fatal("planning allowance oversubscribed",s,p,required)}
						}
					}
				}
			}
		}
	}
}
