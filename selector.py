"""Experimental selector: relevance gates before optional preferences and diversity."""
from dataclasses import dataclass, field
from typing import FrozenSet, Optional

@dataclass(frozen=True)
class Candidate:
    id: str
    relevance: float  # calibrated semantic/lexical relevance, not probability
    family: Optional[str] = None
    emotions: FrozenSet[str] = frozenset()
    intensity: Optional[int] = None
    targets: FrozenSet[str] = frozenset()
    features: FrozenSet[str] = frozenset()
    recent: float = 0.0
    available: bool = True
    conflict: bool = False

@dataclass(frozen=True)
class Preferences:
    emotions: FrozenSet[str] = frozenset()
    intensity: Optional[int] = None
    target: Optional[str] = None
    exclude: FrozenSet[str] = frozenset()
    strict_exclude: FrozenSet[str] = frozenset()

def choose(candidates, prefs=Preferences(), *, limit=5, floor=.45, relative_floor=.70, variants=False):
    if not 1 <= limit <= 20:
        raise ValueError("limit must be 1..20")
    if not 0 <= floor <= 1 or not 0 <= relative_floor <= 1:
        raise ValueError("floors must be in [0,1]")
    if prefs.intensity is not None and not 1 <= prefs.intensity <= 5:
        raise ValueError("intensity must be 1..5")
    viable=[c for c in candidates if c.available and not c.conflict
            and 0 <= c.relevance <= 1 and c.relevance >= floor
            and not(c.features & prefs.strict_exclude)]
    if not viable:return []
    best=max(c.relevance for c in viable)
    eligible=[c for c in viable if c.relevance >= best*relative_floor]
    def score(c):
        # Missing metadata is neutral; preference bonuses/penalties are bounded.
        s=c.relevance
        if prefs.emotions and c.emotions:
            s+=.08*(2*len(prefs.emotions&c.emotions)/len(prefs.emotions)-1)
        if prefs.intensity is not None and c.intensity is not None:
            s-=.08*abs(prefs.intensity-c.intensity)/4
        if prefs.target and c.targets:
            s+=.04 if prefs.target in c.targets else -.04
        s-=.08*bool(prefs.exclude & c.features)
        s-=.04*max(0,min(1,c.recent))
        return s
    ordered=sorted(eligible,key=lambda c:(-score(c),-c.relevance,c.id))
    result=[]; seen=set()
    for c in ordered:
        if not variants and c.family is not None and c.family in seen:continue
        result.append(c)
        if c.family is not None:seen.add(c.family)
        if len(result)>=limit:break
    return result
