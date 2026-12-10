"""Import legacy aggregate statistics without equating picks with exposures."""
import json
from pathlib import Path

def read_legacy(path,valid_ids):
    data=json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data,dict) or data.get("version")!=1:raise ValueError("Unsupported legacy statistics")
    def count(n):
        if type(n) is not int or n<0:raise ValueError("Invalid legacy counter")
        return n
    if not isinstance(data.get("stickers"),dict):raise ValueError("Invalid legacy sticker counters")
    items={}
    unknown=[]
    for i,x in data["stickers"].items():
        if i not in valid_ids:unknown.append(i);continue
        items[i]={"picked":count(x.get("picked",0)),"emitted":count(x.get("sent",0))}
    return {"source_version":1,"queries":count(data["total_queries"]),"picks":count(data["total_picks"]),"emitted":count(data["total_sent"]),"items":items,"unknown_ids":sorted(unknown)}
