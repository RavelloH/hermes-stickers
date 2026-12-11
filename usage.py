"""Local aggregate usage and short-lived pseudonymous rotation state."""
import hashlib, sqlite3, time, json, threading
from contextlib import contextmanager
from pathlib import Path

def digest(value):
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()

class Usage:
    def __init__(self,path,namespace):
        self.path=Path(path)
        self.ns=digest(namespace)
        self._init_lock=threading.Lock()
        self._initialized=None
    @contextmanager
    def db(self, *, write=False):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        c=sqlite3.connect(self.path,timeout=5.0)
        try:
            # WAL keeps readers independent of writers. Schema initialization is
            # once per instance, not once per search. DB must be on local storage.
            with self._init_lock:
                if self._initialized != self.path:
                    for attempt in range(3):
                        try:
                            c.execute("PRAGMA journal_mode=WAL").fetchone()
                            c.executescript("""
CREATE TABLE IF NOT EXISTS totals(ns TEXT PRIMARY KEY, searches INTEGER NOT NULL, matched INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS items(ns TEXT, id TEXT, exposed INTEGER NOT NULL, emitted INTEGER NOT NULL, PRIMARY KEY(ns,id));
CREATE TABLE IF NOT EXISTS media(ns TEXT, path_hash TEXT, id TEXT, PRIMARY KEY(ns,path_hash));
CREATE TABLE IF NOT EXISTS seen(ns TEXT, session TEXT, turn TEXT, id TEXT, at REAL, PRIMARY KEY(ns,session,turn,id));
CREATE TABLE IF NOT EXISTS legacy_snapshot(ns TEXT PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS recent(ns TEXT, session TEXT, id TEXT, at REAL, PRIMARY KEY(ns,session,id));
""")
                            self._initialized=self.path
                            break
                        except sqlite3.OperationalError as e:
                            if attempt==2 or not any(w in str(e).lower() for w in ("locked","busy")):raise
                            time.sleep(.03*(attempt+1))
            with c:
                # Acquire the write lock before any reads; avoid a deferred read-to-write upgrade.
                if write:c.execute("BEGIN IMMEDIATE")
                yield c
        finally:c.close()
    def record_search(self,candidates):
        with self.db(write=True) as c:
            c.execute("INSERT INTO totals VALUES(?,1,?) ON CONFLICT(ns) DO UPDATE SET searches=searches+1,matched=matched+excluded.matched",(self.ns,int(bool(candidates))))
            for x in candidates:
                i=x["id"];p=x["directive"].split("MEDIA:",1)[1]
                c.execute("INSERT INTO items VALUES(?,?,1,0) ON CONFLICT(ns,id) DO UPDATE SET exposed=exposed+1",(self.ns,i))
                c.execute("INSERT INTO media VALUES(?,?,?) ON CONFLICT(ns,path_hash) DO UPDATE SET id=excluded.id",(self.ns,digest(p),i))
    def recent(self,session,now=None):
        if not session or not self.path.exists():return {}
        now=time.time() if now is None else now
        with self.db() as c:
            rows=c.execute("SELECT id FROM recent WHERE ns=? AND session=? AND at>=? ORDER BY at DESC,id LIMIT 6",(self.ns,digest(session),now-7*86400)).fetchall()
        return {i:1-j/6 for j,(i,) in enumerate(rows)}
    def record_emitted(self,paths,session,turn,now=None):
        if not paths or not session or not turn or not self.path.exists():return 0
        now=time.time() if now is None else now
        sh=digest(session);th=digest(turn);n=0
        with self.db(write=True) as c:
            ids=set()
            for p in set(paths):
                row=c.execute("SELECT id FROM media WHERE ns=? AND path_hash=?",(self.ns,digest(p))).fetchone()
                if row:ids.add(row[0])
            for i in sorted(ids):
                inserted=c.execute("INSERT OR IGNORE INTO seen VALUES(?,?,?,?,?)",(self.ns,sh,th,i,now)).rowcount
                if not inserted:continue
                c.execute("INSERT INTO items VALUES(?,?,0,1) ON CONFLICT(ns,id) DO UPDATE SET emitted=emitted+1",(self.ns,i))
                c.execute("INSERT INTO recent VALUES(?,?,?,?) ON CONFLICT(ns,session,id) DO UPDATE SET at=max(at,excluded.at)",(self.ns,sh,i,now))
                n+=1
            c.execute("DELETE FROM recent WHERE ns=? AND at<?",(self.ns,now-7*86400))
            c.execute("DELETE FROM seen WHERE ns=? AND at<?",(self.ns,now-7*86400))
            c.execute("DELETE FROM recent WHERE ns=? AND session=? AND id NOT IN (SELECT id FROM recent WHERE ns=? AND session=? ORDER BY at DESC,id LIMIT 6)",(self.ns,sh,self.ns,sh))
            c.execute("DELETE FROM recent WHERE ns=? AND session NOT IN (SELECT session FROM recent WHERE ns=? GROUP BY session ORDER BY max(at) DESC,session LIMIT 256)",(self.ns,self.ns))
        return n
    def import_legacy(self,snapshot):
        with self.db(write=True) as c:
            c.execute("INSERT INTO legacy_snapshot VALUES(?,?) ON CONFLICT(ns) DO UPDATE SET data=excluded.data",(self.ns,json.dumps(snapshot,ensure_ascii=False,separators=(",",":"))))
    def report(self):
        if not self.path.exists():return {"searches":0,"matched":0,"items":[]}
        with self.db() as c:
            row=c.execute("SELECT searches,matched FROM totals WHERE ns=?",(self.ns,)).fetchone() or (0,0)
            items=[{"id":i,"exposed":e,"emitted":m} for i,e,m in c.execute("SELECT id,exposed,emitted FROM items WHERE ns=? ORDER BY emitted DESC,exposed DESC,id",(self.ns,))]
            legacy=c.execute("SELECT data FROM legacy_snapshot WHERE ns=?",(self.ns,)).fetchone()
        report={"searches":row[0],"matched":row[1],"items":items}
        if legacy:report["legacy"]=json.loads(legacy[0])
        return report
