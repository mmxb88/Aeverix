package core

import (
	"context"
	"errors"
	"strings"
	"sync"
	"testing"
)

func TestNativeObjectPrivateOutputExact(t *testing.T) {
	in:=nativeBindingFixture(t)
	s:=schemaMust(t,nativeObjectSchemaField{"amount","int",nil})
	output:=nativeObjectOutput{"result",s}
	src:="let result = input_order.invoice; emit 7;"
	wire:="{\"type\":\"object\",\"fields\":{\"amount\":{\"type\":\"int\",\"int\":\"42\"}}}"
	limits:=DefaultLimits(8)
	limits.OutputBytes=len(wire)+2
	want:=nativeObjectOutputResult{Result{"7\n",8},wire}
	for _,engine:=range []string{"reference","bytecode"}{
		got,e:=runNativeObjectWithOutput(context.Background(),src,in,limits,Permissions{AllowEmit:true},4,24,engine,output)
		if e!=nil||got!=want{t.Fatal(engine,got,e,want)}
		for _,l:=range []Limits{{7,limits.OutputBytes,MaxListElements},{8,limits.OutputBytes-1,MaxListElements}} {
			if got,e:=runNativeObjectWithOutput(context.Background(),src,in,l,Permissions{AllowEmit:true},4,24,engine,output);got!=(nativeObjectOutputResult{})||e==nil{t.Fatal(engine,l,got,e)}
		}
		// Legacy binding result still uses its original fuel and output.
		plain,e:=runNativeObjectBindings(context.Background(),src,in,DefaultLimits(6),Permissions{AllowEmit:true},4,24,engine)
		if e!=nil||plain!=(Result{"7\n",6}){t.Fatal(plain,e)}
	}
}

func TestNativeObjectPrivateOutputAuthorization(t *testing.T) {
	in:=nativeBindingFixture(t)
	s:=schemaMust(t,nativeObjectSchemaField{"amount","int",nil})
	src:="let result = input_order.invoice;"
	for _,engine:=range []string{"reference","bytecode"}{
		got,e:=runNativeObjectWithOutput(context.Background(),src,in,DefaultLimits(100),Permissions{},4,24,engine,nativeObjectOutput{"result",s})
		if got!=(nativeObjectOutputResult{})||!errors.Is(e,ErrPermission){t.Fatal(engine,got,e)}
		for _,tc:=range []struct{src,name string;schema *nativeObjectSchema}{
			{src,"missing",s},{src,"result",nil},{src,"result",schemaMust(t,nativeObjectSchemaField{"amount","string",nil})},
			{"let result = 42;","result",s},
			{"if true { let result = input_order.invoice; }","result",s},
		}{
			got,e:=runNativeObjectWithOutput(context.Background(),tc.src,in,DefaultLimits(100),Permissions{AllowEmit:true},4,24,engine,nativeObjectOutput{tc.name,tc.schema})
			if got!=(nativeObjectOutputResult{})||e==nil||!strings.Contains(e.Error(),"output schema mismatch"){t.Fatal(engine,tc,got,e)}
		}
		// Public object emit must remain rejected.
		if _,e:=runNativeObjectBindings(context.Background(),"emit input_order;",in,DefaultLimits(100),Permissions{AllowEmit:true},4,24,engine);e==nil{t.Fatal("object emit enabled")}
	}
}

func TestNativeObjectPrivateOutputConstructionAndCancellation(t *testing.T) {
	s:=schemaMust(t,nativeObjectSchemaField{"v","int",nil})
	out:=nativeObjectOutput{"result",s}
	src:="let result = {v:42}; emit 7;"
	wire:="{\"type\":\"object\",\"fields\":{\"v\":{\"type\":\"int\",\"int\":\"42\"}}}"
	for _,engine:=range []string{"reference","bytecode"}{
		got,e:=runNativeObjectWithOutput(context.Background(),src,nil,DefaultLimits(7),Permissions{AllowEmit:true},2,9,engine,out)
		if e!=nil||got!=(nativeObjectOutputResult{Result{"7\n",7},wire}){t.Fatal(engine,got,e)}
		if got,e:=runNativeObjectWithOutput(context.Background(),src,nil,DefaultLimits(7),Permissions{AllowEmit:true},2,8,engine,out);got!=(nativeObjectOutputResult{})||e==nil{t.Fatal(got,e)}
		for _,n:=range []int64{1,4,10,20,40,100}{
			ctx:=newPollingContext(n)
			got,e:=runNativeObjectWithOutput(ctx,"let result = {v:42}; emit 7; repeat 100 { assert true; }",nil,DefaultLimits(1000),Permissions{AllowEmit:true},2,9,engine,out)
			ctx.cancel()
			if got!=(nativeObjectOutputResult{})||!errors.Is(e,context.Canceled){t.Fatal(engine,n,got,e)}
		}
	}
	// Export-stage cancellation, independent of compiler polling.
	o:=objectMust(t,nativeObjectField{"v",int64(42)})
	for n:=int64(1);n<=5;n++{
		ctx:=newPollingContext(n)
		got,e:=finishNativeObjectOutput(ctx,map[string]any{"result":o},Result{"7\n",5},DefaultLimits(7),&out)
		ctx.cancel()
		if got!=(nativeObjectOutputResult{})||!errors.Is(e,context.Canceled){t.Fatal(n,got,e)}
	}
}

func TestNativeObjectPrivateOutputConcurrent(t *testing.T) {
	in:=nativeBindingFixture(t)
	s:=schemaMust(t,nativeObjectSchemaField{"amount","int",nil})
	out:=nativeObjectOutput{"result",s}
	var wg sync.WaitGroup
	for i:=0;i<32;i++{
		wg.Add(1)
		go func(){defer wg.Done();for j:=0;j<10;j++{for _,engine:=range []string{"reference","bytecode"}{
			r,e:=runNativeObjectWithOutput(context.Background(),"let result = input_order.invoice; emit 7;",in,DefaultLimits(8),Permissions{AllowEmit:true},4,24,engine,out)
			if e!=nil||r.scalar!=(Result{"7\n",8})||!strings.Contains(r.wire,"\"int\":\"42\""){t.Error(engine,r,e);return}
		}}}()
	}
	wg.Wait()
}
