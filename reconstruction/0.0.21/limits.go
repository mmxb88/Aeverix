package core

import (
	"flag"
	"fmt"
)

// MaxHostOutputBytes permits the historical 256 KiB CLI example. Network
// adapters may enforce a lower ceiling. Default output remains 64 KiB.
const MaxHostOutputBytes = 256 << 10

type Limits struct {
	Fuel         int `json:"fuel"`
	OutputBytes  int `json:"output_bytes"`
	ListElements int `json:"list_elements"`
}

func DefaultLimits(fuel int) Limits { return Limits{fuel, MaxBytes, MaxListElements} }
func (l Limits) Validate() error {
	if l.Fuel < 1 || l.Fuel > MaxSteps {
		return fmt.Errorf("invalid budget")
	}
	if l.OutputBytes < 0 || l.OutputBytes > MaxHostOutputBytes {
		return fmt.Errorf("invalid output budget")
	}
	if l.ListElements < 0 || l.ListElements > MaxListElements {
		return fmt.Errorf("invalid list budget")
	}
	return nil
}

// LimitFlags supports the historical fuel name and the reconstructed budget
// alias. Conflicting explicit aliases fail rather than silently override.
type LimitFlags struct {
	limits       Limits
	fuel, budget int
	fs           *flag.FlagSet
}

func BindLimits(fs *flag.FlagSet) *LimitFlags {
	f := &LimitFlags{limits: DefaultLimits(MaxSteps), fs: fs}
	fs.IntVar(&f.fuel, "fuel", MaxSteps, "logical instruction budget")
	fs.IntVar(&f.budget, "budget", MaxSteps, "alias for fuel")
	fs.IntVar(&f.limits.OutputBytes, "output-bytes", MaxBytes, "maximum output bytes")
	fs.IntVar(&f.limits.ListElements, "list-elements", MaxListElements, "cumulative list elements")
	return f
}
func (f *LimitFlags) Resolve() (Limits, error) {
	a, b := false, false
	f.fs.Visit(func(x *flag.Flag) {
		if x.Name == "fuel" {
			a = true
		}
		if x.Name == "budget" {
			b = true
		}
	})
	l := f.limits
	if a && b && f.fuel != f.budget {
		return l, fmt.Errorf("conflicting fuel and budget")
	}
	l.Fuel = f.budget
	if a {
		l.Fuel = f.fuel
	}
	return l, l.Validate()
}
