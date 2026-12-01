package core

import "testing"

func TestCollectionAlgorithmAdviceBoundaries(t *testing.T){
 high:=ResourceSample{CPUs:4,Headroom:256<<20,MemoryKnown:true}
 for _,tc:=range []struct{left,right int;sort,group,join bool}{
 {0,0,false,false,false},{7,64,false,false,false},{8,8,false,false,false},
 {8,16,false,false,true},{15,15,false,false,true},{16,1,true,true,false},
 {16,16,true,true,true},{64,64,true,true,true},
 }{
 a,e:=adviseCollectionAlgorithms(high,4,16,0,tc.left,tc.right)
 if e!=nil||(a.sort=="object_list_sort_binary")!=tc.sort||(a.group=="object_list_group_indexed")!=tc.group||(a.groupSum=="object_list_group_sum_indexed")!=tc.group||(a.join=="object_list_join_indexed")!=tc.join{t.Fatal(tc,a,e)}
 }
}

func TestCollectionAlgorithmAdvicePressure(t *testing.T){
 for _,tc:=range []struct{s ResourceSample;active int}{
 {ResourceSample{CPUs:4,Headroom:255<<20,MemoryKnown:true},0},
 {ResourceSample{CPUs:4,Headroom:1<<30},0},
 {ResourceSample{CPUs:0,Headroom:1<<30,MemoryKnown:true},0},
 {ResourceSample{CPUs:1,Headroom:1<<30,MemoryKnown:true},4},
 }{
 a,e:=adviseCollectionAlgorithms(tc.s,4,16,tc.active,64,64)
 if e!=nil||a!=(collectionAlgorithmAdvice{"object_list_sort_binary","object_list_group","object_list_group_sum","object_list_join"}){t.Fatal(tc,a,e)}
 }
}

func TestCollectionAlgorithmAdviceGrid(t *testing.T){
 for _,known:=range []bool{false,true}{
 for cpu:=0;cpu<=4;cpu++{
 for _,head:=range []uint64{0,64<<20,128<<20,255<<20,256<<20,1<<30}{
 for active:=0;active<=4;active++{
 s:=ResourceSample{CPUs:cpu,Headroom:head,MemoryKnown:known}
 p,e:=planCoordinatedResources(s,4,16,active);if e!=nil{t.Fatal(e)}
 for l:=0;l<=64;l++{for r:=0;r<=64;r++{
 a,e:=adviseCollectionAlgorithms(s,4,16,active,l,r)
 if e!=nil{t.Fatal(e)}
 b,e:=adviseCollectionAlgorithms(s,4,16,active,l,r)
 if e!=nil||a!=b{t.Fatal("nondeterministic",a,b,e)}
 if !p.allowScratch&&(a.group!="object_list_group"||a.groupSum!="object_list_group_sum"||a.join!="object_list_join"){t.Fatal(s,active,l,r,a)}
 if a.join=="object_list_join_indexed" && l*r<=l+r+min(l*r,64){t.Fatal(l,r,a)}
 }}
 }}}}
}

func TestCollectionAlgorithmAdviceInvalid(t *testing.T){
 for _,v:=range [][5]int{{0,16,0,1,1},{5,16,0,1,1},{4,-1,0,1,1},{4,17,0,1,1},{4,16,5,1,1},{4,16,0,-1,1},{4,16,0,65,1},{4,16,0,1,-1},{4,16,0,1,65}}{
 a,e:=adviseCollectionAlgorithms(ResourceSample{},v[0],v[1],v[2],v[3],v[4])
 if e==nil||a!=(collectionAlgorithmAdvice{}){t.Fatal(v,a,e)}
 }
}
