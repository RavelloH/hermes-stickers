import json,unittest,tempfile,copy
from pathlib import Path
import test_service
from stickers_plugin.validation import validate,coverage
from stickers_plugin.legacy import read_legacy
from stickers_plugin.usage import Usage
from stickers_plugin.service import StickerService
class BetaTests(unittest.TestCase):
 save=test_service.ServiceTests.save
 def setUp(self):test_service.ServiceTests.setUp(self)
 def test_bad_metadata(self):
  for key,value in [("emotion",{"primary":"unknown"}),("intents",[{"id":"task.retry","relevance":"wrong"}]),("style_tags",["unknown"]),("files",{"png":"../bad.png"}),("labels",{"en":42}),("visual",{"gestures":"wave"})]:
   a=copy.deepcopy(self.data);a["stickers"][0][key]=value
   self.assertTrue(validate(a,self.service.tax),key)
 def test_duplicate_file(self):
  a=copy.deepcopy(self.data);a["stickers"][1]["files"]={"png":"smile.png"}
  self.assertTrue(validate(a,self.service.tax))
 def test_coverage_only_reviewed(self):
  a=copy.deepcopy(self.data)
  a["stickers"][0]["annotation"]={"status":"reviewed","source":"visual"}
  c=coverage(a,self.service.tax)
  self.assertEqual((c["reviewed"],c["emotion_covered"],c["intent_covered"]),(1,1,0))
 def test_separate_asset_root(self):
  p=self.root/"metadata";p.mkdir();f=p/"catalog.json";f.write_text(json.dumps(self.data))
  s=StickerService(f,Path(__file__).resolve().parents[1]/"spec"/"taxonomy.json",asset_root=self.root)
  self.assertTrue(json.loads(s.handle({"query":"demo-smile"}))["matched"])
 def test_legacy_snapshot(self):
  f=self.root/"legacy.json";f.write_text(json.dumps({"version":1,"total_queries":8,"total_picks":7,"total_sent":6,"queries":{"private":8},"stickers":{"demo-smile":{"picked":7,"sent":6},"obsolete":{"picked":1,"sent":0}}}))
  s=read_legacy(f,{"demo-smile"});u=Usage(self.root/"usage.sqlite3","test")
  u.import_legacy(s);u.import_legacy(s)
  report=u.report();self.assertEqual(report["searches"],0);self.assertEqual(report["items"],[])
  self.assertEqual(report["legacy"]["items"]["demo-smile"],{"picked":7,"emitted":6})
  self.assertEqual(report["legacy"]["unknown_ids"],["obsolete"])
  self.assertNotIn(b"private",u.path.read_bytes())
 def test_invalid_legacy(self):
  f=self.root/"legacy.json";f.write_text(json.dumps({"version":1,"total_queries":-1,"total_picks":7,"total_sent":6,"stickers":{}}))
  with self.assertRaises(ValueError):read_legacy(f,set())
