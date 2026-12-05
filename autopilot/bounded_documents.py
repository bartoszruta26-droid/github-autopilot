"""AP-115 bounded ZIP inventory; no extraction, no document code execution."""
from dataclasses import dataclass
import hashlib
import io
import re
import stat
import struct
import unicodedata
import zipfile
import zlib

@dataclass(frozen=True)
class ArchiveLimits:
    archive_bytes:int=16*1024*1024
    entries:int=2048
    entry_bytes:int=4*1024*1024
    total_bytes:int=32*1024*1024
    def __post_init__(self):
        for value,ceiling in ((self.archive_bytes,16*1024*1024),(self.entries,2048),
                              (self.entry_bytes,4*1024*1024),(self.total_bytes,32*1024*1024)):
            if type(value) is not int or not 1<=value<=ceiling:
                raise ValueError("Invalid archive limit")

_RESERVED=re.compile(r"(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])",re.I)


def _path(info):
    raw=info.orig_filename
    if not raw or len(raw)>1024 or any(ord(c)<32 or ord(c)==127 for c in raw) or "\\" in raw or ":" in raw:
        raise ValueError("Unsafe ZIP path")
    name=raw[:-1] if info.is_dir() else raw
    parts=name.split("/")
    if any(not p or p in (".","..") or p.endswith((" ",".")) for p in parts):
        raise ValueError("Unsafe ZIP component")
    if any(any(c in '<>"|?*' for c in p) or _RESERVED.fullmatch(p.split(".",1)[0].rstrip(" ")) for p in parts):
        raise ValueError("Nonportable ZIP component")
    return name,unicodedata.normalize("NFC",name).casefold()

def _preflight_directory(raw,limits):
    """Bound the actual central-directory record count before ZipFile allocates.

    This deliberately supports ordinary single-disk ZIP only, with an exact
    central directory followed by EOCD and its bounded optional comment.
    ZIP64, concatenated/embedded ZIP and split archives are outside this
    inventory contract; no extraction or general-purpose ZIP repair.
    """
    end=raw.rfind(b"PK\x05\x06",max(0,len(raw)-65557))
    if end<0 or end+22>len(raw):
        raise ValueError("Missing complete ZIP end record")
    _,disk,central_disk,on_disk,count,size,start,comment=struct.unpack_from("<4s4H2IH",raw,end)
    if (disk or central_disk or on_disk!=count or count>limits.entries or
            count==0xffff or size==0xffffffff or start==0xffffffff or
            end+22+comment!=len(raw) or start+size!=end):
        raise ValueError("Unsupported or unbounded ZIP central directory")
    cursor=start
    actual=0
    while cursor<end:
        actual+=1
        if actual>limits.entries or cursor+46>end or raw[cursor:cursor+4]!=b"PK\x01\x02":
            raise ValueError("Invalid or excessive central-directory records")
        compressed,expanded=struct.unpack_from("<II",raw,cursor+20)
        name_len,extra_len,comment_len,entry_disk=struct.unpack_from("<4H",raw,cursor+28)
        local_offset=struct.unpack_from("<I",raw,cursor+42)[0]
        if (entry_disk or not name_len or local_offset>=start or
                compressed==0xffffffff or expanded==0xffffffff):
            raise ValueError("Unsupported central-directory entry")
        cursor+=46+name_len+extra_len+comment_len
        if cursor>end:
            raise ValueError("Truncated central-directory entry")
    if cursor!=end or actual!=count:
        raise ValueError("ZIP central-directory count mismatch")
    return actual,start


def _local_payload(raw, info, boundary):
    """Hash the physical stored/deflated stream, not a truncated ZipExtFile prefix."""
    off=info.header_offset
    if not 0<=off<=len(raw)-30 or raw[off:off+4]!=b"PK\x03\x04":
        raise ValueError("Invalid local ZIP header")
    flags,method=struct.unpack_from("<HH",raw,off+6)
    if flags!=info.flag_bits or method!=info.compress_type:
        raise ValueError("Local ZIP flags or method mismatch")
    name_len,extra_len=struct.unpack_from("<HH",raw,off+26)
    start=off+30+name_len+extra_len
    end=start+info.compress_size
    if not 0<=start<=end<=boundary<=len(raw):
        raise ValueError("Invalid physical ZIP payload bounds")
    crc,compressed,expanded=struct.unpack_from("<III",raw,off+14)
    expected=(info.CRC,info.compress_size,info.file_size)
    if flags&8:
        # The restricted ordinary ZIP envelope supports both descriptor forms.
        # The next physical record fixes the length, so a CRC equal to the
        # optional signature cannot make the descriptor ambiguous.
        if any(value not in (0,wanted) for value,wanted in zip(
                (crc,compressed,expanded),expected)):
            raise ValueError("Local ZIP descriptor metadata mismatch")
        if boundary-end==16 and raw[end:end+4]==b"PK\x07\x08":
            descriptor=struct.unpack_from("<III",raw,end+4)
        elif boundary-end==12:
            descriptor=struct.unpack_from("<III",raw,end)
        else:
            raise ValueError("Invalid ZIP data descriptor extent")
        if descriptor!=expected:
            raise ValueError("ZIP data descriptor mismatch")
    elif (crc,compressed,expanded)!=expected or end!=boundary:
        raise ValueError("Local ZIP metadata or extent mismatch")
    return start,end


def _exact_payload(raw, info, span):
    """Hash the bounded physical stored/deflated stream."""
    start,end=span
    method=info.compress_type
    digest=hashlib.sha256()
    crc=0
    count=0

    def consume(block):
        nonlocal crc,count
        count+=len(block)
        if count>info.file_size:
            raise ValueError("Physical ZIP expansion exceeds declared size")
        digest.update(block)
        crc=zlib.crc32(block,crc)

    view=memoryview(raw)
    if method==zipfile.ZIP_STORED:
        if info.compress_size!=info.file_size:
            raise ValueError("Stored ZIP size mismatch")
        consume(view[start:end])
    else:
        decoder=zlib.decompressobj(-zlib.MAX_WBITS)
        for pos in range(start,end,65536):
            if decoder.eof:
                raise ValueError("Data after DEFLATE stream")
            block=decoder.decompress(view[pos:min(pos+65536,end)],info.file_size-count+1)
            consume(block)
            if decoder.unused_data or decoder.unconsumed_tail:
                raise ValueError("Trailing or overlong DEFLATE stream")
        if not decoder.eof:
            raise ValueError("Incomplete DEFLATE stream")
    if count!=info.file_size or crc!=info.CRC:
        raise ValueError("Physical ZIP size or CRC mismatch")
    return count,digest.hexdigest()


def inspect_zip(raw,*,limits=ArchiveLimits()):
    """Return deterministic per-file length and SHA-256, never extract paths.

    Accept only stored/deflated regular files and directory entries.
    Bound compressed input before ZIP parsing, declared and streamed output.
    This is inventory, not semantic DOCX/PDF validation or a sandbox.
    """
    if type(raw) is not bytes or not isinstance(limits,ArchiveLimits) or not 1<=len(raw)<=limits.archive_bytes:
        raise ValueError("Invalid bounded ZIP input")
    preflight_count,central_offset=_preflight_directory(raw,limits)
    out={}
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            infos=z.infolist()
            if len(infos)!=preflight_count or len(infos)>limits.entries:
                raise ValueError("Too many entries")
            # Component trie avoids quadratic storage of complete prefixes.
            # Node = [original spelling, child mapping, explicit entry kind].
            root={}
            declared=0
            validated=[]
            for info in infos:
                name,key=_path(info)
                children=root
                parts=name.split("/")
                for index,component in enumerate(parts):
                    normalized=unicodedata.normalize("NFC",component).casefold()
                    node=children.setdefault(normalized,[component,{},None])
                    if node[0]!=component:
                        raise ValueError("Ambiguous directory spelling")
                    final=index==len(parts)-1
                    if final:
                        if node[2] is not None:
                            raise ValueError("Duplicate or ambiguous path")
                        if not info.is_dir() and node[1]:
                            raise ValueError("File-directory collision")
                        node[2]="directory" if info.is_dir() else "file"
                    elif node[2]=="file":
                        raise ValueError("File-directory collision")
                    children=node[1]
                mode=stat.S_IFMT(info.external_attr>>16) if info.create_system==3 else 0
                expected=stat.S_IFDIR if info.is_dir() else stat.S_IFREG
                if mode not in (0,expected) or info.flag_bits&1 or info.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED):
                    raise ValueError("Unsupported ZIP entry")
                if not 0<=info.file_size<=limits.entry_bytes or (info.is_dir() and info.file_size):
                    raise ValueError("Invalid entry size")
                declared+=info.file_size
                if declared>limits.total_bytes:
                    raise ValueError("Total expanded size exceeds limit")
                validated.append((info,name,key))
            # Every byte before the central directory belongs to a known
            # local record. Reject prefixes, hidden gaps, repeated offsets,
            # overlapping records and unaccounted local entries.
            physical=sorted(infos,key=lambda i:i.header_offset)
            if (physical and physical[0].header_offset!=0) or (not physical and central_offset!=0):
                raise ValueError("Unexpected ZIP prefix")
            spans={}
            for index,info in enumerate(physical):
                boundary=physical[index+1].header_offset if index+1<len(physical) else central_offset
                spans[info.header_offset]=_local_payload(raw,info,boundary)
            actual=0
            for info,name,_ in validated:
                # ZipFile still validates the local filename and overlap; it
                # is not trusted to prove full decompressed length or stream EOF.
                with z.open(info,"r"):
                    count,digest=_exact_payload(raw,info,spans[info.header_offset])
                actual+=count
                if count>limits.entry_bytes or actual>limits.total_bytes:
                    raise ValueError("Expanded size exceeds contract")
                if not info.is_dir():
                    out[name]={"bytes":count,"sha256":digest}
    except (zipfile.BadZipFile,RuntimeError,NotImplementedError,EOFError,OSError,zlib.error) as exc:
        raise ValueError("Invalid ZIP archive") from exc
    return dict(sorted(out.items()))
