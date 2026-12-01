package core

import "fmt"

// Host-only recommendation. The host must explicitly choose the operation
// before compiling a program. Never switch an already admitted execution.
type collectionAlgorithmAdvice struct {
 sort, group, groupSum, join string
}

// Sizes are trusted host estimates, not language inputs. Scratch permission
// is advisory, not a reservation. Unknown memory and draining fail closed.
func adviseCollectionAlgorithms(s ResourceSample, workerCeiling, cacheCeiling, active, left, right int) (collectionAlgorithmAdvice,error) {
 if left<0 || left>maxObjectListItems || right<0 || right>maxObjectListItems {
  return collectionAlgorithmAdvice{},fmt.Errorf("invalid collection size")
 }
 p,err:=planCoordinatedResources(s,workerCeiling,cacheCeiling,active)
 if err!=nil{return collectionAlgorithmAdvice{},err}
 a:=collectionAlgorithmAdvice{"object_list_sort","object_list_group","object_list_group_sum","object_list_join"}
 // Binary insertion uses the same bounded row array as linear insertion.
 // Size thresholds are conservative heuristics, not measured crossovers.
 if left>=16 {a.sort="object_list_sort_binary"}
 if !p.allowScratch{return a,nil}
 if left>=16 {
  a.group="object_list_group_indexed"
  a.groupSum="object_list_group_sum_indexed"
 }
 // Worst permitted output is 64 rows. Compare logical kernel costs at
 // that ceiling (or the Cartesian product if smaller).
 pairs:=left*right
 matches:=min(pairs,maxObjectListItems)
 if left>=8 && right>=8 && pairs>left+right+matches {
  a.join="object_list_join_indexed"
 }
 return a,nil
}
