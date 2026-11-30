package core

import "fmt"

// Experimental cumulative logical limits. These are not Go heap or RSS limits.
const (
	maxObjectExecutionNodes = 4096
	maxObjectExecutionBytes = 1 << 20
)

// One private budget per execution, never shared across concurrent executions.
// No refunds for released values or aliases. The zero value is exhausted.
type nativeObjectBudget struct {
	nodesLeft, bytesLeft int
}

func newNativeObjectBudget(nodes, bytes int) (*nativeObjectBudget, error) {
	if nodes < 0 || nodes > maxObjectExecutionNodes || bytes < 0 || bytes > maxObjectExecutionBytes {
		return nil, fmt.Errorf("invalid cumulative object budget")
	}
	return &nativeObjectBudget{nodesLeft: nodes, bytesLeft: bytes}, nil
}

func (b *nativeObjectBudget) charge(nodes, bytes int) error {
	if b == nil || nodes < 1 || nodes > maxObjectNodes || bytes < 0 || bytes > maxObjectBytes || nodes > b.nodesLeft || bytes > b.bytesLeft {
		return fmt.Errorf("cumulative object budget exceeded")
	}
	b.nodesLeft -= nodes
	b.bytesLeft -= bytes
	return nil
}

// build reserves the full logical tree cost before allocating retained storage.
// Failed validation or reservation leaves the budget unchanged.
func (b *nativeObjectBudget) build(fields []nativeObjectField) (*nativeObject, error) {
	if b == nil {
		return nil, fmt.Errorf("missing object budget")
	}
	return buildNativeObject(fields, b)
}

// importObject charges a previously validated immutable object at an execution
// boundary. Each occurrence is charged even if the pointer is shared.
func (b *nativeObjectBudget) importObject(o *nativeObject) error {
	if o == nil || o.depth < 1 || o.depth > maxObjectDepth {
		return fmt.Errorf("invalid imported object")
	}
	return b.charge(o.nodes, o.bytes)
}
