"""Catalog validation and coverage analysis using the Python standard library."""
import re
from collections import Counter
from pathlib import PurePosixPath,PureWindowsPath
ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")
ROW_KEYS={"id","labels","descriptions","aliases","intents","emotion","visual","variant_family","style_tags","files","annotation"}
def validate(data,tax):
    errors=[]
    def check(ok,where,msg):
        if not ok:errors.append(f"{where}: {msg}")
        return ok
    def obj(x,where,allowed,required=()):
        return check(isinstance(x,dict),where,"expected object") and check(set(x)<=set(allowed) and set(required)<=set(x),where,"unexpected or missing fields")
    def string(x):return isinstance(x,str) and bool(x.strip())
    def strings(x,where,unique=False,allowed=None):
        ok=isinstance(x,list) and all(string(v) for v in x)
        if not check(ok,where,"expected string array"):return False
        return check((not unique or len(set(x))==len(x)) and (allowed is None or set(x)<=set(allowed)),where,"duplicate or unknown value")
    if not check(isinstance(data,dict),"catalog","expected object"):return errors
    if not check(type(data.get("schema_version")) is int and data["schema_version"]==1,"catalog","unsupported schema"):return errors
    if not check(isinstance(data.get("stickers"),list),"catalog","expected stickers array"):return errors
    seen=set();paths=set()
    for j,x in enumerate(data["stickers"]):
        w=f"stickers[{j}]"
        if not obj(x,w,ROW_KEYS,("id","labels","files")):continue
        i=x["id"]
        if check(isinstance(i,str) and bool(ID.fullmatch(i)),w,"invalid ID"):
            check(i.casefold() not in seen,w,"duplicate ID");seen.add(i.casefold());w=i
        for k in ("labels","descriptions"):
            if k not in x:continue
            v=x[k]
            check(isinstance(v,dict) and (bool(v) or k!="labels") and all(string(a) and isinstance(b,str) and (string(b) or k=="descriptions") for a,b in v.items()),w+"."+k,"invalid localized text")
        if "aliases" in x:
            v=x["aliases"]
            if check(isinstance(v,dict),w+".aliases","expected object"):
                for k,vs in v.items():
                    check(string(k),w+".aliases","invalid locale")
                    strings(vs,w+".aliases."+k,True)
        v=x.get("intents",[])
        if check(isinstance(v,list),w+".intents","expected array"):
            ids=[];primary=0
            for it in v:
                if not obj(it,w+".intents",("id","relevance","targets"),("id","relevance")):continue
                if check(isinstance(it["id"],str) and it["id"] in tax.entries["intents"],w,"unknown intent"):ids.append(it["id"])
                check(it["relevance"] in tax.data["relevance"],w,"invalid relevance")
                primary+=it["relevance"]=="primary"
                if "targets" in it:strings(it["targets"],w+".targets",True,tax.data["targets"])
            check(len(ids)==len(set(ids)) and primary<=1,w,"duplicate or multiple primary intent")
        if "emotion" in x:
            em=x["emotion"]
            if obj(em,w+".emotion",("primary","secondary","intensity","valence","arousal")):
                if "primary" in em:check(isinstance(em["primary"],str) and em["primary"] in tax.entries["emotions"],w,"unknown primary emotion")
                if "secondary" in em and strings(em["secondary"],w+".secondary",True,tax.entries["emotions"]):check(em.get("primary") not in em["secondary"],w,"duplicate emotion")
                if "intensity" in em:check(type(em["intensity"]) is int and 1<=em["intensity"]<=5,w,"invalid intensity")
                for k in ("valence","arousal"):
                    if k in em:check(em[k] in tax.data[k],w,"invalid "+k)
        if "visual" in x and obj(x["visual"],w+".visual",("expressions","gestures","objects","features")):
            for k,v in x["visual"].items():strings(v,w+".visual."+k)
        if "style_tags" in x:strings(x["style_tags"],w+".style_tags",True,tax.data["styles"])
        if "variant_family" in x:check(string(x["variant_family"]),w,"invalid family")
        f=x["files"]
        if check(isinstance(f,dict) and bool(f),w+".files","expected nonempty object"):
            for fmt,rel in f.items():
                if not check(fmt in ("png","webp") and string(rel),w,"invalid file format/path"):continue
                p=PurePosixPath(rel);win=PureWindowsPath(rel)
                ok=not(p.is_absolute() or win.is_absolute() or win.drive or ".." in p.parts or ".." in win.parts or any(c in rel for c in "\r\n\x00")) and p.suffix.lower()=="."+fmt
                if check(ok,w,"unsafe or mismatched file path"):
                    key=rel.replace(chr(92),"/").casefold()
                    check(key not in paths,w,"asset reused by multiple entries");paths.add(key)
        if "annotation" in x and obj(x["annotation"],w+".annotation",("status","source")):
            an=x["annotation"]
            if "status" in an:check(an["status"] in ("draft","reviewed"),w,"invalid annotation status")
            if "source" in an:check(an["source"] in ("legacy","visual","human","mixed"),w,"invalid annotation source")
            if an.get("status")=="reviewed":
                ds=x.get("descriptions")
                check(isinstance(ds,dict) and any(string(v) for v in ds.values()),w,"reviewed entry lacks description")
    return errors

def coverage(data,tax):
    rows=data["stickers"]
    reviewed=[x for x in rows if x.get("annotation",{}).get("status")=="reviewed"]
    intents=Counter(v["id"] for x in reviewed for v in x.get("intents",[]))
    emotions=Counter(e for x in reviewed for e in ([x["emotion"]["primary"]] if x.get("emotion",{}).get("primary") else [])+x.get("emotion",{}).get("secondary",[]))
    levels=Counter(x["emotion"]["intensity"] for x in reviewed if "intensity" in x.get("emotion",{}))
    core={k for k,v in tax.entries["intents"].items() if v.get("core")}
    return {"total":len(rows),"reviewed":len(reviewed),"unreviewed":len(rows)-len(reviewed),
      "core_covered":len(core&intents.keys()),"core_total":len(core),"intent_covered":len(intents),"intent_total":len(tax.entries["intents"]),
      "emotion_covered":len(emotions),"emotion_total":len(tax.entries["emotions"]),
      "missing_intents":sorted(set(tax.entries["intents"])-intents.keys()),"missing_emotions":sorted(set(tax.entries["emotions"])-emotions.keys()),
      "intensity":dict(sorted(levels.items())),"intent_counts":dict(intents),"emotion_counts":dict(emotions)}
