package core

import (
	"errors"
	"path/filepath"
	"strings"
	"testing"
)

func TestCloudMembershipConsistency(t *testing.T) {
	for _, tc := range []struct {
		name, before, after string
		failBefore, failAfter bool
		want ResourceSample
		reads int
	}{
		{"stable", "0::/team", "0::/team", false,false,ResourceSample{2,256<<20,true},2},
		{"migration", "0::/team", "0::/other", false,false,ResourceSample{CPUs:1},2},
		{"hybrid-change", "2:cpu:/old\n0::/team", "2:cpu:/new\n0::/team",false,false,ResourceSample{CPUs:1},2},
		{"unreadable-after", "0::/team","",false,true,ResourceSample{CPUs:1},2},
		{"empty-after", "0::/team","",false,false,ResourceSample{CPUs:1},2},
		{"duplicate-after","0::/team","0::/team\n0::/team",false,false,ResourceSample{CPUs:1},2},
		{"unreadable-before","","",true,false,ResourceSample{CPUs:1},1},
		{"invalid-before","0::relative","",false,false,ResourceSample{CPUs:1},1},
		{"oversize-before","0::/"+strings.Repeat("x",8192),"",false,false,ResourceSample{CPUs:1},1},
	}{
		t.Run(tc.name,func(t *testing.T){
			root := "/mock"
			leaf := filepath.Join(root,"team")
			m := map[string]string{}
			for _, d := range []string{root,leaf}{
				m[filepath.Join(d,"cpu.max")]="max 100000"
				m[filepath.Join(d,"memory.current")]="0"
				m[filepath.Join(d,"memory.max")]="268435456"
				m[filepath.Join(d,"memory.high")]="max"
			}
			m[filepath.Join(leaf,"cpuset.cpus.effective")]="0-1"
			reads, metrics := 0,0
			read := func(p string)(string,error){
				if p==cloudMembershipPath{
					reads++
					if reads==1{
						if tc.failBefore{return "",errors.New("before")}
						return tc.before,nil
					}
					if reads!=2{t.Fatal("unexpected retry")}
					if tc.failAfter{return "",errors.New("after")}
					return tc.after,nil
				}
				metrics++
				if reads!=1{t.Fatal("metric outside membership observations")}
				if v,ok:=m[p];ok{return v,nil}
				return "",errors.New("missing")
			}
			got:=readStableCloudResources(root,4,read)
			if got!=tc.want||reads!=tc.reads{t.Fatal(got,reads,tc.want,tc.reads)}
			if tc.reads==1&&metrics!=0{t.Fatal("invalid initial membership read metrics")}
			if tc.reads==2&&metrics!=18{t.Fatal("unexpected metrics count",metrics)}
			if tc.want==(ResourceSample{CPUs:1})&&AdaptiveWorkers(got)!=1{t.Fatal("unsafe dispatch")}
		})
	}
}
