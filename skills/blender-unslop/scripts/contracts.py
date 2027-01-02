"""Small, dependency-free protocol shared by the host-side checks."""
import hashlib
import json
import math
from pathlib import Path

MAX_JSON = 16 << 20
MAX_SCENE = 512 << 20
MAX_ITEMS = 256


class Blocked(ValueError):
    """The check cannot establish an answer under the current contract."""


def regular(path, limit, suffix=None):
    path = Path(path).expanduser()
    if not path.is_file() or path.is_symlink():
        raise Blocked("expected an existing regular file (not a symbolic link)")
    if suffix and path.suffix.lower() != suffix:
        raise Blocked(f"expected a {suffix} file")
    if path.stat().st_size > limit:
        raise Blocked(f"input exceeds {limit} bytes")
    return path.resolve()


def read_json(path):
    with regular(path, MAX_JSON).open(encoding="utf-8") as f:
        def unique(pairs):
            result={}
            for k,v in pairs:
                if k in result: raise Blocked("duplicate JSON key")
                result[k]=v
            return result
        def invalid(value):
            raise Blocked("non-finite numeric value in JSON")
        def finite_float(value):
            number = float(value)
            if not math.isfinite(number):
                invalid(value)
            return number
        return json.load(f,object_pairs_hook=unique,parse_constant=invalid,parse_float=finite_float)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def evidence(kind, location, observation, confidence="measured"):
    return {"kind": kind, "location": location, "observation": observation, "confidence": confidence}


def finding(code, state, where, observation, next_step, confidence="measured"):
    return {"class_id": code, "status": state, "evidence": [evidence("observation", where, observation, confidence)], "next": next_step}


def report(kind, status, tool, scope, data=None, findings=(), limits=()):
    return {"kind": kind, "status": status, "tool": tool, "scope": scope, "data": data or {},
            "findings": list(findings), "limits": list(limits)}


def finite_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)


def json_equal(a, b):
    """Compare JSON numbers by value, but never confuse boolean and numeric types."""
    if type(a) is not type(b):
        return type(a) in (int, float) and type(b) in (int, float) and a == b
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(json_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(json_equal(x, y) for x, y in zip(a,b))
    return a == b


def differences(a, b, prefix=(), limit=MAX_ITEMS):
    """Leaf changes; long arrays count as one field, not a new database."""
    changed = []
    def visit(x, y, key):
        if len(changed) > limit or json_equal(x,y):
            return
        if isinstance(x, dict) and isinstance(y, dict):
            for k in sorted(set(x) | set(y)):
                if k not in x or k not in y:
                    changed.append({"path": list(key + (k,)), "before": x.get(k), "after": y.get(k),
                                    "before_present":k in x, "after_present":k in y})
                else:
                    visit(x[k], y[k], key + (k,))
                if len(changed) > limit: break
        else:
            changed.append({"path": list(key), "before": x, "after": y})
    visit(a, b, prefix)
    if len(changed) > limit:
        raise Blocked("delta exceeds reporting budget; compare a smaller declared scope")
    return changed
