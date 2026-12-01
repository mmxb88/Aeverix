//go:build !windows && !darwin

package core

// Linux retains its existing cgroup reader. No unsupported OS guesses.
func probeDesktopResources()ResourceSample{return ResourceSample{CPUs:1}}
