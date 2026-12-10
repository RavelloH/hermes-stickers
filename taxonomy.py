"""Local taxonomy lookup. Ambiguous aliases remain ambiguous, not guessed."""
from collections import defaultdict
import json,re,unicodedata
from pathlib import Path
def normalize(s):
    return unicodedata.normalize("NFKC",s).casefold().strip()
def tokens(s):
    return re.findall(r"[a-z0-9]+|[\u3400-\u9fff]|[^\s]",normalize(s))
class Taxonomy:
    def __init__(self,path):
        self.data=json.loads(Path(path).read_text(encoding="utf-8"))
        self.entries={k:{e["id"]:e for e in self.data[k]} for k in ("intents","emotions")}
        self.tries={}
        for kind,entries in self.entries.items():
            root={}
            for key,entry in entries.items():
                for alias in [key,*entry["aliases"]]:
                    node=root
                    for t in tokens(alias):node=node.setdefault(t,{})
                    node.setdefault(None,set()).add(key)
            self.tries[kind]=root
        self.conflicts={frozenset(p) for p in self.data["conflicts"]}
    def matches(self,query,kind):
        ts=tokens(query);root=self.tries[kind];hits=[];j=0
        while j<len(ts):
            node=root;best=None
            for k in range(j,len(ts)):
                if ts[k] not in node:break
                node=node[ts[k]]
                if None in node:best=(k+1,node[None])
            if best:
                end,ids=best
                # Suppress affirmative phrase immediately following a negation.
                # Longer explicit negative aliases (e.g. 不同意) win first.
                before=ts[max(0,j-2):j]
                if not any(x in {"不","没","未","not","never","no"} for x in before):
                    hits.append({"ids":sorted(ids),"span":[j,end]})
                j=end
            else:j+=1
        return hits
    def resolve(self,query,kind):
        return {k for h in self.matches(query,kind) for k in h["ids"]}
    def validate(self):
        for kind,entries in self.entries.items():
            assert len(entries)==len(self.data[kind]),kind
            assert all(v["aliases"] for v in entries.values())
        for key in ("conflicts","related"):
            for p in self.data[key]:
                assert len(p)==2 and p[0]!=p[1] and set(p)<=self.entries["intents"].keys(),p
        assert not ({frozenset(p) for p in self.data["related"]}&self.conflicts)
        return True
