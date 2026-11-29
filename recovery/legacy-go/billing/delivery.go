package billing

import (
 "context"
 "crypto/ed25519"
 "crypto/sha256"
 "errors"
 "fmt"
 "io"
 "net/http"
 "strings"
 "time"
)

const MaxBetaArchive = 16 << 20

// NewBetaDownloadHandler serves one privately provisioned immutable archive.
// The caller must supply an independently pinned digest and a trusted backend.
// Sandbox only; use loopback and shared admission limits, never a public listener.
func NewBetaDownloadHandler(key ed25519.PublicKey, p Policy, backend LicenseBackend, archive []byte, digest [32]byte) (http.Handler,error) {
 if len(key)!=ed25519.PublicKeySize || p.LiveMode || !stripeID(p.PriceID,"price_") || backend==nil || len(archive)==0 || len(archive)>MaxBetaArchive {return nil,errors.New("invalid beta delivery configuration")}
 data:=append([]byte(nil),archive...)
 if sha256.Sum256(data)!=digest{return nil,errors.New("invalid beta delivery digest")}
 pub:=append(ed25519.PublicKey(nil),key...)
 slots:=make(chan struct{},4)
 return http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){
  w.Header().Set("Cache-Control","no-store")
  w.Header().Set("X-Content-Type-Options","nosniff")
  if r.URL.Path!="/v1/download"||r.URL.RawQuery!=""{http.Error(w,"not found",404);return}
  if r.Method!=http.MethodGet{w.Header().Set("Allow","GET");http.Error(w,"method not allowed",405);return}
  if r.ContentLength!=0||len(r.TransferEncoding)!=0||r.Header.Get("Range")!=""{http.Error(w,"invalid request",400);return}
  if r.Body!=nil{b,e:=io.ReadAll(io.LimitReader(r.Body,1));if e!=nil||len(b)!=0{http.Error(w,"invalid request",400);return}}
  a,l:=r.Header.Values("Authorization"),r.Header.Values("X-Aevrix-License")
  if len(a)!=1||len(l)!=1{http.Error(w,"unauthorized",401);return}
  token,ok:=strings.CutPrefix(a[0],"Bearer ")
  if !ok||len(token)==0||len(token)>2048||strings.ContainsAny(token," \t\r\n,") {http.Error(w,"unauthorized",401);return}
  select{case slots<-struct{}{}:defer func(){<-slots}();default:http.Error(w,"busy",503);return}
  ctx,cancel:=context.WithTimeout(r.Context(),5*time.Second);defer cancel()
  customer,e:=backend.Authenticate(ctx,token)
  if e!=nil||ctx.Err()!=nil{http.Error(w,"unauthorized",401);return}
  claims,e:=VerifyLicense(pub,p,customer,l[0],time.Now());if e!=nil{http.Error(w,"not entitled",403);return}
  s,i,e:=backend.Lookup(ctx,customer);if e!=nil||ctx.Err()!=nil{http.Error(w,"temporarily unavailable",503);return}
  now:=time.Now();ent,e:=EvaluateWithInvoice(p,s,i,customer,now)
  if e!=nil||ent.SubscriptionID!=claims.SubscriptionID||now.Unix()>=claims.ExpiresAt||ctx.Err()!=nil{http.Error(w,"not entitled",403);return}
  w.Header().Set("Content-Type","application/zip")
  w.Header().Set("Content-Disposition",`attachment; filename="aevrix-professional-beta.zip"`)
  w.Header().Set("Content-Length",fmt.Sprint(len(data)))
  w.Header().Set("X-Archive-SHA256",fmt.Sprintf("%x",digest))
  _,_=w.Write(data)
 }),nil
}
