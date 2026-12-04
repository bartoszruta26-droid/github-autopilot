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
