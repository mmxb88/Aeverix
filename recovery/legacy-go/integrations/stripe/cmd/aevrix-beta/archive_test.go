package main

import (
 "crypto/sha256"
 "encoding/hex"
 "os"
 "path/filepath"
 "testing"

 "github.com/mmxb8/Aevrix/billing"
)

func TestReadArchive(t *testing.T){
 dir:=t.TempDir()
 path:=filepath.Join(dir,"test.zip")
 data:=[]byte("synthetic archive")
 if err:=os.WriteFile(path,data,0600);err!=nil{t.Fatal(err)}
 digest:=sha256.Sum256(data)
 hexDigest:=hex.EncodeToString(digest[:])
 got,d,err:=readArchive(path,hexDigest)
 if err!=nil||string(got)!=string(data)||d!=digest{t.Fatal("valid file rejected")}
 empty:=filepath.Join(dir,"empty")
 if err:=os.WriteFile(empty,nil,0600);err!=nil{t.Fatal(err)}
 large:=filepath.Join(dir,"large")
 f,err:=os.Create(large);if err!=nil{t.Fatal(err)}
 if err=f.Truncate(billing.MaxBetaArchive+1);err!=nil{f.Close();t.Fatal(err)}
 if err=f.Close();err!=nil{t.Fatal(err)}
 for _,tc:=range []struct{name,path,digest string}{
  {"missing path","",hexDigest},
  {"missing digest",path,""},
  {"invalid digest",path,"not hex"},
  {"directory",dir,hexDigest},
  {"missing file",filepath.Join(dir,"missing"),hexDigest},
  {"empty file",empty,hexDigest},
  {"oversized file",large,hexDigest},
 }{t.Run(tc.name,func(t *testing.T){if data,_,err:=readArchive(tc.path,tc.digest);err==nil||data!=nil{t.Fatal("invalid file accepted")}})}
}
