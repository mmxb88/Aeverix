//go:build !linux

package isolation

func limitsInstalled() bool { return false }
