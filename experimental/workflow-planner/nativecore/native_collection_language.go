package core

import (
	"context"
	"fmt"
	"go/ast"
	"strings"
)

// Collection types are private structural keys outside the scalar and
// object-schema grammar. Lists contain objects only, never other lists.
// Nonempty construction infers the exact row schema from its arguments.
func nativeCollectionType(t string) bool { return strings.HasPrefix(t,"list:{") }

func nativeCollectionCall(name string) bool {
	switch name {
	case "object_list","object_list_at","object_list_count","object_list_nodes",
		"object_list_filter","object_list_sort","object_list_group","object_list_group_sum","object_list_join","object_list_join_indexed",
		"object_list_sort_binary","object_list_group_indexed","object_list_group_sum_indexed",
		"object_list_group_adaptive","object_list_group_sum_adaptive","object_list_join_adaptive":
		return true
	}
	return false
}

func validCollectionArity(name string, n int) bool {
	switch name {
	case "object_list":
		return n>=1 && n<=maxObjectListItems
	case "object_list_at":
		return n==2
	case "object_list_count","object_list_nodes":
		return n==1
	case "object_list_filter","object_list_sort","object_list_group_sum","object_list_sort_binary","object_list_group_sum_indexed","object_list_group_sum_adaptive":
		return n==3
	case "object_list_group","object_list_group_indexed","object_list_group_adaptive":
		return n==2
	case "object_list_join","object_list_join_indexed","object_list_join_adaptive":
		return n==4
	}
	return false
}

func (c *staticChecker) collectionType(name string,args []ast.Expr,env map[string]string,depth int)(string,error){
	if !validCollectionArity(name,len(args)){return "",fmt.Errorf("collection argument count")}
	first,e:=c.expr(args[0],env,depth+1)
	if e!=nil{return "",e}
	if name=="object_list"{
		if c.objectSchemas[first]==nil{return "",fmt.Errorf("collection requires object rows")}
		for _,arg:=range args[1:]{
			t,e:=c.expr(arg,env,depth+1)
			if e!=nil{return "",e}
			if t!=first{return "",fmt.Errorf("collection row schema mismatch")}
		}
		return "list:"+first,nil
	}
	if !nativeCollectionType(first){return "",fmt.Errorf("collection receiver required")}
	rowType:=strings.TrimPrefix(first,"list:")
	if c.objectSchemas[rowType]==nil{return "",fmt.Errorf("collection row schema mismatch")}
	if name=="object_list_at"{
		t,e:=c.expr(args[1],env,depth+1)
		if e!=nil{return "",e}
		if t!="int"{return "",fmt.Errorf("collection index requires integer")}
		return rowType,nil
	}
	if name=="object_list_join" || name=="object_list_join_indexed" || name=="object_list_join_adaptive" {
		return c.collectionJoinType(args,env,depth,c.objectSchemas[rowType])
	}
	if nativeCollectionTransform(name) {
		return c.collectionTransformType(name,args,env,depth,first,c.objectSchemas[rowType])
	}
	return "int",nil
}

func (c *compiler) compileCollection(name string,args []ast.Expr,depth int){
	if !validCollectionArity(name,len(args)){c.trap("collection argument count");return}
	for _,arg:=range args{c.expr(arg,depth+1)}
	c.add(instruction{op:opNativeCollection,name:name,n:len(args)})
}

func (m *machine) evalCollection(name string,exprs []ast.Expr,env map[string]any,depth int)(any,error){
	if !validCollectionArity(name,len(exprs)){return nil,fmt.Errorf("collection argument count")}
	var args [maxObjectListItems]any
	for i,x:=range exprs{
		a,e:=m.eval(x,env,depth+1)
		if e!=nil{return nil,e}
		args[i]=a
	}
	return applyNativeCollectionWithBulkFuel(m.ctx,name,args[:len(exprs)],m.objectBudget,func()error{return m.tick("collection_row",sourcePosition{})},m.collectionFuelMany)
}

func (v *vm) collectionTick()error{
	if err:=executionErr(v.ctx);err!=nil{return err}
	if v.left==0{return fmt.Errorf("instruction budget exhausted")}
	v.left--
	v.used++
	return nil
}

// Derive a bounded schema from an immutable runtime object. Static checking
// already established identical row types; the constructor checks every
// row again. This is deliberately uncached and must be measured before
// any optimization. No untrusted host callbacks or reflection.
func collectionRowSchema(ctx context.Context,o *nativeObject)(*nativeObjectSchema,error){
	if err:=executionErr(ctx);err!=nil{return nil,err}
	if o==nil||len(o.fields)>maxObjectFields||o.depth<1||o.depth>maxObjectDepth{return nil,fmt.Errorf("invalid collection row")}
	var fields [maxObjectFields]nativeObjectSchemaField
	for i,f:=range o.fields{
		field:=nativeObjectSchemaField{name:f.name}
		switch x:=f.value.(type){
		case int64:field.typ="int"
		case bool:field.typ="bool"
		case string:field.typ="string"
		case *nativeObject:
			child,e:=collectionRowSchema(ctx,x)
			if e!=nil{return nil,e}
			field.typ,field.child="object",child
		default:return nil,fmt.Errorf("invalid collection row type")
		}
		fields[i]=field
	}
	return newNativeObjectSchema(fields[:len(o.fields)])
}

func applyNativeCollection(ctx context.Context,name string,args []any,b *nativeObjectBudget,charge func()error)(any,error){
	if err:=executionErr(ctx);err!=nil{return nil,err}
	if b==nil||charge==nil||!validCollectionArity(name,len(args)){return nil,fmt.Errorf("invalid collection call")}
	if name=="object_list"{
		var rows [maxObjectListItems]*nativeObject
		for i,a:=range args{
			o,ok:=a.(*nativeObject)
			if !ok||o==nil{return nil,fmt.Errorf("collection requires object rows")}
			rows[i]=o
		}
		s,e:=collectionRowSchema(ctx,rows[0])
		if e!=nil{return nil,e}
		return newNativeObjectList(ctx,s,rows[:len(args)],b,charge)
	}
	l,ok:=args[0].(*nativeObjectList)
	if !ok||l==nil||l.schema==nil{return nil,fmt.Errorf("collection receiver required")}
	switch name{
	case "object_list_count":return int64(len(l.items)),nil
	case "object_list_nodes":return int64(l.nodes),nil
	case "object_list_at":
		i,ok:=args[1].(int64)
		if !ok||i<0||i>=int64(len(l.items)){return nil,fmt.Errorf("collection index out of range")}
		o,ok:=l.at(int(i))
		if !ok{return nil,fmt.Errorf("collection index out of range")}
		return o,nil
	}
	if name=="object_list_join" || name=="object_list_join_indexed" {
		return applyCollectionJoin(ctx,l,args,b,charge,name=="object_list_join_indexed")
	}
	if nativeCollectionTransform(name) {
		return applyCollectionTransform(ctx,name,l,args,b,charge)
	}
	return nil,fmt.Errorf("invalid collection call")
}
