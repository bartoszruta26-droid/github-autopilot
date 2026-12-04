"""Advisory incremental analysis and test planning, never test authorization."""
import ast
from autopilot.bootstrap import immutable_read_key


def python_surface(source, *, max_bytes=1024*1024):
    """Extract imports and top-level symbol names from bounded verified bytes."""
    if type(max_bytes) is not int or max_bytes<1 or not isinstance(source,bytes):
        raise ValueError("Invalid source or limit")
    if len(source)>max_bytes:
        return {"complete":False,"reason":"SOURCE_LIMIT"}
    try:
        tree=ast.parse(source)
    except (SyntaxError,ValueError,RecursionError):
        return {"complete":False,"reason":"PARSE_FAILED"}
    symbols, imports = set(),set()
    dynamic=False
    for node in tree.body:
        if isinstance(node,(ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef)):
            symbols.add(node.name)
    for node in ast.walk(tree):
        if isinstance(node,ast.Import):
            imports.update(x.name for x in node.names)
        elif isinstance(node,ast.ImportFrom):
            imports.add("."*node.level+(node.module or ""))
            dynamic |= node.level>0 or any(n.name=="*" for n in node.names)
        elif isinstance(node,ast.Call):
            target=node.func
            if (isinstance(target,ast.Name) and target.id in ("eval","exec","__import__")
                    or isinstance(target,ast.Attribute) and target.attr in ("import_module",)):
                dynamic=True
    return {"complete":not dynamic,"reason":"DYNAMIC_OR_RELATIVE_IMPORT" if dynamic else "STATIC_SURFACE",
            "symbols":sorted(symbols),"imports":sorted(imports)}


def select_fast_tests(changed, mapping, *, inventory, complete, authorized):
    """Select optional early tests. Full CI is mandatory for every decision."""
    if authorized is not True:
        raise PermissionError("Test planning not authorized")
    if type(complete) is not bool or not isinstance(mapping,dict):
        raise ValueError("Explicit mapping completeness required")
    if not isinstance(inventory,(tuple,list)) or not isinstance(changed,(tuple,list)):
        raise ValueError("Expected explicit path lists")
    def path(p):
        return immutable_read_key("local/repo","a"*40,p)[2]
    all_tests={path(p) for p in inventory}
    if not all_tests or len(all_tests)!=len(inventory):
        raise ValueError("Expected complete unique test inventory")
    if any(not p.startswith("tests/") or not p.endswith(".py") for p in all_tests):
        raise ValueError("Invalid test inventory")
    for p,suites in mapping.items():
        path(p)
        if not isinstance(suites,(list,tuple)) or not {path(x) for x in suites}<=all_tests:
            raise ValueError("Invalid test mapping")
    selected=set()
    reasons=[]
    if not complete:
        reasons.append("MAPPING_INCOMPLETE")
    for p in changed:
        path(p)
        if p not in mapping or not mapping[p]:
            reasons.append("UNMAPPED_CHANGE")
        else:
            selected.update(mapping[p])
    if not changed:
        reasons.append("NO_OBSERVED_DIFF")
    if any(p.startswith((".github/","publication/")) or p in ("pyproject.toml","setup.py","setup.cfg")
           or p.rsplit("/",1)[-1].startswith("requirements") for p in changed):
        reasons.append("BUILD_OR_CI_CHANGE")
    return {"fastTests":sorted(all_tests if reasons else selected),
            "fallback":bool(reasons),"reasons":sorted(set(reasons)),
            "fullCIRequired":True}


def independent_wave(tasks, *, authorized, max_workers, conflict_policy="branch"):
    """Plan a wave across distinct branches; no dispatch or host concurrency claim."""
    from autopilot.bootstrap import validate_branch_name
    if authorized is not True:
        raise PermissionError("Wave planning not authorized")
    if type(max_workers) is not int or not 1<=max_workers<=24 or not isinstance(tasks,(list,tuple)):
        raise ValueError("Invalid local worker bound or tasks")
    if conflict_policy not in ("branch","repository"):
        raise ValueError("Invalid resource policy")
    seen,operations,resources=set(),set(),set()
    heads={}
    selected,excluded=[],[]
    for t in tasks:
        if not isinstance(t,dict) or set(t)!={"id","operation","repository","branch","head","ready"}:
            raise ValueError("Invalid candidate")
        if not all(isinstance(t[k],str) and t[k].strip() for k in ("id","operation")) or type(t["ready"]) is not bool:
            raise ValueError("Invalid task identity or readiness")
        repo,head,_=immutable_read_key(t["repository"],t["head"],"README.md")
        branch=validate_branch_name(t["branch"])
        resource=(repo,branch) if conflict_policy=="branch" else (repo,)
        if (repo,branch) in heads and heads[(repo,branch)]!=head:
            raise ValueError("Conflicting observed branch HEAD")
        heads[(repo,branch)]=head
        if t["id"] in seen or t["operation"] in operations:
            raise ValueError("Duplicate candidate identity")
        seen.add(t["id"]); operations.add(t["operation"])
        reason=("NOT_READY" if not t["ready"] else "RESOURCE_CONFLICT" if resource in resources
                else "WORKER_BOUND" if len(selected)>=max_workers else None)
        if reason:
            excluded.append({"id":t["id"],"reason":reason})
        else:
            selected.append(dict(t))
            resources.add(resource)
    return {"selected":selected,"excluded":excluded,"dispatchAuthorized":False}


def affected_paths(changed, dependencies, *, complete, authorized, max_nodes=10000):
    """Traverse caller-verified reverse dependency edges; cycles are finite.

    Static dependencies are not proof of full runtime impact. Missing nodes,
    deleted/unmapped files or incomplete inventory require the full fallback.
    """
    if authorized is not True:
        raise PermissionError("Impact analysis not authorized")
    if (type(complete) is not bool or not isinstance(dependencies,dict)
            or not isinstance(changed,(tuple,list)) or type(max_nodes) is not int
            or not 1<=max_nodes<=100000 or len(dependencies)>max_nodes):
        raise ValueError("Invalid impact graph")
    def path(p):
        return immutable_read_key("local/repo","a"*40,p)[2]
    graph={path(p):set() for p in dependencies}
    incomplete=not complete
    for p,imports in dependencies.items():
        if not isinstance(imports,(tuple,list)):
            raise ValueError("Invalid dependency entries")
        for dep in imports:
            path(dep)
            if dep not in graph:
                incomplete=True
            else:
                graph[dep].add(p)
    pending=[path(p) for p in changed]
    if not pending or any(p not in graph for p in pending):
        incomplete=True
    if incomplete:
        return {"paths":sorted(graph),"fallback":True}
    seen=set()
    while pending:
        p=pending.pop()
        if p not in seen:
            seen.add(p)
            pending.extend(graph[p]-seen)
    return {"paths":sorted(seen),"fallback":False}
