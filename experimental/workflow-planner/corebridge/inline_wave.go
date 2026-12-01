package corebridge

import "sync"

// runWaveTasks uses the caller for one task and starts at most n-1 additional
// goroutines. All tasks finish before returning. The caller must validate the
// batch width and ensure independent tasks only write their own result slots.
func runWaveTasks(n int, run func(int)) {
	if n == 1 {
		run(0)
		return
	}
	var wg sync.WaitGroup
	wg.Add(n - 1)
	for i := 0; i < n-1; i++ {
		go func(i int) { defer wg.Done(); run(i) }(i)
	}
	run(n - 1)
	wg.Wait()
}
