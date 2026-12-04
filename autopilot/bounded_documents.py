"""AP-115 bounded ZIP inventory; no extraction, no document code execution."""
from dataclasses import dataclass
import hashlib
import io
import stat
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

def _path(info):
    raw=info.orig_filename
    if not raw or len(raw)>1024 or any(ord(c)<32 or ord(c)==127 for c in raw) or "\\" in raw or ":" in raw:
        raise ValueError("Unsafe ZIP path")
    name=raw[:-1] if info.is_dir() else raw
    parts=name.split("/")
    if any(not p or p in (".","..") or p.endswith((" ",".")) for p in parts):
        raise ValueError("Unsafe ZIP component")
    return name,unicodedata.normalize("NFC",name).casefold()

def inspect_zip(raw,*,limits=ArchiveLimits()):
    """Return deterministic per-file length and SHA-256, never extract paths.

    Accept only stored/deflated regular files and directory entries.
    Bound compressed input before ZIP parsing, declared and streamed output.
    This is inventory, not semantic DOCX/PDF validation or a sandbox.
    """
    if type(raw) is not bytes or not isinstance(limits,ArchiveLimits) or not 1<=len(raw)<=limits.archive_bytes:
        raise ValueError("Invalid bounded ZIP input")
    out={}
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            infos=z.infolist()
            if len(infos)>limits.entries:
                raise ValueError("Too many entries")
            seen={}
            spellings={}
            files=set()
            declared=0
            validated=[]
            for info in infos:
                name,key=_path(info)
                if key in seen:
                    raise ValueError("Duplicate or ambiguous path")
                seen[key]=info.is_dir()
                # Include implicit directory prefixes, not just complete names.
                # A/x and a/y are distinct entries but ambiguous directories.
                raw_prefix=normalized_prefix=""
                for component in name.split("/"):
                    raw_prefix+=("/" if raw_prefix else "")+component
                    normalized_prefix+=("/" if normalized_prefix else "")+unicodedata.normalize("NFC",component).casefold()
                    previous=spellings.setdefault(normalized_prefix,raw_prefix)
                    if previous!=raw_prefix:
                        raise ValueError("Ambiguous directory spelling")
                mode=stat.S_IFMT(info.external_attr>>16) if info.create_system==3 else 0
                expected=stat.S_IFDIR if info.is_dir() else stat.S_IFREG
                if mode not in (0,expected) or info.flag_bits&1 or info.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED):
                    raise ValueError("Unsupported ZIP entry")
                if not 0<=info.file_size<=limits.entry_bytes or (info.is_dir() and info.file_size):
                    raise ValueError("Invalid entry size")
                declared+=info.file_size
                if declared>limits.total_bytes:
                    raise ValueError("Total expanded size exceeds limit")
                if not info.is_dir(): files.add(key)
                validated.append((info,name,key))
            for _,_,key in validated:
                parts=key.split("/")
                if any("/".join(parts[:i]) in files for i in range(1,len(parts))):
                    raise ValueError("File-directory collision")
            actual=0
            for info,name,_ in validated:
                digest=hashlib.sha256()
                count=0
                with z.open(info,"r") as stream:
                    while True:
                        block=stream.read(65536)
                        if not block: break
                        count+=len(block);actual+=len(block)
                        if count>info.file_size or count>limits.entry_bytes or actual>limits.total_bytes:
                            raise ValueError("Expanded size exceeds contract")
                        digest.update(block)
                if count!=info.file_size:
                    raise ValueError("ZIP size mismatch")
                if not info.is_dir():
                    out[name]={"bytes":count,"sha256":digest.hexdigest()}
    except (zipfile.BadZipFile,RuntimeError,NotImplementedError,EOFError,OSError,zlib.error) as exc:
        raise ValueError("Invalid ZIP archive") from exc
    return dict(sorted(out.items()))
