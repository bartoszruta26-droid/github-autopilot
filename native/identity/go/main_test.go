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
