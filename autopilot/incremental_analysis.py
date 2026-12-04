"""Conservative Python source indexing, not execution or a proof of test coverage."""
import ast
from autopilot.bootstrap import immutable_read_key
from autopilot.immutable_cache import git_blob_sha
from autopilot.repo_map import _excluded


def index_python(repository, head, path, *, data, blob_sha, authorized):
    if type(authorized) is not bool:
        raise ValueError("Explicit authorization observation required")
    if not authorized:
        raise PermissionError("Source indexing not authorized")
    repo,_,_=immutable_read_key(repository,head,path)
    if _excluded(path) or not path.endswith(".py"):
        raise ValueError("Expected allowed Python source path")
    if not isinstance(data,bytes) or len(data)>2*1024*1024 or git_blob_sha(data)!=blob_sha:
        raise ValueError("Unverified or oversized source")
    try:
        tree=ast.parse(data,filename=path)
    except (SyntaxError,ValueError,RecursionError):
        return {"repository":repo,"head":head,"path":path,"blobSha":blob_sha,
                "complete":False,"reason":"PARSE_FAILED","imports":[],"symbols":[]}
    imports,symbols,uncertain=[],[],False
    for node in ast.walk(tree):
        if isinstance(node,ast.Import):
            imports.extend({"module":alias.name,"level":0,"names":[]} for alias in node.names)
        elif isinstance(node,ast.ImportFrom):
            imports.append({"module":node.module or "","level":node.level,
                            "names":sorted(alias.name for alias in node.names)})
            uncertain |= any(alias.name=="*" for alias in node.names)
        elif isinstance(node,ast.Call):
            fn=node.func
            uncertain |= (isinstance(fn,ast.Name) and fn.id in ("__import__","eval","exec","getattr")
                          or isinstance(fn,ast.Attribute) and fn.attr in ("import_module","exec_module"))
    for node in tree.body:
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
            symbols.append({"name":node.name,"line":node.lineno,"kind":type(node).__name__})
    return {"repository":repo,"head":head,"path":path,"blobSha":blob_sha,
            "complete":not uncertain,"reason":"DYNAMIC_OR_WILDCARD" if uncertain else None,
            "imports":imports,"symbols":symbols}
