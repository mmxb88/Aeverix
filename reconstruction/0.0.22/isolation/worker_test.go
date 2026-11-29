package isolation

import (
	"bytes"
	"context"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
	"os"
	"runtime"
	"testing"
	"time"
)

func TestCappedWriter(t *testing.T) {
	b := &capped{limit: 3}
	if n, e := b.Write([]byte("abc")); n != 3 || e != nil {
		t.Fatal(n, e)
	}
	if n, e := b.Write([]byte("x")); n != 0 || e == nil || b.buf.String() != "abc" {
		t.Fatal(n, e, b.buf.String())
	}
}
func TestInvalidAndBusy(t *testing.T) {
	for _, q := range []request{{Limits: core.DefaultLimits(0), Engine: "reference"}, {Limits: core.DefaultLimits(1), Engine: "unknown"}, {Code: make([]byte, 65537), Limits: core.DefaultLimits(1), Engine: "reference"}} {
		if _, e := Run(context.Background(), string(q.Code), q.Limits.Fuel, q.Engine); e == nil {
			t.Fatal("invalid accepted")
		}
	}
	slots <- struct{}{}
	defer func() { <-slots }()
	if _, e := Run(context.Background(), "emit 1;", 100, "reference"); e == nil {
		t.Fatal("busy accepted")
	}
}
func TestDirectWorkerDenied(t *testing.T) {
	if limitsInstalled() {
		t.Skip("test process already bounded")
	}
	if e := Serve(bytes.NewBufferString(`{"Code":"emit 1;","Budget":100,"Engine":"reference"}`), &bytes.Buffer{}); e != ErrUnavailable {
		t.Fatal(e)
	}
}

func TestWallAndWireLimits(t *testing.T) {
	if runtime.GOOS != "linux" || runtime.GOARCH != "amd64" {
		t.Skip("Linux amd64 only")
	}
	if _, e := os.Stat("/usr/bin/prlimit"); e != nil {
		t.Skip("prlimit missing")
	}
	start := time.Now()
	if b, e := runBounded(context.Background(), "/bin/sleep", []string{"30"}, nil); e != ErrLimit || b != nil {
		t.Fatal(e)
	}
	if elapsed := time.Since(start); elapsed < WallTime || elapsed > WallTime+2*time.Second {
		t.Fatal(elapsed)
	}
	if b, e := runBounded(context.Background(), "/usr/bin/head", []string{"-c", "500000", "/dev/zero"}, nil); e != ErrLimit || b != nil {
		t.Fatal("oversized worker output accepted", e)
	}
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	if b, e := runBounded(ctx, "/bin/sleep", []string{"30"}, nil); e != ErrLimit || b != nil {
		t.Fatal("canceled worker accepted", e)
	}
}
