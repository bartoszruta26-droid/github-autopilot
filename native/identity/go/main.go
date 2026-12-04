// AP-110 experimental Go APNC1 CLI, standard library only; not a host service.
package main

import (
 "bytes"
 "errors"
 "fmt"
 "io"
 "os"
 "strconv"
 "strings"
 "time"
 "unicode/utf8"
)

const magic = "APNC1\n"
const maxInput = 1024*1024
const maxRows = 10000
var invalid = errors.New("invalid APNC1 frame")

func component(s string) bool { return s!="" && s!="." && s!=".." }
func repoComponent(s string) bool {
 if !component(s) {return false}
 for i:=0;i<len(s);i++ {
  c:=s[i]
  if !(c>='a'&&c<='z'||c>='A'&&c<='Z'||c>='0'&&c<='9'||c=='_'||c=='.'||c=='-'){return false}
 }
 return true
}
func canonicalize(frame []byte,reuse bool)([]byte,error){
 if len(frame)>maxInput || !bytes.HasPrefix(frame,[]byte(magic)){return nil,invalid}
 body:=frame[len(magic):]
 if len(body)>0&&body[len(body)-1]!='\n'||bytes.Count(body,[]byte{'\n'})>maxRows{return nil,invalid}
 out:=[]byte(magic)
 if len(body)==0{return out,nil}
 seen:=make(map[string]struct{})
 validated:=make(map[string]struct{})
 for _,raw:=range bytes.Split(body[:len(body)-1],[]byte{'\n'}){
  line:=string(raw)
  if reuse {if _,ok:=validated[line];ok{continue}}
  if !utf8.Valid(raw){return nil,invalid}
  parts:=strings.Split(line,"\t")
  if len(parts)!=3{return nil,invalid}
  repo,sha,path:=parts[0],parts[1],parts[2]
  names:=strings.Split(repo,"/")
  if len(names)!=2||!repoComponent(names[0])||!repoComponent(names[1])||len(sha)!=40{return nil,invalid}
  for i:=0;i<len(sha);i++{c:=sha[i];if !(c>='0'&&c<='9'||c>='a'&&c<='f'){return nil,invalid}}
  for _,p:=range strings.Split(path,"/"){if !component(p){return nil,invalid}}
  for _,c:=range path{if c<32||c==127||c=='\\'{return nil,invalid}}
  if reuse{validated[line]=struct{}{}}
  key:=strings.ToLower(repo)+"\t"+sha+"\t"+path+"\n"
  if _,ok:=seen[key];!ok{seen[key]=struct{}{};out=append(out,key...)}
 }
 return out,nil
}
func main(){
 reuse:=false
 loops:=0
 args:=os.Args[1:]
 for i:=0;i<len(args);i++{
  if args[i]=="--memoized"&&!reuse{reuse=true
  }else if args[i]=="--kernel"&&loops==0&&i+1<len(args){
   i++;n,e:=strconv.Atoi(args[i]);if e!=nil||n<1||n>1000{os.Exit(2)};loops=n
  }else{os.Exit(2)}
 }
 frame,err:=io.ReadAll(io.LimitReader(os.Stdin,maxInput+1));if err!=nil{os.Exit(3)}
 out,err:=canonicalize(frame,reuse);if err!=nil{os.Exit(2)}
 if loops>0{
  start:=time.Now()
  for i:=0;i<loops;i++{v,e:=canonicalize(frame,reuse);if e!=nil||!bytes.Equal(v,out){os.Exit(3)}}
  fmt.Fprintln(os.Stderr,time.Since(start).Nanoseconds())
 }
 if _,err=os.Stdout.Write(out);err!=nil{os.Exit(3)}
}
