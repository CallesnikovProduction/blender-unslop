"""Bounded validation of actual PNG pixels and caller-supplied job identity."""
import binascii
import struct
import zlib
from pathlib import Path
from contracts import Blocked, MAX_SCENE, digest, finding, read_json, regular, report

LIMITS = ["A manifest records an operator's scene/frame association. A digest verifies bytes, not authorship, render overrides, linked assets, caches or job settings.",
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


def frame_cmd(args):
    try:
        actual=binding(args.image,args.scene,args.frame)
    except (zlib.error,ValueError) as e:
        if isinstance(e,Blocked): raise
        return report("frame_check","FAIL","png.zlib",Path(args.image).name,{},[
            finding("BU-13","CONFIRMED","image",str(e),"Regenerate or recover the corrupt frame.")],LIMITS)
    if args.command=="record-frame":
        return report("frame_binding","RECORDED","png.zlib+sha256",Path(args.image).name,actual,limits=LIMITS)
    manifest=read_json(args.manifest)
    if isinstance(manifest,dict) and manifest.get("kind")=="frame_binding": manifest=manifest.get("data")
    if not isinstance(manifest,dict) or any(type(manifest.get(k))!=type(v) for k,v in actual.items()):
        raise Blocked("manifest must contain frame, width, height, scene_sha256 and image_sha256")
    for k in ("scene_sha256","image_sha256"):
        if len(manifest[k])!=64 or any(c not in "0123456789abcdef" for c in manifest[k]): raise Blocked("malformed SHA-256 in manifest")
    mismatch=[k for k,v in actual.items() if manifest[k]!=v]
    return report("frame_check","FAIL" if mismatch else "PASS","png.zlib+sha256",Path(args.image).name,actual,
                  [finding("BU-13","CONFIRMED","manifest",mismatch,"Reject this artifact for this job; verify the render ledger.")] if mismatch else [],LIMITS)
