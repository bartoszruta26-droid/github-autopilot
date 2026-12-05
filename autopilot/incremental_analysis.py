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
        # AST creation alone does not check all scope and compiler constraints.
        compile(tree,path,"exec",dont_inherit=True)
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

def dependency_graph(repository, head, indices, *, expected_paths, inventory_complete, external_roots=()):
    """Build conservative root-layout import edges from caller-verified indices.

    Namespace/package layout, unresolved imports and dynamic imports may
    require a full fallback. This cannot prove runtime dependency completeness.
    """
    repo,_,_=immutable_read_key(repository,head,"README.md")
    if type(inventory_complete) is not bool:
        raise ValueError("Explicit inventory completeness required")
    if not isinstance(indices,(tuple,list)) or not isinstance(expected_paths,(tuple,list)):
        raise ValueError("Expected index and inventory lists")
    if not isinstance(external_roots,(tuple,list)) or any(not isinstance(x,str) or not x.isidentifier() for x in external_roots):
        raise ValueError("Expected reviewed external module roots")
    expected=set(expected_paths)
    if len(expected)!=len(expected_paths):
        raise ValueError("Duplicate expected path")
    for path in expected:
        immutable_read_key(repo,head,path)
        if not path.endswith(".py") or _excluded(path):
            raise ValueError("Invalid expected Python path")
    modules,by_path,issues={}, {}, set()
    for row in indices:
        if not isinstance(row,dict) or row.get("repository")!=repo or row.get("head")!=head:
            raise ValueError("Foreign or stale index")
        path=row["path"]
        if path not in expected or path in by_path:
            raise ValueError("Unexpected or duplicate index")
        immutable_read_key(repo,row["blobSha"],path)
        parts=path[:-3].split("/")
        if parts[-1]=="__init__":
            parts.pop()
        if not parts or any(not part.isidentifier() for part in parts):
            issues.add("UNSUPPORTED_LAYOUT")
        module=".".join(parts)
        if module in modules:
            issues.add("AMBIGUOUS_MODULE")
        modules[module]=path
        by_path[path]=(module,row)
        if row.get("complete") is not True:
            issues.add("INCOMPLETE_INDEX")
    if not inventory_complete or set(by_path)!=expected:
        issues.add("INCOMPLETE_INVENTORY")
    edges={path:set() for path in by_path}
    local_roots={name.split(".")[0] for name in modules}
    if local_roots & set(external_roots):
        issues.add("AMBIGUOUS_EXTERNAL_ROOT")
    for path,(module,row) in by_path.items():
        def attach(name):
            parts=name.split(".")
            for i in range(1,len(parts)+1):
                target=modules.get(".".join(parts[:i]))
                if target is not None and target!=path:
                    edges[path].add(target)
        attach(module)
        for item in row["imports"]:
            name=item["module"]
            level=item["level"]
            if level:
                package=module.split(".") if path.endswith("/__init__.py") else module.split(".")[:-1]
                if not package or level>len(package):
                    issues.add("UNRESOLVED_RELATIVE_IMPORT")
                    continue
                name=".".join(package[:len(package)-level+1]+([name] if name else []))
            if name in modules:
                attach(name)
            elif name.split(".")[0] not in external_roots:
                issues.add("UNRESOLVED_IMPORT")
            for imported in item["names"]:
                child=name+"."+imported
                if child in modules:
                    attach(child)
    return {"repository":repo,"head":head,"complete":not issues,
            "issues":sorted(issues),"edges":{k:sorted(v) for k,v in sorted(edges.items())},
            "blobs":{p:row["blobSha"] for p,(_,row) in sorted(by_path.items())}}

def impacted_paths(graph, changed_paths):
    """Return reverse transitive impact; unknown/deleted paths require full analysis."""
    if not isinstance(changed_paths,(list,tuple)) or len(set(changed_paths))!=len(changed_paths):
        raise ValueError("Expected distinct changed paths")
    if not isinstance(graph,dict) or graph.get("complete") is not True:
        return {"action":"FULL_FALLBACK","paths":[],"reason":"GRAPH_INCOMPLETE"}
    edges=graph["edges"]
    if any(path not in edges for path in changed_paths):
        return {"action":"FULL_FALLBACK","paths":[],"reason":"CHANGE_OUTSIDE_GRAPH"}
    reverse={path:set() for path in edges}
    for path,deps in edges.items():
        for dep in deps:
            if dep not in reverse:
                return {"action":"FULL_FALLBACK","paths":[],"reason":"GRAPH_EDGE_MISSING"}
            reverse[dep].add(path)
    affected=set(changed_paths)
    pending=list(changed_paths)
    while pending:
        for dependent in reverse[pending.pop()]:
            if dependent not in affected:
                affected.add(dependent)
                pending.append(dependent)
    return {"action":"ADVISORY_IMPACT","paths":sorted(affected),"reason":None}

def compare_impact(before, after, changed_paths, *, change_complete):
    """Union old/new reverse dependency impacts; missing inventory is not safe."""
    if type(change_complete) is not bool:
        raise ValueError("Explicit change completeness required")
    if (not change_complete or before.get("repository")!=after.get("repository")
            or before.get("head")==after.get("head")):
        return {"action":"FULL_FALLBACK","paths":[],"reason":"CHANGE_SCOPE_UNCONFIRMED"}
    if not isinstance(changed_paths,(list,tuple)) or len(set(changed_paths))!=len(changed_paths):
        raise ValueError("Expected distinct changed paths")
    old_blobs,new_blobs=before.get("blobs"),after.get("blobs")
    if (not isinstance(old_blobs,dict) or not isinstance(new_blobs,dict)
            or set(old_blobs)!=set(before.get("edges",{}))
            or set(new_blobs)!=set(after.get("edges",{}))):
        return {"action":"FULL_FALLBACK","paths":[],"reason":"GRAPH_BLOB_INVENTORY_MISSING"}
    for graph,blobs in ((before,old_blobs),(after,new_blobs)):
        try:
            for path,digest in blobs.items():
                immutable_read_key(graph["repository"],graph["head"],path)
                immutable_read_key(graph["repository"],digest,path)
        except (ValueError,TypeError,KeyError):
            return {"action":"FULL_FALLBACK","paths":[],"reason":"GRAPH_BLOB_IDENTITY_INVALID"}
    # A stable blob inventory does not imply stable resolution. A changed
    # edge (e.g. external-root review) must be included in the impact analysis.
    actual={p for p in set(old_blobs)|set(new_blobs) if old_blobs.get(p)!=new_blobs.get(p)}
    actual.update(p for p in set(before["edges"])|set(after["edges"])
                  if before["edges"].get(p)!=after["edges"].get(p))
    if not actual<=set(changed_paths):
        return {"action":"FULL_FALLBACK","paths":[],"reason":"CHANGE_INVENTORY_INCOMPLETE"}
    a,b=impacted_paths(before,changed_paths),impacted_paths(after,changed_paths)
    if a["action"]!="ADVISORY_IMPACT" or b["action"]!="ADVISORY_IMPACT":
        return {"action":"FULL_FALLBACK","paths":[],"reason":"GRAPH_COMPARISON_INCOMPLETE"}
    return {"action":"ADVISORY_IMPACT","paths":sorted(set(a["paths"])|set(b["paths"])),
            "reason":None}
