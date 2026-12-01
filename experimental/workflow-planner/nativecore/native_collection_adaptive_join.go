package core

import (
	"context"
	"fmt"
)

// One scratch lease is shared with adaptive grouping; not a second pool.
// Thresholds are conservative heuristics, not measured crossovers.
// Boolean keys and small inputs use the already validated reference.
func adaptiveJoinScratch(ctx context.Context,l,r *nativeObjectList,lp,rp []string)func(){
	if l==nil||r==nil||l.schema==nil||r.schema==nil||len(l.items)<8||len(r.items)<16{return nil}
	lf,lok:=l.schema.resolve(lp...)
	rf,rok:=r.schema.resolve(rp...)
	if !lok||!rok||lf.typ!=rf.typ||(lf.typ!="int"&&lf.typ!="string"){return nil}
	c,_:=ctx.Value(adaptiveCollectionControllerKey{}).(*sharedResourceController)
	return c.tryCollectionScratch()
}

func applyAdaptiveCollectionJoin(ctx context.Context,args []any,b *nativeObjectBudget,charge func()error,bulk func(int)error)(any,error){
	if e:=executionErr(ctx);e!=nil{return nil,e}
	if len(args)!=4||b==nil||charge==nil||bulk==nil{return nil,fmt.Errorf("invalid collection call")}
	l,lok:=args[0].(*nativeObjectList)
	r,rok:=args[1].(*nativeObjectList)
	if !lok||!rok||l==nil||r==nil||l.schema==nil||r.schema==nil{return nil,fmt.Errorf("join requires two collections")}
	lpraw,lok:=args[2].(string)
	rpraw,rok:=args[3].(string)
	if !lok||!rok{return nil,fmt.Errorf("invalid collection field path")}
	lp,e:=collectionPath(lpraw)
	if e!=nil{return nil,e}
	rp,e:=collectionPath(rpraw)
	if e!=nil{return nil,e}
	release:=adaptiveJoinScratch(ctx,l,r,lp,rp)
	if release==nil{return joinNativeObjectLists(ctx,l,r,lp,rp,b,charge)}
	defer release()
	return joinNativeObjectListsResourceIndexed(ctx,l,r,lp,rp,b,charge,bulk)
}
