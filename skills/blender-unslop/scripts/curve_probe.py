"""Bounded fingerprints for modern hair Curves, not legacy Curve splines."""
from array import array
import hashlib
import sys

# RNA storage widths are explicit. Unknown types remain visible coverage gaps.
LAYOUT = {
    "FLOAT": ("value", "f", 1), "INT": ("value", "i", 1),
    "BOOLEAN": ("value", "b", 1), "FLOAT_VECTOR": ("vector", "f", 3),
    "FLOAT2": ("vector", "f", 2), "FLOAT_COLOR": ("color", "f", 4),
    "BYTE_COLOR": ("color", "f", 4), "INT32_2D": ("value", "i", 2),
    "QUATERNION": ("value", "f", 4),
}


def fingerprint(curves, cache, budget):
    key = curves.as_pointer()
    if key in cache:
        return cache[key]

    def hash_column(column, member, code, width):
        count = len(column) * width
        if count > budget[0] or count > 8_000_000:
            raise ValueError("curve attribute budget exceeded; narrow the object scope")
        budget[0] -= count
        values = array(code, [0]) * count
        if count:
            column.foreach_get(member, values)
        if sys.byteorder != "little":
            values.byteswap()
        return hashlib.sha256(values).hexdigest()

    attrs = {}
    unknown = []
    if len(curves.attributes) > 256:
        raise ValueError("curve attribute inventory exceeds budget")
    for attr in sorted(curves.attributes, key=lambda a: a.name):
        typ = attr.data_type
        desc = {"domain": attr.domain, "type": typ, "count": len(attr.data)}
        if attr.domain in {"POINT", "CURVE"} and typ in LAYOUT:
            desc["sha256"] = hash_column(attr.data, *LAYOUT[typ])
        else:
            unknown.append(attr.name)
        attrs[attr.name] = desc
    result = {"curves": len(curves.curves), "points": len(curves.points),
              "offsets_sha256": hash_column(curves.curve_offset_data, "value", "i", 1),
              "attributes": attrs, "unmeasured": unknown}
    cache[key] = result
    return result
