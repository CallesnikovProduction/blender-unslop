"""AST triage, not an interpreter or a proof of Blender side effects."""
import ast
from contracts import regular, finding, report

def dotted(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return (dotted(node.value) + "." + node.attr).lstrip(".")
    return ""

def review(path):
    path = regular(path, 1 << 20, ".py")
    source = path.read_bytes()
    try:
        tree = ast.parse(source, filename=path.name)
        compile(tree, path.name, "exec", dont_inherit=True)  # validate context; never execute
    except SyntaxError as err:
        return report("source_review", "FAIL", "python.ast", path.name,
                      {"gate_A":"FAIL", "syntax_error":{"line":err.lineno, "message":err.msg}},
                      limits=["Compilation failed; no input code was executed and no Blender defect class is implied."])
    aliases = {"bpy":"bpy"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for imp in node.names:
                if imp.name == "bpy": aliases[imp.asname or "bpy"] = "bpy"
        if isinstance(node, ast.ImportFrom) and node.module in ("bpy","bpy.context","bpy.ops","bpy.data"):
            for imp in node.names:
                aliases[imp.asname or imp.name] = node.module + "." + imp.name
    issues = []
    def add(code, node, obs, nxt):
        issues.append(finding(code, "SUSPECTED",f"line {node.lineno}",obs,nxt,"heuristic"))
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call): continue
        name = dotted(node.func)
        base, sep, rest = name.partition(".")
        name = aliases.get(base,base) + sep + rest
        if name.startswith("bpy.ops."):
            add("BU-17",node,name,"Check mode, selection, active view layer and operator poll in an isolated fixture.")
        if name.endswith(".to_mesh"):
            add("BU-18",node,name,"Prove the evaluated owner and cleanup on every exit. A nearby clear call alone is insufficient.")
        if name.startswith("bpy.data.") and name.endswith((".remove",".batch_remove",".orphans_purge")):
            add("BU-19",node,name,"Require ownership, declared write set, backup and a rerun diff before approval.")
        if name in {"exec","eval","subprocess.run","subprocess.Popen","os.system"}:
            add("BU-19",node,name,"Review the trust boundary separately. Do not execute this file to diagnose it.")
    return report("source_review","REVIEW" if issues else "PASS","python.ast",path.name,
                  {"gate_A":"PASS","gate_B":"REVIEW" if issues else "NOT_VERIFIED",
                   "gates_C_D_E":"NOT_VERIFIED"},issues,
                  ["Syntax and selected call patterns only; aliases, dynamic dispatch and cross-file effects can hide operations.",
                   "An operator is not a defect merely because it is context-sensitive. No input code was executed."])
