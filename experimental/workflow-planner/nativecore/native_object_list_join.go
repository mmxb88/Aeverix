package core

import (
 "context"
 "fmt"
)

// Inner equijoin of constructor-created immutable lists. Output rows contain
// left and right objects, keeping field namespaces separate. Duplicate keys
// produce all matching pairs in left-major/right-minor order. No truncation.
// Charge each extracted key, compared pair, built row and validated result row.
func joinNativeObjectLists(ctx context.Context, left, right *nativeObjectList, leftPath, rightPath []string, b *nativeObjectBudget, charge func() error) (*nativeObjectList, error) {
 if err := executionErr(ctx); err != nil { return nil, err }
 if left == nil || right == nil || left.schema == nil || right.schema == nil || b == nil || charge == nil { return nil, fmt.Errorf("invalid object list join") }
 lf, lok := left.schema.resolve(leftPath...)
 rf, rok := right.schema.resolve(rightPath...)
 if !lok || !rok || lf.typ != rf.typ || (lf.typ != "int" && lf.typ != "bool" && lf.typ != "string") { return nil, fmt.Errorf("join requires matching scalar key types") }
 schema, err := newNativeObjectSchema([]nativeObjectSchemaField{{"left", "object", left.schema}, {"right", "object", right.schema}})
 if err != nil { return nil, err }
 var lk, rk [maxObjectListItems]any
 for i, row := range left.items {
  if err := collectionTick(ctx, charge); err != nil { return nil, err }
  v, ok := row.lookup(leftPath...); if !ok || !nativeReplacementMatches(lf,v) { return nil, fmt.Errorf("left join key mismatch") }; lk[i] = v
 }
 for i, row := range right.items {
  if err := collectionTick(ctx, charge); err != nil { return nil, err }
  v, ok := row.lookup(rightPath...); if !ok || !nativeReplacementMatches(rf,v) { return nil, fmt.Errorf("right join key mismatch") }; rk[i] = v
 }
 trial := *b
 var rows [maxObjectListItems]*nativeObject
 n, nodes, bytes := 0, 1, 0
 for i, a := range left.items {
  for j, z := range right.items {
   if err := collectionTick(ctx, charge); err != nil { return nil, err }
   if lk[i] != rk[j] { continue }
   if n == maxObjectListItems { return nil, fmt.Errorf("join result item limit") }
   rowNodes, rowBytes := 1+a.nodes+z.nodes, 9+a.bytes+z.bytes
   if rowNodes > maxObjectNodes || rowBytes > maxObjectBytes || nodes+rowNodes > maxObjectListNodes || bytes+rowBytes > maxObjectListBytes { return nil, fmt.Errorf("join result logical limit") }
   if err := collectionTick(ctx, charge); err != nil { return nil, err }
   fields := [2]nativeObjectField{{"left",a},{"right",z}}
   rows[n], err = trial.build(fields[:]); if err != nil { return nil, err }
   n++; nodes += rowNodes; bytes += rowBytes
  }
 }
 out, err := newNativeObjectList(ctx,schema,rows[:n],&trial,charge)
 if err != nil { return nil, err }
 if err := executionErr(ctx); err != nil { return nil, err }
 *b = trial
 return out,nil
}
