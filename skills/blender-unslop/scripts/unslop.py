#!/usr/bin/env python3
"""Audit Blender work without treating a clean log as evidence of a clean scene."""
import argparse
import importlib.util
import os
import platform
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True

from contracts import Blocked, finite_json, read_json, report
from case_review import verify_case
from frames import frame_cmd
from scene import call, compare, inspect, isolate, plan
from source_review import review


def capabilities(args):
    d={"python":platform.python_version(),"host_bpy_discoverable":importlib.util.find_spec("bpy") is not None,
       "blender_executable_found":bool(shutil.which(args.blender)),"cpu_count":os.cpu_count(),
       "threads_per_probe":args.threads,"timeout_per_probe_s":args.timeout,
       "mcp":"NOT_VERIFIED","gpu":"NOT_VERIFIED","render_permission":"NOT_VERIFIED",
       "source_availability":"NOT_VERIFIED","safe_scene_write":"NOT_VERIFIED","visual_review":"NOT_VERIFIED"}
    try:
        d.update(call(args,{"op":"hello"}));d["background_check"]="PASS"
    except (Blocked,subprocess.TimeoutExpired,OSError) as e:
        d["background_check"]="UNAVAILABLE";d["background_reason"]=str(e)
    return report("capabilities","PASS" if d["background_check"]=="PASS" else "PARTIAL",
                  "python+blender","current process",d,limits=["No renderer, network, package install or MCP service is started."])


class Parser(argparse.ArgumentParser):
    def error(self,message):
        raise Blocked(message)


def parser():
    p=Parser(description=__doc__); p.add_argument("--blender",default="blender",metavar="EXECUTABLE")
    p.add_argument("--threads",type=int,default=2);p.add_argument("--timeout",type=int,default=90,metavar="SECONDS")
    sub=p.add_subparsers(dest="command",required=True)
    s=sub.add_parser("verify-case",help="verify evidence and preservation in an expert case ledger");s.add_argument("file")
    sub.add_parser("capabilities",help="discover available local checks")
    s=sub.add_parser("review-python",help="parse a .py file without executing or importing it");s.add_argument("file")
    s=sub.add_parser("inspect",help="read one scene and view layer at one frame");s.add_argument("file")
    s.add_argument("--object",action="append",default=[]);s.add_argument("--frame",type=int)
    s.add_argument("--scene",help="exact scene name (default: saved context)")
    s.add_argument("--view-layer",help="exact view layer in that scene")
    s.add_argument("--node-cost",action="store_true",help="inspect direct GN volume dimensions and parent-scoped instance types (no render)")
    s=sub.add_parser("compare",help="compare two scope-matched snapshot reports");s.add_argument("before");s.add_argument("after")
    s=sub.add_parser("plan-isolate",help="draft a source-bound single-user mesh plan");s.add_argument("file");s.add_argument("--object",required=True)
    s=sub.add_parser("isolate-mesh",help="carry out the exact reviewed plan on a new sibling copy")
    s.add_argument("file");s.add_argument("--plan",required=True);s.add_argument("--output",required=True);s.add_argument("--approve",action="store_true")
    for cmd in ("record-frame","check-frame"):
        s=sub.add_parser(cmd,help="bind or verify a PNG against a scene revision and frame")
        s.add_argument("image");s.add_argument("--scene",required=True);s.add_argument("--frame",required=True,type=int)
        s.add_argument("--producer-state",help="state captured at render time (record), or an independently expected state (check)")
        if cmd=="check-frame": s.add_argument("--manifest",required=True)
    return p


def main(argv=None):
    try:
        a=parser().parse_args(argv)
        if not 1<=a.threads<=16 or not 1<=a.timeout<=600: raise Blocked("threads 1..16; timeout 1..600 s")
        commands={"capabilities":capabilities,"verify-case":lambda a:verify_case(a.file),"review-python":lambda a:review(a.file),"inspect":inspect,
                  "compare":lambda a:compare(read_json(a.before),read_json(a.after)),
                  "plan-isolate":plan,"isolate-mesh":isolate,"record-frame":frame_cmd,"check-frame":frame_cmd}
        result=commands[a.command](a)
        code=1 if result.get("status")=="FAIL" else 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError, subprocess.TimeoutExpired) as exc:
        result=report("error","BLOCKED","blender-unslop","request",{"reason":str(exc)})
        code=2
    print(finite_json(result))
    return code


if __name__=="__main__": sys.exit(main())
