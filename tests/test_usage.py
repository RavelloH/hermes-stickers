import json,sqlite3,unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import test_service
from stickers_plugin.usage import Usage
from stickers_plugin.service import StickerService
from stickers_plugin.selector import Candidate,choose

class UsageTests(unittest.TestCase):
 call=test_service.ServiceTests.call
 save=test_service.ServiceTests.save
 def setUp(self):
  test_service.ServiceTests.setUp(self)
  self.dbpath=self.root/"usage.sqlite3"
  self.service=StickerService(self.path,Path(__file__).resolve().parents[1]/"spec"/"taxonomy.json",usage_path=self.dbpath)
  self.u=self.service.usage
 def test_counts_and_rotation(self):
  c=self.call("happy")["candidates"][0]
  self.call("ZZX998800")
  self.assertEqual(self.u.report()["searches"],2)
  self.assertEqual(self.u.report()["matched"],1)
  self.assertFalse(self.u.recent("session-private"))
  path=c["directive"].split("MEDIA:")[1]
  self.assertEqual(self.u.record_emitted([path,path],"session-private","turn-private"),1)
  self.assertEqual(self.u.record_emitted([path],"session-private","turn-private"),0)
  self.assertEqual(self.u.report()["items"],[{"id":"demo-smile","exposed":1,"emitted":1}])
  self.assertEqual(self.u.recent("session-private"),{"demo-smile":1})
  self.assertFalse(self.u.recent("other-session"))
  self.assertFalse(self.u.record_emitted(["/outside/unknown.png"],"session-private","new-turn"))
  raw=self.dbpath.read_bytes()
  for text in [b"session-private",b"turn-private",b"ZZX998800",b"happy"]:self.assertNotIn(text,raw)
 def test_persist(self):
  c=self.call("happy")["candidates"][0]
  self.u.record_emitted([c["directive"].split("MEDIA:")[1]],"s","t")
  u=Usage(self.dbpath,self.path.as_posix())
  self.assertEqual(u.recent("s"),{"demo-smile":1})
  self.assertEqual(u.report()["searches"],1)
 def test_expired_recent(self):
  c=self.call("happy")["candidates"][0];self.u.record_emitted([c["directive"].split("MEDIA:")[1]],"s","t",now=1)
  self.assertFalse(self.u.recent("s",now=8*86400))
 def test_concurrent(self):
  c=self.call("happy")["candidates"]
  with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(lambda _:self.u.record_search(c),range(20)))
  self.assertEqual(self.u.report()["searches"],21)
  self.assertEqual(self.u.report()["items"][0]["exposed"],21)
 def test_failure_open(self):
  self.service.usage.path=self.root
  self.assertTrue(self.call("happy")["matched"])
 def test_rotation_bound(self):
  self.assertEqual(choose([Candidate("a",.9,recent=1),Candidate("b",.88)])[0].id,"b")
  self.assertEqual(choose([Candidate("a",.9,recent=1),Candidate("b",.8)])[0].id,"a")
 def test_exact_id_ignores_rotation(self):
  c=self.call("happy")["candidates"][0];self.u.record_emitted([c["directive"].split("MEDIA:")[1]],"s","t")
  out=json.loads(self.service.handle({"query":"demo-smile"},session="s"))
  self.assertEqual(out["candidates"][0]["id"],"demo-smile")
