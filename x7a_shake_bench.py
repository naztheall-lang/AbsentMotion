#!/usr/bin/env python3
"""Independent synthetic reproduction of a 1440-square, 60 fps stacked-effect project."""
import sys
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
import perf_bench as bench

bench.WIDTH = bench.HEIGHT = 1440
bench.FPS = 60
bench.LENGTH = 3265
VIDEOS = [("shake-motion.mp4", 1920, 1080, 120, "testsrc2"), ("shake-overlay.mp4", 1280, 720, 60, "smptehdbars")]

def prop(parent, name, values, kind="float"):
    p = ET.SubElement(parent, "property", name=name, type=kind)
    if isinstance(values, list):
        for at, val in values:
            ET.SubElement(p, "kf", t=str(at), v=str(val), e="cubicBezier 0.0 0.0 0.7 1.0")
    else:
        p.set("value", str(values))
    return p

def fx(layer, name, hidden=False, **params):
    p = ET.SubElement(layer, "effect", id="absent."+name)
    if hidden:
        p.set("hidden", "true")
    for k,v in params.items():
        prop(p,k,v, "bool" if isinstance(v,str) and v in ("true","false") else "float")
    return p

def scene(videos):
    root = ET.Element("scene", title="60fps synthetic stacked-effects stress", width="1440", height="1440", fps="60", totalTime="3265", bgcolor="#ff000000")
    for name,w,h,*_ in videos:
        ET.SubElement(root,"media", uri=f"file://{bench.DEVICE_DIR}/{name}", type="video/mp4", width=str(w),height=str(h),duration="4265000",fps="60")
    for k in range(2):
        ET.SubElement(root,"media", uri=f"file://{bench.DEVICE_DIR}/shake-still-{k}.jpg", type="image/jpeg",width="1170",height="1166")
    for k,(start,end) in enumerate([(0,815),(800,1649),(1633,2465),(2450,3265)]):
        attrs = {"id": str(100+k), "label":f"shake {k+1}", "startTime":str(start), "endTime":str(end), "fillType":"media", "mediaFillMode":"fill", "s":".rect"}
        if k<2:
            attrs["fillImage"] = f"file://{bench.DEVICE_DIR}/shake-still-{k}.jpg"
        else:
            attrs["fillVideo"] = f"file://{bench.DEVICE_DIR}/{videos[0][0]}"
            attrs["inTime"] = str(1400 if k==2 else 600)
        layer=ET.SubElement(root,"shape", attrs)
        transform=ET.SubElement(layer,"transform")
        ET.SubElement(transform,"location",value="720,720,0")
        ET.SubElement(transform,"scale",value="1.777778,1")
        if k==1:
            rot=ET.SubElement(transform,"rotation")
            for t,v in [(0,0),(.6,18),(1,0)]: ET.SubElement(rot,"kf",t=str(t),v=str(v))
        fx(layer,"tiles",mirror="true")
        fx(layer,"swing",angle1=[(0,5),(1,-3)],angle2=[(0,5),(.7,-3),(1,-4)],freq=4)
        fx(layer,"scaleassist",axis=2,scale=[(0,1),(1,1.6)])
        fx(layer,"motionblur",tune=.9)
        fx(layer,"wavewarp",hidden=True)
        if k==0:
            fx(layer,"rastertransform",alpha=[(0,1),(1,0)],scale=[(0,1),(1,1.5)],fill=1)
        else:
            fx(layer,"rastertransform",hidden=True)
        fx(layer,"exposure",stops=[(0,1),(1,0)])
        fx(layer,"rays",hidden=k!=0,intensity=[(0,.9),(0.75,0)],threshold=[(0,.35),(1,1)])
        fx(layer,"oscillate",angle=[(0,110),(1,90)],frequency=[(0,3),(1,0)],magnitude=[(0,500),(1,0)])
        fx(layer,"rastertransform",hidden=k!=0,alpha=[(0,1),(1,0)],scale=[(0,1),(1,1.5)],fill=1)
        if k==0:
            fx(layer,"circularripple",frequency=[(0,2.96),(1,0)],strength=[(0,-.061),(1,0)],radius=.8,feather=.203)
        fx(layer,"oscillate",angle=0,frequency=[(0,10),(1,0)],magnitude=[(0,55),(1,0)])
        fx(layer,"oscillate",angle=-82,frequency=5.32,magnitude=[(0,0),(.7,0),(1,200)])
        fx(layer,"circularripple",hidden=k!=0,frequency=[(0,1.11),(1,0)],strength=[(0,.216),(1,0)],radius=.8,feather=.203)
        ET.SubElement(layer,"gain",value="0")
        prop(layer,"size","405,720","vec2")
    layer=ET.SubElement(root,"shape", id="200", label="video overlay",startTime="0",endTime="3265",fillType="media",fillVideo=f"file://{bench.DEVICE_DIR}/{videos[1][0]}",mediaFillMode="fill",s=".rect")
    transform=ET.SubElement(layer,"transform")
    ET.SubElement(transform,"location",value="355,345,0")
    ET.SubElement(transform,"scale",value="0.48,0.48")
    prop(layer,"size","720,720","vec2")
    assert len(root.findall("shape")) == 5
    assert len(root.findall(".//effect")) == 53
    return ET.tostring(root,encoding="unicode")

if __name__ == "__main__":
    work = Path(sys.argv[1]); work.mkdir(parents=True, exist_ok=True)
    bench.scene = scene
    for k,src in enumerate(["testsrc2","smptehdbars"]):
        img = work/f"shake-still-{k}.jpg"
        subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i",f"{src}=size=1170x1166","-frames:v","1","-threads","1",str(img)],check=True)
        subprocess.run(bench.ADB+["push",str(img),f"{bench.DEVICE_DIR}/{img.name}"],check=True)
    bench.run(work,3,"shake-1440p60",VIDEOS,["--ez","x7aBench","true","--ez","previewCopies","true","--ez","proxies","true"])
