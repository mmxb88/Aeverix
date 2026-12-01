package core

import (
	"context"
	"fmt"
	"go/ast"
	"go/token"
	"strconv"
	"strings"
	"unicode/utf8"
)

// Literal paths only. Resolve exact scalar field types before execution,
// then recheck the bounded path and runtime row schema in both engines.
func nativeCollectionTransform(name string) bool {
	switch name {
	case "object_list_filter","object_list_sort","object_list_group","object_list_group_sum",
		"object_list_sort_binary","object_list_group_indexed","object_list_group_sum_indexed",
		"object_list_group_adaptive","object_list_group_sum_adaptive":
		return true
	}
	return false
}

func collectionPath(s string) ([]string,error) {
	if len(s)==0 || len(s)>maxObjectDepth*65-1 {return nil,fmt.Errorf("invalid collection field path")}
	path:=strings.Split(s,".")
	if len(path)>maxObjectDepth {return nil,fmt.Errorf("invalid collection field path")}
	for _,part:=range path {
		if !objectFieldName(part){return nil,fmt.Errorf("invalid collection field path")}
	}
	return path,nil
}

func literalCollectionPath(a ast.Expr) ([]string,error) {
	v,ok:=a.(*ast.BasicLit)
	if !ok||v.Kind!=token.STRING {return nil,fmt.Errorf("collection field path must be a string literal")}
	s,e:=strconv.Unquote(v.Value)
	if e!=nil{return nil,e}
	return collectionPath(s)
}

func collectionScalarField(s *nativeObjectSchema,path []string)(nativeObjectSchemaField,error){
	f,ok:=s.resolve(path...)
	if !ok||(f.typ!="int"&&f.typ!="bool"&&f.typ!="string"){return nativeObjectSchemaField{},fmt.Errorf("collection path requires scalar field")}
	return f,nil
}

func (c *staticChecker) collectionTransformType(name string,args []ast.Expr,env map[string]string,depth int,listType string,s *nativeObjectSchema)(string,error){
	// Static types are identical; only explicit operation names select fuel.
	switch name {
	case "object_list_sort_binary": name="object_list_sort"
	case "object_list_group_indexed","object_list_group_adaptive": name="object_list_group"
	case "object_list_group_sum_indexed","object_list_group_sum_adaptive": name="object_list_group_sum"
	}
	path,e:=literalCollectionPath(args[1])
	if e!=nil{return "",e}
	f,e:=collectionScalarField(s,path)
	if e!=nil{return "",e}
	switch name{
	case "object_list_filter":
		t,e:=c.expr(args[2],env,depth+1)
		if e!=nil{return "",e}
		if t!=f.typ{return "",fmt.Errorf("collection filter type mismatch")}
		return listType,nil
	case "object_list_sort":
		if f.typ!="int"&&f.typ!="string"{return "",fmt.Errorf("sort requires integer or string path")}
		t,e:=c.expr(args[2],env,depth+1)
		if e!=nil{return "",e}
		if t!="bool"{return "",fmt.Errorf("collection sort direction requires boolean")}
		return listType,nil
	case "object_list_group","object_list_group_sum":
		fields:=[]nativeObjectSchemaField{{"key",f.typ,nil},{"count","int",nil}}
		if name=="object_list_group_sum"{
			sum,e:=literalCollectionPath(args[2])
			if e!=nil{return "",e}
			sf,e:=collectionScalarField(s,sum)
			if e!=nil||sf.typ!="int"{return "",fmt.Errorf("group sum requires integer path")}
			fields=append(fields,nativeObjectSchemaField{"sum","int",nil})
		}
		out,e:=newNativeObjectSchema(fields)
		if e!=nil{return "",e}
		registerNativeBindingSchema(c.objectSchemas,out)
		return "list:"+out.canonical,nil
	}
	return "",fmt.Errorf("invalid collection transform")
}

func applyCollectionTransform(ctx context.Context,name string,l *nativeObjectList,args []any,b *nativeObjectBudget,charge func()error)(any,error){
	raw,ok:=args[1].(string)
	if !ok{return nil,fmt.Errorf("invalid collection field path")}
	path,e:=collectionPath(raw)
	if e!=nil{return nil,e}
	switch name{
	case "object_list_filter":
		return filterNativeObjectList(ctx,l,path,args[2],b,charge)
	case "object_list_sort","object_list_sort_binary":
		desc,ok:=args[2].(bool)
		if !ok{return nil,fmt.Errorf("collection sort direction requires boolean")}
		if name=="object_list_sort_binary" {return sortNativeObjectListBinary(ctx,l,path,desc,b,charge)}
		return sortNativeObjectList(ctx,l,path,desc,b,charge)
	case "object_list_group":
		return groupNativeObjectList(ctx,l,path,nil,b,charge)
	case "object_list_group_indexed":
		return groupNativeObjectListIndexed(ctx,l,path,nil,b,charge)
	case "object_list_group_sum","object_list_group_sum_indexed":
		raw,ok:=args[2].(string)
		if !ok{return nil,fmt.Errorf("invalid collection field path")}
		sum,e:=collectionPath(raw)
		if e!=nil{return nil,e}
		if name=="object_list_group_sum_indexed" {return groupNativeObjectListIndexed(ctx,l,path,sum,b,charge)}
		return groupNativeObjectList(ctx,l,path,sum,b,charge)
	}
	return nil,fmt.Errorf("invalid collection transform")
}

func nativeReplacementMatches(f nativeObjectSchemaField, value any) bool {
	switch f.typ {
	case "int":
		_, ok := value.(int64)
		return ok
	case "bool":
		_, ok := value.(bool)
		return ok
	case "string":
		s, ok := value.(string)
		return ok && len(s) <= maxObjectBytes && utf8.ValidString(s)
	case "object":
		o, ok := value.(*nativeObject)
		return ok && f.child.matches(o)
	}
	return false
}


func collectionTick(ctx context.Context, charge func() error) error {
	if err := executionErr(ctx); err != nil { return err }
	return charge()
}

type nativeSortRow struct { object *nativeObject; key any }

// Stable insertion sort is deliberately bounded by the 64-row list ceiling.
// Charge once per key extraction and comparison, plus per result row in the
// list constructor. Equal keys never move past one another, even descending.
func sortNativeObjectList(ctx context.Context, l *nativeObjectList, path []string, descending bool, b *nativeObjectBudget, charge func() error) (*nativeObjectList, error) {
	if err := executionErr(ctx); err != nil { return nil, err }
	if l == nil || l.schema == nil || b == nil || charge == nil { return nil, fmt.Errorf("invalid object list sort") }
	f, ok := l.schema.resolve(path...)
	if !ok || (f.typ != "int" && f.typ != "string") { return nil, fmt.Errorf("sort requires integer or string path") }
	var rows [maxObjectListItems]nativeSortRow
	for i, o := range l.items {
		if err := collectionTick(ctx, charge); err != nil { return nil, err }
		v, ok := o.lookup(path...)
		if !ok || !nativeReplacementMatches(f,v) { return nil, fmt.Errorf("sort key mismatch") }
		rows[i] = nativeSortRow{o,v}
	}
	for i:=1; i<len(l.items); i++ {
		row := rows[i]
		j := i
		for j>0 {
			if err := collectionTick(ctx, charge); err != nil { return nil, err }
			var before bool
			switch k := row.key.(type) {
			case int64:
				prev := rows[j-1].key.(int64)
				if descending { before = k > prev } else { before = k < prev }
			case string:
				prev := rows[j-1].key.(string)
				if descending { before = k > prev } else { before = k < prev }
			}
			if !before { break }
			rows[j] = rows[j-1]
			j--
		}
		rows[j] = row
	}
	var items [maxObjectListItems]*nativeObject
	for i := range l.items { items[i] = rows[i].object }
	return newNativeObjectList(ctx, l.schema, items[:len(l.items)], b, charge)
}
