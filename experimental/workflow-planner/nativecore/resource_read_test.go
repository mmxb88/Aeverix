package core

import (
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"
)

func TestBoundedResourceRead(t *testing.T) {
	path := filepath.Join(t.TempDir(), "metric")
	for _, tc := range []struct {
		raw, want string
		fail      bool
	}{
		{"", "", false}, {" \n 42\t", "42", false}, {strings.Repeat("x", 8192), strings.Repeat("x", 8192), false}, {strings.Repeat("x", 8193), "", true}, {strings.Repeat("x", 16384), "", true},
	} {
		if err := os.WriteFile(path, []byte(tc.raw), 0600); err != nil {
			t.Fatal(err)
		}
		got, err := smallRead(path)
		if (err != nil) != tc.fail || got != tc.want {
			t.Fatalf("length %d: got length %d, err %v", len(tc.raw), len(got), err)
		}
	}
	if _, err := smallRead(path + ".missing"); err == nil {
		t.Fatal("missing file accepted")
	}
}

func TestResourceReadConcurrent(t *testing.T) {
	dir := t.TempDir()
	var wg sync.WaitGroup
	for i := 0; i < 16; i++ {
		p := filepath.Join(dir, strings.Repeat("x", i+1))
		want := strings.Repeat("a", i*500)
		if err := os.WriteFile(p, []byte(want), 0600); err != nil {
			t.Fatal(err)
		}
		wg.Add(1)
		go func(p, want string) {
			defer wg.Done()
			for j := 0; j < 16; j++ {
				got, err := smallRead(p)
				if err != nil || got != want {
					t.Error("independent resource read failed", err)
					return
				}
			}
		}(p, want)
	}
	wg.Wait()
}
