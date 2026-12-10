"""Search v2: bounded evidence, intent-aware recall, and optional preferences."""
from collections import defaultdict
from pathlib import Path
import math,re,json
from .taxonomy import Taxonomy, normalize, tokens
STOP=set("i me my you your a an the am is are was were be to of for in on it this that with and or at so very really just can could would should do does did have has had".split())
def grams(s):
    out=set()
    for x in re.findall(r"[a-z0-9]+|[\u3400-\u9fff]+",normalize(s)):
        if re.fullmatch(r"[a-z0-9]+",x):
            if x not in STOP and len(x)>1:out.add(x)
        else:
            out.update(x[j:j+n] for n in (2,3,4) for j in range(len(x)-n+1))
    return out

from .selector import Candidate,Preferences,choose

# Query vocabulary is not the agent prompt. It is maintained locally.
QUERY_ALIASES={
 "task.start":["准备好了","准备就绪","ready to start","ready to begin"],
 "communication.ask_help":["帮我一下","帮我","能帮我","could you help","can you help"],
 "communication.listen":["继续讲","继续说吧","go on","keep talking"],
 "communication.disagree":["并不同意","并不赞同","不太同意","do not agree","don't agree"],
 "task.retry":["再试","再来一次","继续试","try once more"],
 "empathy.congratulate":["为对方开心","替你高兴","为你高兴","congrats"],
 "empathy.reassure":["不用着急","不用担心","don't worry","do not worry"],
}
QUERY_ALIASES["communication.disagree"] += ["不赞成","不大赞成","not in agreement"]
QUERY_ALIASES["task.near_completion"] = ["还差一点","最后一点","快结束","nearly finished","almost finished"]
QUERY_ALIASES["task.verify"] = ["检查项","检查通过","核验通过","all checks passed","checks passed"]
QUERY_ALIASES["developer.debug"] = ["看日志","查日志","检查日志","inspect logs","read logs"]
QUERY_ALIASES["task.waiting"] = ["give me a moment","稍等片刻","等我一下"]
QUERY_ALIASES["cognition.uncertain"] = ["unsure","not certain","没准","没把握"]
QUERY_ALIASES["empathy.reassure"] += ["不要担心","无需担心","不要着急"]
QUERY_ALIASES["communication.pause"] = ["马上回来","一会回来","暂离","be right back","brb"]
VISUAL_CUES={
 "teacup":("茶杯","热茶","递茶","喝茶","cup of tea","teacup"),
 "peek":("偷偷看","偷看","探头","peek","peeking"),
 "offer":("递给","递出","递杯","递茶","递纸巾","hand you","offer"),
 "laptop":("笔记本电脑","敲电脑","laptop"),
 "magnifying_glass":("放大镜","magnifying glass"),
 "birthday_cake":("生日蛋糕","birthday cake"),
 "undo_button":("撤销","撤回","undo"),
 "v_sign":("比耶","剪刀手","peace sign","v sign"),
 "thumbs_up":("竖拇指","大拇指","thumbs up"),
 "wave":("挥手","wave"),
 "finger_heart":("指尖比心","手指比心","finger heart"),
 "head_pat":("摸摸头","摸头","head pat"),
 "hug_knees":("抱膝","抱住膝盖","hug knees"),
 "game_controller":("游戏手柄","game controller"),
 "clap":("鼓掌","拍手","clap"),
 "checklist":("清单","checklist"),
 "log_paper":("日志","log paper"),
}
def visual_cues(q):
    return {key for key,words in VISUAL_CUES.items() if any((re.search(r"(?<![a-z0-9])"+re.escape(w)+r"(?![a-z0-9])",q) if w.isascii() else w in q) for w in words)}
EMOTION_ALIASES={"孤单":"loneliness","轻轻笑":"joy","浅浅笑":"joy","微笑":"joy"}
INTENSITY=[(1,("微微","稍微","淡淡","轻轻","slightly","subtle","a little")),
           (2,("有些","有点","温和","温柔","gently","mildly")),
           (4,("非常","特别","十分","very","really")),
           (5,("极其","超级","夸张","extremely"))]
STYLE={"夸张":"exaggerated","搞笑":"playful","嘲讽":"sarcastic","温柔":"gentle","严肃":"serious"}
def resolve_query(tax,q):
    q=normalize(q)
    intents=tax.resolve(q,"intents")
    for k,words in QUERY_ALIASES.items():
        for w in words:
            if re.fullmatch("[a-z ']+",w):
                hit=re.search(r"(?<![a-z])"+re.escape(w)+r"(?![a-z])",q)
            else:hit=w in q
            if hit:intents.add(k)
    emo=tax.resolve(q,"emotions")
    emo.update(e for w,e in EMOTION_ALIASES.items() if w in q and not any(n+w in q for n in ("不","没","未")))
    # Suppress isolated negated affect rather than invent an opposite emotion.
    negated=set()
    for k,e in tax.entries["emotions"].items():
        for w in e["aliases"]:
            if re.fullmatch("[a-z ]+",w):
                if re.search(r"\b(?:not|never)\s+(?:very\s+|really\s+)?"+re.escape(w)+r"\b",q):negated.add(k)
            elif any(p+w in q for p in ("不","并不","没有","不太")):negated.add(k)
    emo-=negated
    level=next((n for n,words in INTENSITY if any(w in q for w in words)),None)
    # Explicit recipient/self language only; no inference from mere mention of "you".
    target=("recipient" if re.search(r"为你|替你|担心你|for you|about you",q)
            else "self" if re.search(r"我已经|我准备|^我(?:有点|有些|很)|\bi (?:am|feel|will)\b",q) else None)
    return intents,emo,negated,level,target

class SearchEngine:
    def __init__(self,catalog,tax):
        self.tax=tax
        self.items={x["id"]:x for x in catalog["stickers"]}
        if len(self.items)!=len(catalog["stickers"]):raise ValueError("duplicate ID")
        self.labels=defaultdict(set);self.aliases=defaultdict(set);self.post=defaultdict(dict)
        self.phrases=defaultdict(dict);self.visual_index=defaultdict(set);self.visual_features={}
        self.semantic=defaultdict(dict);self.emotion_index=defaultdict(set)
        self.hints={};self.verified={};self.emotions={};self.target_hints={};self.intensity_hints={}
        for i,x in self.items.items():
            visual=x.get("visual",{})
            self.visual_features[i]=set(visual.get("gestures",[])+visual.get("objects",[])+visual.get("features",[]))
            for v in self.visual_features[i]:self.visual_index[v].add(i)
            labels=list(x["labels"].values());aliases=[a for vs in x.get("aliases",{}).values() for a in vs]
            for text,w,exact in [(v,3.,self.labels) for v in labels]+[(v,1.5,self.aliases) for v in aliases]+[(v,.6,None) for v in x.get("descriptions",{}).values()]:
                if exact is not None:
                    phrase=normalize(text);exact[phrase].add(i)
                    if len(phrase)>=2 and (not phrase.isascii() or len(phrase)>=4) and phrase not in {"开心","工作","任务","你好","happy","good","done","nice"}:
                        self.phrases[phrase][i]=max(self.phrases[phrase].get(i,0),w/3)
                for g in grams(text):self.post[g][i]=max(self.post[g].get(i,0),w)
            hint=set().union(*(tax.resolve(v,"intents") for v in labels))
            uses={v["id"]:v for v in x.get("intents",[])}
            self.hints[i]=hint;self.verified[i]=uses
            if x.get("annotation",{}).get("status")!="reviewed":
                for k in hint:self.semantic[k][i]=.55
            for k,v in uses.items():self.semantic[k][i]={"primary":.78,"secondary":.64,"contextual":.40}[v["relevance"]]
            em=x.get("emotion",{})
            known=set(([em["primary"]] if "primary" in em else [])+em.get("secondary",[]))
            inferred=set().union(*(tax.resolve(v,"emotions") for v in labels))
            self.emotions[i]=known or inferred
            for e in self.emotions[i]:self.emotion_index[e].add(i)
            # Weak legacy cue, never stored as a reviewed annotation.
            joined=" ".join(labels)
            self.intensity_hints[i]=next((n for n,words in [(1,("微微","淡淡","略微","轻轻")),(2,("温柔","轻度","小小","平静")),(4,("大笑","狂喜","大哭","暴怒")),(5,("崩溃","狂怒"))] if any(w in joined for w in words)),None)
            self.target_hints[i]= "recipient" if re.search(r"为你|等你|关心你|你准备|给你|安慰你",joined) else None
        self.idf={t:math.log(1+(len(self.items)-len(p)+.5)/(len(p)+.5)) for t,p in self.post.items()}
        self.phrase_trie={}
        for phrase in self.phrases:
            node=self.phrase_trie
            for tok in tokens(phrase):node=node.setdefault(tok,{})
            node.setdefault(None,[]).append(phrase)
    def match_phrases(self,q):
        ts=tokens(q);found=set()
        for j in range(len(ts)):
            node=self.phrase_trie
            for t in ts[j:]:
                if t not in node:break
                node=node[t];found.update(node.get(None,()))
        return found
    def search(self,q,limit=5,emotion=(),intensity=None,target=None,exclude=(),variants=False,intent=None,available=None,recent=None):
        if not isinstance(q,str) or not q.strip():return []
        if not 1<=limit<=20:raise ValueError("limit")
        if intensity is not None and not 1<=intensity<=5:raise ValueError("intensity")
        if q in self.items and intent is None:return [q] if available is None or q in available else []
        qn=normalize(q)

        intents,em,negated,level,target_hint=resolve_query(self.tax,qn)
        explicit=qn if qn in self.tax.entries["intents"] else None
        if intent is not None:
            if not isinstance(intent,str):raise ValueError("intent must be a string")
            if intent in self.tax.entries["intents"]:explicit=intent
            else:
                resolved=self.tax.resolve(intent,"intents")
                if len(resolved)!=1:raise ValueError("unknown or ambiguous intent")
                explicit=next(iter(resolved))
        if explicit:intents={explicit}
        # Conservative protection for negated task assertions. A rejected
        # state is not evidence for its opposite. Explicit intent wins.
        blocked=set()
        if not explicit:
            if re.search(r"\b(?:not|never|won't|will not)\s+(?:(?:going to|gonna|ever|just)\s+){0,2}(?:give up|abandon|quit)\b|不(?:会|想|打算|愿意|能|要)?放弃|绝不放弃",qn):
                blocked.add("task.abandoned")
            if re.search(r"\b(?:not|never)\s+(?:(?:yet|fully|quite|completely|actually)\s+){0,2}(?:done|finished|completed)\b|(?:还没|尚未|没有|还不能说|不能算|还不算)(?:已经|全部|完全)?(?:完成|结束|搞定)",qn):
                blocked.add("task.completed")
            intents-=blocked
            if blocked and not intents and not em and not emotion:return []
        mixed=any(pair<=intents for pair in self.tax.conflicts)
        if mixed and not explicit:intents=set()
        # A pure negated emotion is not a request for a specific positive reaction.
        if negated and not intents and not em and not emotion:return []
        if isinstance(emotion,str):emotion=[emotion]
        requested=set().union(*(self.tax.resolve(v,"emotions") for v in emotion)) if emotion else em
        qg=grams(qn);known=qg & self.idf.keys()
        den=sum(self.idf[t] for t in sorted(known))
        # Partial matches with many unknown grams must not look like exact matches.
        coverage=len(known)/max(1,len(qg))
        lexical=defaultdict(float)
        if den:
            for t in sorted(known):
                for i,w in self.post[t].items():lexical[i]+=self.idf[t]*w/(3*den)*(.65+.35*coverage)
        # Distinctive complete phrases survive verbose queries.
        phrase_scores=defaultdict(float)
        for phrase in sorted(self.match_phrases(qn)):
            post=self.phrases[phrase]
            specificity=min(1.,len(phrase)/4)
            rarity=1/(1+math.log1p(len(post)-1)*.35)
            for i,w in post.items():
                val=(.43+.20*w)*specificity*rarity
                if len(phrase)==2 and not phrase.isascii() and len(post)<=3:val=max(val,.46+.08*w)
                phrase_scores[i]=max(phrase_scores[i],val)
        scores={i:max(v*.88,phrase_scores.get(i,0)) for i,v in lexical.items()}
        for i,v in phrase_scores.items():scores[i]=max(scores.get(i,0),v)
        for i in self.aliases.get(qn,()):scores[i]=max(scores.get(i,0),.90)
        for i in self.labels.get(qn,()):scores[i]=1.
        semantic_ids=set()
        for it in sorted(intents):
            for i,w in self.semantic.get(it,{}).items():
                semantic_ids.add(i)
                scores[i]=max(scores.get(i,0),w+.12*lexical.get(i,0)+.10*phrase_scores.get(i,0))
        if requested and not intents:
            for e in sorted(requested):
                for i in self.emotion_index.get(e,()):
                    meta=self.items[i].get("emotion",{})
                    base=.67 if meta.get("primary")==e else .58
                    scores[i]=max(scores.get(i,0),base+.16*lexical.get(i,0)+.10*phrase_scores.get(i,0))
        # Defaults are ranking preferences, not filters. Explicit agent conditions win.
        tone=set()
        default_level=None
        if not explicit and len(intents)==1:
            it=next(iter(intents))
            if it=="empathy.reassure" and not re.search(r"交给我|包在我|保证|没问题|leave it to me",qn):
                tone={"tenderness","calm"};default_level=2
            elif it=="communication.disagree":
                default_level=2;tone={"calm","embarrassment"}
            elif it=="cognition.uncertain":
                default_level=2;tone={"uncertainty"}
        # Independent visual evidence, only for explicitly mentioned supported features.
        cues=visual_cues(qn)
        visual_ids=set()
        if cues and (not explicit or intent is not None):
            for v in cues:visual_ids.update(self.visual_index.get(v,()))
            for i in visual_ids:
                coverage=len(cues&self.visual_features[i])/len(cues)
                scores[i]=max(scores.get(i,0),.48+.28*coverage+.10*lexical.get(i,0))
        candidates=[]
        for i,s in scores.items():
            x=self.items[i];uses=self.verified[i];known_intents=set(uses) if x.get("annotation",{}).get("status")=="reviewed" else set(uses) or self.hints[i]
            conflict=bool(intents and known_intents and not (known_intents&intents) and all(any(frozenset((j,k)) in self.tax.conflicts for j in known_intents) for k in intents))
            if explicit and i not in semantic_ids:continue
            if blocked and known_intents & blocked and not (known_intents & intents):continue
            # When a recognized intent has direct matches, lexical-only hits are weaker.
            if semantic_ids and i not in semantic_ids and i not in visual_ids:
                s*=.68 if phrase_scores.get(i,0)<.50 else .90
            if requested and not intents and not (requested & self.emotions[i]) and i not in visual_ids and i not in self.labels.get(qn,()):
                s*=.60
            if cues and i in visual_ids and intent is not None:
                s+=.16*len(cues & self.visual_features[i])/len(cues)
            if cues and visual_ids and i not in visual_ids:
                s*=.70
            if tone and not requested:
                primary=self.items[i].get("emotion",{}).get("primary")
                s+=.07 if primary in tone else .025 if tone & self.emotions[i] else 0
            if negated & self.emotions[i] and not (requested & self.emotions[i]):continue
            meta=x.get("emotion",{})
            effective_level=meta.get("intensity",self.intensity_hints[i])
            wanted=intensity or level or default_level
            if wanted is not None and effective_level is not None and (not requested or requested & self.emotions[i]):
                s+=.05*(1-abs(wanted-effective_level)/4)
            ts=frozenset(t for it,v in uses.items() if not intents or it in intents for t in v.get("targets",[]))
            if not ts and self.target_hints[i]:ts=frozenset([self.target_hints[i]])
            fs=frozenset(set(x.get("style_tags",[])) | self.visual_features[i])
            # Strongly prefer matching communicative purposes over mere lexical overlap.
            if (target or target_hint)=="self" and self.target_hints[i]=="recipient" and not uses and i not in semantic_ids:s*=.65
            if conflict or s/1.17<.32:continue
            if available is not None and i not in available:continue
            candidates.append(Candidate(i,min(1.,s/1.17),x.get("variant_family"),frozenset(self.emotions[i]),effective_level,ts,fs,recent=(recent or {}).get(i,0.),conflict=conflict))
        prefs=Preferences(frozenset(requested),intensity or level or default_level,target or target_hint,frozenset(STYLE.get(v,v) for v in exclude))
        return [c.id for c in choose(candidates,prefs,limit=limit,floor=.32,relative_floor=.67,variants=variants)]
