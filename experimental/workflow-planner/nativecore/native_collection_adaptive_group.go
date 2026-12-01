package core

import (
	"context"
	"fmt"
)

// Trusted host-only context key. No source/MCP input can attach a controller.
// Without explicit host opt-in, adaptive operations use the linear kernel.
type adaptiveCollectionControllerKey struct{}

func withAdaptiveCollectionController(ctx context.Context,c *sharedResourceController) context.Context {
	if ctx==nil||c==nil{return ctx}
	return context.WithValue(ctx,adaptiveCollectionControllerKey{},c)
}

// Lock order is unchanged. One adaptive index at a time, even if a later
// observation grants more scratch. A pressure reduction does not interrupt
// an already admitted operation. Closed scheduler revokes future admission.
func (c *sharedResourceController) tryCollectionScratch() func(){
	if c==nil{return nil}
	c.mu.Lock()
	defer c.mu.Unlock()
	c.scheduler.mu.Lock()
	defer c.scheduler.mu.Unlock()
	if c.stopped||c.scheduler.closed||!c.current.allowScratch||c.scratchBusy{return nil}
	c.scratchBusy=true
	return func(){
		c.mu.Lock()
		c.scratchBusy=false
		c.mu.Unlock()
	}
}

func adaptiveGroupScratch(ctx context.Context,l *nativeObjectList,key []string)func(){
	if l==nil||l.schema==nil||len(l.items)<16{return nil}
	f,ok:=l.schema.resolve(key...)
	if !ok||f.typ=="bool"||f.typ=="object"{return nil}
	c,_:=ctx.Value(adaptiveCollectionControllerKey{}).(*sharedResourceController)
	return c.tryCollectionScratch()
}

// Debit the same logical comparisons as a reference scan, without running
// a per-comparison loop for the indexed path. Failure has no partial result.
// Private trace mode is not used by these entry points; preserve individual
// reference tick records if a trusted caller enables it later.
func (m *machine) collectionFuelMany(n int)error{
	if n<0||n>maxObjectListItems{return fmt.Errorf("invalid collection fuel debit")}
	if m.trace!=nil{
		for i:=0;i<n;i++{if e:=m.tick("collection_row",sourcePosition{});e!=nil{return e}}
		return executionErr(m.ctx)
	}
	return debitAdaptiveFuel(m.ctx,&m.left,&m.used,n)
}

func (v *vm) collectionFuelMany(n int)error{
	return debitAdaptiveFuel(v.ctx,&v.left,&v.used,n)
}

func debitAdaptiveFuel(ctx context.Context,left,used *int,n int)error{
	if e:=executionErr(ctx);e!=nil{return e}
	if n<0||n>maxObjectListItems{return fmt.Errorf("invalid collection fuel debit")}
	if n>*left{
		*used+=*left
		*left=0
		return fmt.Errorf("instruction budget exhausted")
	}
	*left-=n
	*used+=n
	return nil
}

func applyNativeCollectionWithBulkFuel(ctx context.Context,name string,args []any,b *nativeObjectBudget,charge func()error,bulk func(int)error)(any,error){
	if name=="object_list_join_adaptive"{
		return applyAdaptiveCollectionJoin(ctx,args,b,charge,bulk)
	}
	if name!="object_list_group_adaptive"&&name!="object_list_group_sum_adaptive"{
		return applyNativeCollection(ctx,name,args,b,charge)
	}
	if e:=executionErr(ctx);e!=nil{return nil,e}
	if b==nil||charge==nil||bulk==nil||!validCollectionArity(name,len(args)){return nil,fmt.Errorf("invalid collection call")}
	l,ok:=args[0].(*nativeObjectList)
	if !ok||l==nil||l.schema==nil{return nil,fmt.Errorf("collection receiver required")}
	raw,ok:=args[1].(string)
	if !ok{return nil,fmt.Errorf("invalid collection field path")}
	key,e:=collectionPath(raw)
	if e!=nil{return nil,e}
	var sum []string
	if name=="object_list_group_sum_adaptive"{
		raw,ok:=args[2].(string)
		if !ok{return nil,fmt.Errorf("invalid collection field path")}
		sum,e=collectionPath(raw)
		if e!=nil{return nil,e}
	}
	release:=adaptiveGroupScratch(ctx,l,key)
	if release!=nil{defer release()}
	return groupNativeObjectListResourceAdaptive(ctx,l,key,sum,b,charge,bulk,release!=nil)
}
