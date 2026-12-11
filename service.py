"""Catalog snapshots, safe file resolution, concise candidate output."""
import json,re,threading,sqlite3,logging
from .usage import Usage
from .validation import validate
logger=logging.getLogger(__name__)
from pathlib import Path,PureWindowsPath,PurePosixPath
from .taxonomy import Taxonomy
from .engine import SearchEngine

def media_file(root,rel,fmt):
    if not isinstance(rel,str) or not rel or any(c in rel for c in "\r\n\x00"):return None
    p=PurePosixPath(rel);w=PureWindowsPath(rel)
    if p.is_absolute() or w.is_absolute() or w.drive or ".." in p.parts or ".." in w.parts:return None
    try:
        f=(root/rel).resolve()
        if not f.is_relative_to(root) or not f.is_file() or f.suffix.lower()!="."+fmt:return None
        if any(c.isspace() or c in "'\""+chr(96) for c in str(f)):return None
        return f
    except (OSError,ValueError):return None

_NO_DESTINATION = frozenset(("", "unknown", "cron", "local", "cli", "tool"))

def resolve_platform(session_platform, cron_platform=None, requested=None):
    """Select media format only; never select or authorize a delivery route."""
    def normalize(value):
        return value.strip().lower() if isinstance(value, str) else ""
    session = normalize(session_platform)
    cron = normalize(cron_platform)
    if requested is not None and (not isinstance(requested, str) or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,63}", requested)):
        raise ValueError("invalid platform")
    if session not in _NO_DESTINATION:
        return session
    # Hermes clears the ordinary session platform during scheduled runs.
    if cron not in _NO_DESTINATION:
        return cron
    return normalize(requested) or session or "unknown"

def delivery(root,item,platform,mode):
    prefer=("webp","png") if platform in ("telegram","discord") and mode=="auto" else ("png","webp")
    for fmt in prefer:
        f=media_file(root,item.get("files",{}).get(fmt),fmt)
        if f:
            directive="MEDIA:"+f.as_posix()
            if platform=="telegram" and fmt=="webp" and mode=="auto":directive="[[as_document]]\n"+directive
            return directive
    return None

def localized(mapping,locale):
    return mapping.get(locale) or mapping.get(locale.split("-")[0]) or mapping.get("en") or mapping.get("zh-CN") or next(iter(mapping.values()),"")

class AvailableMedia:
    """Per-query lazy cache: only resolve candidates the engine considers."""
    def __init__(self,root,items,platform,mode):
        self.root=root;self.items=items;self.platform=platform;self.mode=mode;self.cache={}
    def __contains__(self,i):
        if i not in self.cache:
            self.cache[i]=delivery(self.root,self.items[i],self.platform,self.mode)
        return self.cache[i] is not None
    def __getitem__(self,i):
        if i not in self:raise KeyError(i)
        return self.cache[i]

class StickerService:
    def __init__(self,path,taxonomy_path,locale="en",usage_path=None,rotation=True,asset_root=None):
        self.path=Path(path).resolve()
        self.root=Path(asset_root).expanduser().resolve() if asset_root else self.path.parent
        self.tax=Taxonomy(taxonomy_path);self.tax.validate()
        self.locale=locale if isinstance(locale,str) else "en"
        self._lock=threading.RLock()
        self._snapshot=None
        self.usage=Usage(usage_path,self.path.as_posix()) if usage_path else None
        self.rotation=rotation
    def snapshot(self):
        with self._lock:
            st=self.path.stat();key=(st.st_mtime_ns,st.st_size,st.st_ino)
            if self._snapshot and self._snapshot[0]==key:return self._snapshot[1]
            data=json.loads(self.path.read_text(encoding="utf-8-sig"))
            errors=validate(data,self.tax)
            if errors:raise ValueError("; ".join(errors[:3]))
            engine=SearchEngine(data,self.tax)
            self._snapshot=(key,engine)
            return engine
    def usage_call(self,method,*args):
        if self.usage is None:return None
        try:return getattr(self.usage,method)(*args)
        except (sqlite3.Error,OSError,ValueError):
            logger.warning("Sticker usage unavailable; search remains enabled")
            return None
    def handle(self,args,platform="unknown",session=None,cron_platform=None):
        try:
            if not isinstance(args,dict):raise ValueError("Expected object arguments")
            if set(args)-{"query","intent","emotion","intensity","target","exclude","limit","variants","mode","platform"}:raise ValueError("Unknown sticker search argument")
            if "platform" in args and args["platform"] is None:raise ValueError("invalid platform")
            platform=resolve_platform(platform,cron_platform,args.get("platform"))
            if "intent" in args and (not isinstance(args["intent"],str) or not args["intent"].strip() or len(args["intent"])>160):raise ValueError("invalid intent")
            q=args.get("query","")
            if not isinstance(q,str) or not q.strip() or len(q)>512:raise ValueError("query must contain 1-512 characters")
            limit=args.get("limit",5)
            if type(limit) is not int or not 1<=limit<=20:raise ValueError("limit must be 1-20")
            intensity=args.get("intensity")
            if intensity is not None and (type(intensity) is not int or not 1<=intensity<=5):raise ValueError("intensity must be 1-5")
            target=args.get("target")
            if target is not None and target not in ("self","recipient","shared","other"):raise ValueError("invalid target")
            mode=args.get("mode","auto")
            if mode not in ("auto","photo","mixed"):raise ValueError("invalid mode")
            for k in ("emotion","exclude"):
                v=args.get(k,[])
                if not isinstance(v,list) or len(v)>12 or any(not isinstance(e,str) or len(e)>100 for e in v):raise ValueError("invalid "+k)
            if type(args.get("variants",False)) is not bool:raise ValueError("variants must be boolean")
            engine=self.snapshot()
            directives=AvailableMedia(self.root,engine.items,platform,mode)
            ids=engine.search(q,limit=limit,intent=args.get("intent"),emotion=args.get("emotion",[]),intensity=intensity,target=target,exclude=args.get("exclude",[]),variants=args.get("variants",False),available=directives,recent=self.usage_call('recent',session) if self.rotation else None)
            candidates=[]
            for i in ids:
                x=engine.items[i];c={"id":i,"label":localized(x["labels"],self.locale)}
                desc=localized(x.get("descriptions",{}),self.locale)
                if desc:c["description"]=desc[:240]
                c["directive"]=directives[i]
                candidates.append(c)
            self.usage_call("record_search",candidates)
            return json.dumps({"matched":bool(candidates),"candidates":candidates},ensure_ascii=False,separators=(",",":"))
        except FileNotFoundError:return json.dumps({"error":"Sticker catalog not configured or not found"})
        except OSError:return json.dumps({"error":"Sticker catalog or media unavailable"})
        except (ValueError,TypeError,KeyError) as e:return json.dumps({"error":"Invalid sticker request or catalog","detail":str(e)[:180]},ensure_ascii=False)
