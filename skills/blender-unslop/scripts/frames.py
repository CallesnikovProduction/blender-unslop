"""Bounded validation of actual PNG pixels and caller-supplied job identity."""
import binascii
import hashlib
import json
import math
import struct
import zlib
from pathlib import Path
from contracts import Blocked, MAX_SCENE, digest, finding, read_json, regular, report

LIMITS = ["A manifest records an operator's scene/frame association. A digest verifies bytes, not authorship, render overrides, linked assets, caches or job settings.",
          "Producer-state v1 lacks light shape and Cycles adaptive/volume settings; v2 covers selected values, not a complete render state.",
          "PNG only: noninterlaced grayscale, RGB, indexed, grayscale-alpha and RGBA. Other formats need a reviewed decoder."]


def parse_png(path):
    with regular(path,64<<20,".png").open("rb") as f:
        if f.read(8)!=b"\x89PNG\r\n\x1a\n": raise ValueError("invalid PNG signature")
        header=None; payload=[]; palette=False; idat=False; ended_idat=False
        for i in range(65536):
            hdr=f.read(8)
            if len(hdr)!=8: raise ValueError("missing PNG end or truncated chunk")
            size,tag=struct.unpack(">I4s",hdr)
            if size>64<<20: raise ValueError("oversized PNG chunk")
            if not all(65<=c<=90 or 97<=c<=122 for c in tag) or tag[2]&32: raise ValueError("invalid PNG chunk type")
            data=f.read(size); crc=f.read(4)
            if len(data)!=size or len(crc)!=4 or binascii.crc32(tag+data)&0xffffffff!=int.from_bytes(crc,"big"): raise ValueError("invalid PNG chunk or CRC")
            if i==0 and tag!=b"IHDR": raise ValueError("missing initial PNG header")
            if tag==b"IHDR":
                if header or size!=13: raise ValueError("invalid PNG header")
                w,h,depth,color,comp,filt,interlace=struct.unpack(">IIBBBBB",data)
                if not (w>0 and h>0 and w*h<=16000000): raise Blocked("image dimensions outside 16 MP budget")
                legal={0:(1,2,4,8,16),2:(8,16),3:(1,2,4,8),4:(8,16),6:(8,16)}
                if color not in legal or depth not in legal[color] or comp or filt: raise ValueError("invalid PNG pixel format")
                if interlace: raise Blocked("interlaced PNG not supported by bounded decoder")
                header=(w,h,depth,color)
            elif tag==b"PLTE":
                if idat or palette or not (0<size<=768 and size%3==0) or header[3] in (0,4):
                    raise ValueError("invalid PNG palette")
                if header[3]==3 and size//3>2**header[2]: raise ValueError("palette larger than indexed depth")
                palette=size//3
            elif tag==b"IDAT":
                if ended_idat or (header[3]==3 and not palette): raise ValueError("invalid PNG data order")
                idat=True;payload.append(data)
            elif tag==b"IEND":
                if size or not idat or f.read(1): raise ValueError("invalid PNG end")
                break
            else:
                if idat: ended_idat=True
                if not tag[0]&32: raise Blocked("unsupported critical PNG chunk")
        else: raise Blocked("PNG chunk count exceeds budget")
    w,h,depth,color=header
    bits=depth*{0:1,2:3,3:1,4:2,6:4}[color]
    stride=1+(w*bits+7)//8
    count=stride*h
    if count>64<<20: raise Blocked("decoded image exceeds 64 MiB budget")
    dec=zlib.decompressobj()
    raw=dec.decompress(b"".join(payload),count+1)
    if not dec.eof or dec.unused_data or len(raw)!=count: raise ValueError("invalid or truncated compressed pixel stream")
    if any(raw[i]>4 for i in range(0,count,stride)): raise ValueError("illegal PNG scanline filter")
    # Reconstruct the samples: decompression alone leaves predictive filters in place.
    last=bytearray(stride-1); step=max(1,(bits+7)//8)
    for y in range(h):
        start=y*stride; ft=raw[start]; row=bytearray(raw[start+1:start+stride])
        if ft:
            for k in range(len(row)):
                left=row[k-step] if k>=step else 0; above=last[k]
                if ft==1: pred=left
                elif ft==2: pred=above
                elif ft==3: pred=(left+above)//2
                else:
                    corner=last[k-step] if k>=step else 0; guess=left+above-corner
                    a,b,c=abs(guess-left),abs(guess-above),abs(guess-corner)
                    pred=left if a<=b and a<=c else above if b<=c else corner
                row[k]=(row[k]+pred)&255
        if color==3 and palette < (1<<depth):
            for x in range(w):
                bit=x*depth
                if ((row[bit//8]>>(8-depth-bit%8))&((1<<depth)-1))>=palette:
                    raise ValueError("pixel refers to an absent palette entry")
        last=row
    return w,h


def binding(img,scene,frame):
    p=regular(img,64<<20,".png"); s=regular(scene,MAX_SCENE,".blend")
    first=digest(p)
    w,h=parse_png(p)
    if digest(p)!=first: raise Blocked("image changed during validation")
    return {"scene_sha256":digest(s),"frame":frame,"image_sha256":first,"width":w,"height":h}


def state_binding(path, binding):
    """Bind canonical producer state; never execute or use it to drive Blender."""
    state = read_json(regular(path, 2 << 20, ".json"))
    def text(v): return isinstance(v, str) and bool(v)
    def scalar(v): return type(v) in (float,int) and math.isfinite(v)
    def matrix(v): return isinstance(v, list) and len(v)==16 and all(scalar(x) for x in v)
    if (not isinstance(state, dict) or state.get("format") not in ("blender-unslop.producer-state/1","blender-unslop.producer-state/2")
            or state.get("source_sha256")!=binding["scene_sha256"]
            or type(state.get("frame")) is not int or state["frame"]!=binding["frame"]
            or not all(text(state.get(k)) for k in ("scene","view_layer","blender","build"))
            or not scalar(state.get("subframe")) or not 0 <= state["subframe"] < 1):
        raise Blocked("producer state is malformed or belongs to another revision/frame")
    camera = state.get("camera")
    if not isinstance(camera, dict) or not text(camera.get("name")) or not matrix(camera.get("matrix_world")):
        raise Blocked("missing producer camera witness")
    lights = state.get("lights")
    if not isinstance(lights, dict) or any(not text(k) or not isinstance(v, dict) or
            not matrix(v.get("matrix_world")) or not scalar(v.get("energy")) for k,v in lights.items()):
        raise Blocked("invalid producer light witness")
    settings = state.get("settings")
    if not isinstance(settings, dict) or not text(settings.get("engine")) or not isinstance(settings.get("resolution"),list) or len(settings["resolution"])!=3 or not all(type(x) is int and x>0 for x in settings["resolution"]):
        raise Blocked("missing producer output settings")
    controls = state.get("shape_controls")
    if not isinstance(controls, dict) or any(not text(k) or not isinstance(v, dict) or
            not isinstance(v.get("values"), dict) or not v["values"] or
            not all(text(n) and scalar(f) for n,f in v["values"].items()) for k,v in controls.items()):
        raise Blocked("invalid producer control witness")
    if state["format"].endswith("/2"):
        def vector(v,n): return type(v) is list and len(v)==n and all(scalar(x) for x in v)
        sensor=camera.get("sensor")
        if (camera.get("type") not in ("PERSP","ORTHO","PANO")
                or not all(scalar(camera.get(k)) for k in ("lens","ortho_scale"))
                or not vector(camera.get("shift"),2) or not vector(camera.get("clip"),2)
                or type(sensor) is not list or len(sensor)!=3 or sensor[0] not in ("AUTO","HORIZONTAL","VERTICAL")
                or not all(scalar(x) for x in sensor[1:])):
            raise Blocked("missing or invalid v2 camera optics witness")
        border=settings.get("border")
        if (not vector(settings.get("pixel_aspect"),2)
                or type(border) is not list or len(border)!=6 or any(type(x) is not bool for x in border[:2])
                or not all(scalar(x) for x in border[2:])
                or not all(scalar(settings.get(k)) for k in ("exposure","gamma"))
                or not all(text(settings.get(k)) for k in ("view_transform","look"))
                or type(settings.get("film_transparent")) is not bool):
            raise Blocked("missing or invalid v2 output settings witness")
        for control in controls.values():
            muted=control.get("muted")
            if (type(muted) is not list or any(not text(k) or k not in control["values"] for k in muted)
                    or type(control.get("relative")) is not bool or not scalar(control.get("evaluation_time"))):
                raise Blocked("missing or invalid v2 morph-control witness")
        fields = {"AREA": {"shape","size","size_y"}, "POINT":{"shadow_soft_size"},
                  "SPOT":{"shadow_soft_size","spot_size","spot_blend"}, "SUN":{"angle"}}
        for light in lights.values():
            shape = light.get("shape_controls")
            typ = light.get("type")
            if not vector(light.get("color"),3) or type(light.get("hide_render")) is not bool:
                raise Blocked("missing or invalid v2 light settings witness")
            if typ not in fields or not isinstance(shape,dict) or set(shape)!=fields[typ] or any(
                    not (scalar(val) if name!="shape" else val in ("SQUARE","RECTANGLE","DISK","ELLIPSE"))
                    for name,val in shape.items()):
                raise Blocked("missing or invalid v2 light shape witness")
        if settings["engine"]=="CYCLES":
            ints=("adaptive_min_samples","volume_max_steps","volume_bounces")
            scalars=("adaptive_threshold","volume_step_rate")
            if (type(settings.get("samples")) is not int or settings["samples"]<=0
                    or type(settings.get("seed")) is not int or not text(settings.get("device"))
                    or type(settings.get("denoise")) is not bool
                    or type(settings.get("use_adaptive_sampling")) is not bool
                    or any(type(settings.get(k)) is not int or settings[k]<0 for k in ints)
                    or any(not scalar(settings.get(k)) or settings[k]<0 for k in scalars)):
                raise Blocked("missing or invalid v2 Cycles sampling/volume witness")
    encoded = json.dumps(state, ensure_ascii=False, sort_keys=True, separators=(",",":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def frame_cmd(args):
    try:
        actual=binding(args.image,args.scene,args.frame)
    except (zlib.error,ValueError) as e:
        if isinstance(e,Blocked): raise
        return report("frame_check","FAIL","png.zlib",Path(args.image).name,{},[
            finding("BU-13","CONFIRMED","image",str(e),"Regenerate or recover the corrupt frame.")],LIMITS)
    if args.producer_state:
        actual["producer_state_sha256"] = state_binding(args.producer_state,actual)
    if args.command=="record-frame":
        return report("frame_binding","RECORDED","png.zlib+sha256",Path(args.image).name,actual,limits=LIMITS)
    manifest=read_json(args.manifest)
    if isinstance(manifest,dict) and manifest.get("kind")=="frame_binding": manifest=manifest.get("data")
    if not isinstance(manifest,dict) or any(type(manifest.get(k))!=type(v) for k,v in actual.items()):
        raise Blocked("manifest must contain frame, width, height, scene_sha256 and image_sha256")
    if ("producer_state_sha256" in manifest) != bool(args.producer_state):
        raise Blocked("producer-bound manifest and an independently expected --producer-state are both required; do not downgrade")
    if set(manifest)!=set(actual):
        raise Blocked("unknown frame binding field; use a producer-state witness for additional job settings")
    for k in ("scene_sha256","image_sha256") + (("producer_state_sha256",) if args.producer_state else ()):
        if len(manifest[k])!=64 or any(c not in "0123456789abcdef" for c in manifest[k]): raise Blocked("malformed SHA-256 in manifest")
    mismatch=[k for k,v in actual.items() if manifest[k]!=v]
    return report("frame_check","FAIL" if mismatch else "PASS","png.zlib+sha256",Path(args.image).name,actual,
                  [finding("BU-13","CONFIRMED","manifest",mismatch,"Reject this artifact for this job; verify the render ledger.")] if mismatch else [],LIMITS)
