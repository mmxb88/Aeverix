package billing

import (
 "crypto/ed25519"
 "encoding/hex"
 "encoding/json"
 "errors"
 "io"
 "net/http"
 "strings"
 "time"
)

// NewBetaServer is loopback-only. It is not an internet-facing service.
// Provision a private 32-byte seed and unique random invitation tokens outside Git.
func NewBetaServer(seedHex, priceID, bindingsJSON string, lookup BetaLookup) (*http.Server,error) {
 deny:=func()(*http.Server,error){return nil,errors.New("invalid beta server configuration")}
 seed,err:=hex.DecodeString(seedHex)
 if err!=nil||len(seed)!=ed25519.SeedSize||!stripeID(priceID,"price_")||len(bindingsJSON)>256*1024{return deny()}
 var rows []struct { Digest string `json:"token_sha256"`; Customer string `json:"customer_id"`; Subscription string `json:"subscription_id"` }
 dec:=json.NewDecoder(strings.NewReader(bindingsJSON));dec.DisallowUnknownFields()
 if dec.Decode(&rows)!=nil||len(rows)==0||len(rows)>1000{return deny()}
 if err:=dec.Decode(new(any));err!=io.EOF{return deny()}
 bindings:=make([]BetaBinding,0,len(rows))
 for _,r:=range rows { raw,err:=hex.DecodeString(r.Digest);if err!=nil||len(raw)!=32{return deny()};var digest [32]byte;copy(digest[:],raw);bindings=append(bindings,BetaBinding{digest,r.Customer,r.Subscription}) }
 backend,err:=NewBetaBackend(bindings,lookup);if err!=nil{return deny()}
 handler,err:=NewLicenseHandler(ed25519.NewKeyFromSeed(seed),Policy{PriceID:priceID,LiveMode:false},backend);if err!=nil{return deny()}
 slots:=make(chan struct{},4)
 mux:=http.NewServeMux()
 mux.HandleFunc("/healthz",func(w http.ResponseWriter,r *http.Request){w.Header().Set("Cache-Control","no-store");if r.Method!=http.MethodGet||r.URL.RawQuery!=""{http.Error(w,"invalid request",400);return};w.WriteHeader(http.StatusNoContent)})
 mux.Handle("/v1/license",http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){select{case slots<-struct{}{}:defer func(){<-slots}();default:w.Header().Set("Cache-Control","no-store");http.Error(w,"busy",503);return};handler.ServeHTTP(w,r)}))
 return &http.Server{Addr:"127.0.0.1:8787",Handler:mux,ReadHeaderTimeout:2*time.Second,ReadTimeout:3*time.Second,WriteTimeout:8*time.Second,IdleTimeout:15*time.Second,MaxHeaderBytes:8192},nil
}
