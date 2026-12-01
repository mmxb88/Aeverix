package core

import (
	"errors"
	"path/filepath"
	"strings"
	"testing"
)

func TestCloudCPUSetCount(t *testing.T) {
	for _, tc := range []struct {
		raw string
		want int
		ok bool
	}{
		{"0", 1, true}, {"1,7", 2, true}, {"0-2,8", 4, true},
		{"2-4", 3, true}, {"0-4294967295", 4, true},
		{"", 0, false}, {"0,", 0, false}, {",0", 0, false},
		{"0,,1", 0, false}, {"1-0", 0, false}, {"1-3,3-4", 0, false},
		{"5,1", 0, false}, {"0-10,2", 0, false}, {"0-10,bad", 0, false},
		{"0-4294967296", 0, false}, {"-1", 0, false}, {"+1", 0, false},
		{"1-2-3", 0, false}, {"1, 2", 0, false},
		{strings.Repeat("1", 8193), 0, false},
	} {
		got, ok := effectiveCPUSetCount(tc.raw)
		if got != tc.want || ok != tc.ok {
			t.Fatalf("%q: got %d,%v want %d,%v", tc.raw, got, ok, tc.want, tc.ok)
		}
	}
}

func TestCloudCPUSetResources(t *testing.T) {
	root, rel := "/mock", "/team"
	leaf := filepath.Join(root, rel)
	m := map[string]string{}
	for _, d := range []string{root, leaf} {
		m[filepath.Join(d, "cpu.max")] = "max 100000"
		m[filepath.Join(d, "memory.current")] = "0"
		m[filepath.Join(d, "memory.max")] = "268435456"
		m[filepath.Join(d, "memory.high")] = "max"
	}
	key := filepath.Join(leaf, "cpuset.cpus.effective")
	read := func(path string) (string, error) {
		v, ok := m[path]
		if !ok { return "", errors.New("missing") }
		return v, nil
	}
	for _, tc := range []struct {
		raw, quota string
		cpus, want int
	}{
		{"0-1", "max 100000", 4, 2},
		{"0-7", "250000 100000", 4, 2},
		{"0-7", "max 100000", 3, 3},
		{"0-7", "50000 100000", 4, 1},
		{"0,0", "max 100000", 4, 1},
		{"", "max 100000", 4, 1},
	} {
		m[key] = tc.raw
		m[filepath.Join(root,"cpu.max")] = tc.quota
		want := ResourceSample{tc.want, 256 << 20, true}
		if got := readCPUSetResources(root,rel,tc.cpus,read); got != want {
			t.Fatalf("%+v: got %+v want %+v",tc,got,want)
		}
	}
	delete(m,key)
	if got := readCPUSetResources(root,rel,4,read); got != (ResourceSample{1,256 << 20,true}) {t.Fatal(got)}
	m[key]="0-3"
	m[filepath.Join(root,"memory.current")]="268435456"
	if got := readCPUSetResources(root,rel,4,read); got != (ResourceSample{4,0,true}) || AdaptiveWorkers(got)!=1 {t.Fatal(got)}
	delete(m,filepath.Join(root,"memory.max"))
	if got := readCPUSetResources(root,rel,4,read); got != (ResourceSample{CPUs:1}) {t.Fatal(got)}
}
