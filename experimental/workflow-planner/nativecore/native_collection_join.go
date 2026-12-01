package core

import (
	"context"
	"fmt"
	"go/ast"
	"strings"
)

// Private inner equijoin: two statically typed collections and two literal
// scalar key paths. Output fields retain separate left/right namespaces.
// Reference and indexed variants share the same type contract. The explicit
// operation name chooses metering; never choose according to host resources.
func (c *staticChecker) collectionJoinType(args []ast.Expr,env map[string]string,depth int,left *nativeObjectSchema)(string,error){
	if len(args)!=4||left==nil{return "",fmt.Errorf("invalid collection join")}
	rt,e:=c.expr(args[1],env,depth+1)
	if e!=nil{return "",e}
	if !nativeCollectionType(rt){return "",fmt.Errorf("join requires two collections")}
	right:=c.objectSchemas[strings.TrimPrefix(rt,"list:")]
	if right==nil{return "",fmt.Errorf("collection row schema mismatch")}
	lp,e:=literalCollectionPath(args[2])
	if e!=nil{return "",e}
	rp,e:=literalCollectionPath(args[3])
	if e!=nil{return "",e}
	lf,e:=collectionScalarField(left,lp)
	if e!=nil{return "",e}
	rf,e:=collectionScalarField(right,rp)
	if e!=nil{return "",e}
	if lf.typ!=rf.typ{return "",fmt.Errorf("join requires matching scalar key types")}
	out,e:=newNativeObjectSchema([]nativeObjectSchemaField{{"left","object",left},{"right","object",right}})
	if e!=nil{return "",e}
	registerNativeBindingSchema(c.objectSchemas,out)
	return "list:"+out.canonical,nil
}

func applyCollectionJoin(ctx context.Context,left *nativeObjectList,args []any,b *nativeObjectBudget,charge func()error,indexed bool)(any,error){
	if len(args)!=4{return nil,fmt.Errorf("invalid collection join")}
	right,ok:=args[1].(*nativeObjectList)
	if !ok||right==nil||right.schema==nil{return nil,fmt.Errorf("join requires two collections")}
	lraw,lok:=args[2].(string)
	rraw,rok:=args[3].(string)
	if !lok||!rok{return nil,fmt.Errorf("invalid collection field path")}
	lp,e:=collectionPath(lraw)
	if e!=nil{return nil,e}
	rp,e:=collectionPath(rraw)
	if e!=nil{return nil,e}
	if indexed {
		return joinNativeObjectListsIndexed(ctx,left,right,lp,rp,b,charge)
	}
	return joinNativeObjectLists(ctx,left,right,lp,rp,b,charge)
}
