"""Operator-only pack import, validation, and aggregate statistics."""
import argparse,importlib.util,json,re,sys,hashlib,unicodedata
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def load_package():
    name="hermes_stickers_management"
    if name not in sys.modules:
        spec=importlib.util.spec_from_file_location(name,ROOT/"__init__.py",submodule_search_locations=[str(ROOT)])
        mod=importlib.util.module_from_spec(spec);sys.modules[name]=mod;spec.loader.exec_module(mod)
    return name

def import_pack(folder,pack_id,locale):
    folder=Path(folder).resolve()
    if not folder.is_dir():raise ValueError("Pack folder not found")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*",pack_id):raise ValueError("Invalid pack ID")
    if not isinstance(locale,str) or not locale.strip():raise ValueError("Invalid locale")
    grouped={}
    for p in sorted(folder.rglob("*")):
        fmt=p.suffix.lower().lstrip(".")
        if fmt not in ("png","webp") or not p.is_file() or p.is_symlink():continue
        if not p.resolve().is_relative_to(folder):continue
        rel=p.relative_to(folder)
        # Common png_512/webp_512 folder layout can share the same stem.
        key=p.stem
        group=grouped.setdefault(key,{})
        if fmt in group:raise ValueError("Duplicate same-format stem: "+key)
        group[fmt]=rel.as_posix()
    if not grouped:raise ValueError("No PNG/WebP assets found")
    rows=[];seen=set()
    for stem,files in grouped.items():
        i=re.sub(r"[^A-Za-z0-9._-]+","-",stem).strip("._-")
        if not i or i!=stem:
            prefix=i[:48] or "sticker"
            i=prefix+"-"+hashlib.sha256(unicodedata.normalize("NFC",stem).encode("utf-8")).hexdigest()[:16]
        if i.casefold() in seen:raise ValueError("Generated ID collision: "+i)
        seen.add(i.casefold())
        rows.append({"id":i,"labels":{locale:stem.replace("_"," ").replace("-"," ")},"files":files,"annotation":{"status":"draft","source":"legacy"}})
    dest=folder/"catalog.json"
    with dest.open("x",encoding="utf-8") as f:
        json.dump({"schema_version":1,"pack_id":pack_id,"stickers":rows},f,ensure_ascii=False,indent=2)
    return {"catalog":str(dest),"stickers":len(rows),"status":"draft"}

def check_pack(path,asset_root=None):
    name=load_package()
    from importlib import import_module
    service=import_module(name+".service")
    p=Path(path).resolve();s=service.StickerService(p,ROOT/"spec"/"taxonomy.json",asset_root=asset_root)
    e=s.snapshot();missing=[]
    for i,x in e.items.items():
        if not service.delivery(s.root,x,"unknown","auto"):missing.append(i)
    return {"stickers":len(e.items),"unavailable":missing}

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="cmd",required=True)
    im=sub.add_parser("import");im.add_argument("folder");im.add_argument("--pack-id",required=True);im.add_argument("--locale",default="en")
    va=sub.add_parser("validate");va.add_argument("catalog");va.add_argument("--asset-root");va.add_argument("--all-formats",action="store_true")
    st=sub.add_parser("stats");st.add_argument("catalog");st.add_argument("--db",required=True)
    cv=sub.add_parser("coverage");cv.add_argument("catalog")
    lg=sub.add_parser("import-legacy");lg.add_argument("catalog");lg.add_argument("legacy");lg.add_argument("--db",required=True);lg.add_argument("--apply",action="store_true")
    args=p.parse_args()
    try:
        if args.cmd=="import":out=import_pack(args.folder,args.pack_id,args.locale)
        elif args.cmd=="validate":
            out=check_pack(args.catalog,args.asset_root)
            if args.all_formats:
                from importlib import import_module
                sv=import_module(load_package()+".service")
                p=Path(args.catalog).resolve();s=sv.StickerService(p,ROOT/"spec"/"taxonomy.json",asset_root=args.asset_root)
                e=s.snapshot()
                out["invalid_formats"]=[{"id":i,"format":fmt} for i,x in e.items.items() for fmt,rel in x["files"].items() if not sv.media_file(s.root,rel,fmt)]
        elif args.cmd in ("coverage","import-legacy"):
            from importlib import import_module
            name=load_package()
            data=json.loads(Path(args.catalog).read_text(encoding="utf-8-sig"))
            tax=import_module(name+".taxonomy").Taxonomy(ROOT/"spec"/"taxonomy.json")
            validation=import_module(name+".validation")
            errors=validation.validate(data,tax)
            if errors:raise ValueError("; ".join(errors[:3]))
            if args.cmd=="coverage":out=validation.coverage(data,tax)
            else:
                snapshot=import_module(name+".legacy").read_legacy(args.legacy,{x["id"] for x in data["stickers"]})
                if args.apply:import_module(name+".usage").Usage(args.db,Path(args.catalog).resolve().as_posix()).import_legacy(snapshot)
                out={"applied":args.apply,**{k:v for k,v in snapshot.items() if k!="items"},"known_ids":len(snapshot["items"])}
        else:
            from importlib import import_module
            Usage=import_module(load_package()+".usage").Usage
            out=Usage(args.db,Path(args.catalog).resolve().as_posix()).report()
        print(json.dumps(out,ensure_ascii=False,indent=2))
        return int(bool(out.get("unavailable") or out.get("invalid_formats")))
    except (OSError,ValueError,TypeError,KeyError) as e:
        print(str(e),file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
