package core

import (
	"errors"
	"path/filepath"
	"testing"
)

func TestCloudQuotaConfirmation(t *testing.T) {
	for _, tc := range []struct {
		name, path, first, second string
		missingSecond bool
		want ResourceSample
		passes int
	}{
		{"stable", "", "", "", false, ResourceSample{4,256<<20,true},2},
		{"quota-shrink", "cpu.max","max 100000","150000 100000",false,ResourceSample{1,256<<20,true},2},
		{"quota-grow", "cpu.max","200000 100000","max 100000",false,ResourceSample{2,256<<20,true},2},
		{"memory-shrink","memory.max","268435456","67108864",false,ResourceSample{4,64<<20,true},2},
		{"memory-grow","memory.max","134217728","268435456",false,ResourceSample{4,128<<20,true},2},
		{"usage-rise","memory.current","0","268435456",false,ResourceSample{4,0,true},2},
		{"usage-fall","memory.current","134217728","0",false,ResourceSample{4,128<<20,true},2},
		{"high-shrink","memory.high","max","100663296",false,ResourceSample{4,96<<20,true},2},
		{"cpuset-shrink","leaf/cpuset.cpus.effective","0-3","0",false,ResourceSample{1,256<<20,true},2},
		{"missing-quota","cpu.max","max 100000","",true,ResourceSample{CPUs:1},2},
		{"bad-memory","memory.current","0","invalid",false,ResourceSample{CPUs:1},2},
		{"pressure","memory.current","234881024","0",false,ResourceSample{4,32<<20,true},1},
		{"zero-headroom","memory.current","268435456","0",false,ResourceSample{4,0,true},1},
		{"missing-cpuset","leaf/cpuset.cpus.effective","0-3","",true,ResourceSample{1,256<<20,true},2},
	}{
		t.Run(tc.name,func(t *testing.T){
			root, rel := "/mock","/team"
			leaf := filepath.Join(root,rel)
			m := map[string]string{}
			for _,d:=range []string{root,leaf}{
				m[filepath.Join(d,"cpu.max")]="max 100000"
				m[filepath.Join(d,"memory.current")]="0"
				m[filepath.Join(d,"memory.max")]="268435456"
				m[filepath.Join(d,"memory.high")]="max"
			}
			m[filepath.Join(leaf,"cpuset.cpus.effective")]="0-3"
			key:=filepath.Join(root,tc.path)
			if tc.path=="leaf/cpuset.cpus.effective"{key=filepath.Join(leaf,"cpuset.cpus.effective")}
			passes:=0
			read:=func(p string)(string,error){
				if p==filepath.Join(leaf,"cpu.max"){passes++}
				if passes>2{t.Fatal("unexpected retry")}
				if tc.path!=""&&p==key{
					if passes==1{return tc.first,nil}
					if tc.missingSecond{return "",errors.New("missing")}
					return tc.second,nil
				}
				if v,ok:=m[p];ok{return v,nil}
				return "",errors.New("missing")
			}
			got:=readConfirmedCloudQuotaResources(root,rel,4,read)
			if got!=tc.want||passes!=tc.passes{t.Fatal(got,passes,tc.want,tc.passes)}
		})
	}
}

func TestCloudQuotaConfirmationUnknown(t *testing.T) {
	reads:=0
	s:=readConfirmedCloudQuotaResources("/mock","/team",4,func(string)(string,error){
		reads++
		return "",errors.New("unavailable")
	})
	if s!=(ResourceSample{CPUs:1})||reads!=1{t.Fatal(s,reads)}
}
