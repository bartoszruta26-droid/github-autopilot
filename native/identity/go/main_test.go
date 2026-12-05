package main
import("testing";"strings";"bytes")
func TestContract(t *testing.T){
 sha:=strings.Repeat("a",40)
 frame:=[]byte(magic+"Owner/Repo\t"+sha+"\tŁódź.py\nowner/repo\t"+sha+"\tŁódź.py\n")
 want:=[]byte(magic+"owner/repo\t"+sha+"\tŁódź.py\n")
 for _,reuse:=range []bool{false,true}{
  got,e:=canonicalize(frame,reuse);if e!=nil||!bytes.Equal(got,want){t.Fatal("parity")}
  for _,p:=range []string{"","../a","a//b","a\\b","a\x00"}{
   if _,e:=canonicalize([]byte(magic+"a/b\t"+sha+"\t"+p+"\n"),reuse);e==nil{t.Fatal("invalid path accepted")}
  }
 }
}
func TestBounds(t *testing.T){
 for _,frame:=range [][]byte{make([]byte,maxInput+1),[]byte("APNC2\n"),[]byte(magic+"\xff\n"),[]byte(magic+"incomplete")}{
  if _,e:=canonicalize(frame,true);e==nil{t.Fatal("invalid frame accepted")}
 }
}

 
// Pure reference invariants; Python differential comparison remains a separate gate.
func FuzzCanonicalize(f *testing.F) {
 sha:=strings.Repeat("a",40)
 for _,seed:=range [][]byte{
  []byte(magic), []byte(magic+"Owner/Repo\t"+sha+"\tŁódź.py\nowner/repo\t"+sha+"\tŁódź.py\n"),
  []byte(magic+"a/b\t"+sha+"\ta/../b\n"), []byte(magic+"\xff\n"),
  []byte(magic+"a/b\t"+sha+"\tx\n"),
  []byte("APNC2\n"),
 } { f.Add(seed) }
 f.Fuzz(func(t *testing.T,frame []byte){
  if len(frame)>maxInput+1 { t.Skip() }
  a,e1:=canonicalize(frame,false)
  b,e2:=canonicalize(frame,true)
  if (e1==nil)!=(e2==nil) {t.Fatal("memoization changed acceptance")}
  if e1!=nil {return}
  if !bytes.Equal(a,b)||len(a)>maxInput||len(a)>len(frame){t.Fatal("memoization or output bound mismatch")}
  again,e:=canonicalize(a,false)
  if e!=nil||!bytes.Equal(again,a){t.Fatal("canonicalization is not idempotent")}
 })
}
