package corebridge

import (
	"sync/atomic"
	"testing"
	"time"
)

func TestRunWaveTasksAllWidths(t *testing.T) {
	for _, width := range []int{1, 2, 3, 4} {
		var calls [4]atomic.Int32
		started := make(chan struct{}, width)
		release := make(chan struct{})
		done := make(chan struct{})
		go func() {
			runWaveTasks(width, func(i int) { calls[i].Add(1); started <- struct{}{}; <-release })
			close(done)
		}()
		deadline := time.NewTimer(2 * time.Second)
		for i := 0; i < width; i++ {
			select {
			case <-started:
			case <-deadline.C:
				close(release)
				<-done
				t.Fatalf("width %d: tasks not concurrent", width)
			}
		}
		deadline.Stop()
		select {
		case <-done:
			t.Error("returned before tasks finished")
		default:
		}
		close(release)
		<-done
		for i := 0; i < 4; i++ {
			want := int32(0)
			if i < width {
				want = 1
			}
			if calls[i].Load() != want {
				t.Fatal(width, i, calls[i].Load())
			}
		}
	}
}
