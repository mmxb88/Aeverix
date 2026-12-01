package core

import (
	"context"
	"fmt"
)

// Private host-selected export of exactly one top-level immutable object.
// The schema and selection originate from the trusted host, not the source
// or an MCP request. No public Value change or object emit syntax. AllowEmit
// is required even when the program contains no emit statements.
type nativeObjectOutput struct {
	name string
	schema *nativeObjectSchema
}

type nativeObjectOutputResult struct {
	scalar Result
	wire string
}

// The caller's output limit includes scalar text AND serialized JSON bytes.
// Export consumes one additional logical fuel unit per object-tree node,
// without charging a new object allocation (no object is constructed).
// Failure or cancellation discards all outputs, including previous emits.
func runNativeObjectWithOutput(ctx context.Context, src string, bindings map[string]nativeObjectBinding, limits Limits, policy Permissions, nodes, bytes int, engine string, output nativeObjectOutput) (nativeObjectOutputResult,error) {
	return runNativeObjectBindingsInternal(ctx,src,bindings,limits,policy,nodes,bytes,engine,&output)
}

func finishNativeObjectOutput(ctx context.Context, env map[string]any, result Result, limits Limits, output *nativeObjectOutput) (nativeObjectOutputResult,error) {
	if output == nil {
		return nativeObjectOutputResult{scalar:result},nil
	}
	if err:=executionErr(ctx);err!=nil {
		return nativeObjectOutputResult{},err
	}
	o,ok:=env[output.name].(*nativeObject)
	if !ok||!output.schema.matches(o) {
		return nativeObjectOutputResult{},fmt.Errorf("private object output schema mismatch")
	}
	if o.nodes > limits.Fuel-result.Steps {
		return nativeObjectOutputResult{},fmt.Errorf("instruction budget exceeded")
	}
	wire,err:=encodeNativeObjectJSON(ctx,o,output.schema,limits.OutputBytes-len(result.Output))
	if err!=nil {
		return nativeObjectOutputResult{},err
	}
	if err:=executionErr(ctx);err!=nil {
		return nativeObjectOutputResult{},err
	}
	result.Steps+=o.nodes
	return nativeObjectOutputResult{scalar:result,wire:wire},nil
}
