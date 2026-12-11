import importlib.util,sys,json,tempfile,unittest,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("stickers_plugin",ROOT/"__init__.py",submodule_search_locations=[str(ROOT)])
mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
from stickers_plugin.service import StickerService,media_file
from stickers_plugin.engine import SearchEngine
class ServiceTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.root=Path(self.tmp.name).resolve();self.path=self.root/"catalog.json"
  self.data={"schema_version":1,"stickers":[
   {"id":"demo-smile","labels":{"en":"Smile"},"descriptions":{"en":"A gentle smile."},"aliases":{"en":["happy"]},"emotion":{"primary":"joy","intensity":1},"files":{"png":"smile.png","webp":"smile.webp"}},
   {"id":"demo-retry","labels":{"en":"Try again"},"intents":[{"id":"task.retry","relevance":"primary","targets":["self"]}],"files":{"png":"retry.png"}},
   {"id":"demo-gone","labels":{"en":"Try again"},"intents":[{"id":"task.retry","relevance":"primary"}],"files":{"png":"missing.png"}}]}
  for f in ["smile.png","smile.webp","retry.png"]:(self.root/f).write_bytes(b"test fixture")
  self.save();self.service=StickerService(self.path,ROOT/"spec"/"taxonomy.json")
 def save(self):self.path.write_text(json.dumps(self.data),encoding="utf-8")
 def call(self,q,platform="unknown",**kwargs):return json.loads(self.service.handle({"query":q,**kwargs},platform))
 def test_lazy_media(self):
  from unittest.mock import patch
  from stickers_plugin import service
  with patch.object(service,"delivery",wraps=service.delivery) as f:
   self.call("demo-smile")
   self.assertEqual(f.call_count,1)
 def test_generic_pack(self):self.assertEqual(self.call("happy")["candidates"][0]["id"],"demo-smile")
 def test_explicit_intent(self):self.assertEqual([x["id"] for x in self.call("continue",intent="task.retry")["candidates"]],["demo-retry"])
 def test_telegram(self):self.assertTrue(self.call("demo-smile","telegram")["candidates"][0]["directive"].startswith("[[as_document]]\nMEDIA:"))
 def test_discord(self):self.assertTrue(self.call("demo-smile","discord")["candidates"][0]["directive"].endswith(".webp"))
 def test_photon(self):self.assertTrue(self.call("demo-smile","photon")["candidates"][0]["directive"].endswith(".png"))
 def test_delivery_platform_resolution(self):
  cases=[("unknown","telegram",None,True),("","telegram",None,True),("local","telegram","photon",True),("cron",None,"telegram",True),("cron","telegram",None,True),("cron","telegram","photon",True),("cron","photon","telegram",False),("cron","local","telegram",True),("photon","telegram","telegram",False),("telegram",None,"photon",True),("cron",None,None,False)]
  for session,cron,requested,webp in cases:
   with self.subTest(session=session,cron=cron,requested=requested):
    args={"query":"demo-smile"}
    if requested is not None:args["platform"]=requested
    result=json.loads(self.service.handle(args,platform=session,cron_platform=cron))
    directive=result["candidates"][0]["directive"]
    self.assertEqual(directive.endswith(".webp"),webp)
    self.assertEqual(directive.startswith("[[as_document]]"),webp)
  for invalid in [None,[],"","telegram:123","a b"]:
   self.assertIn("error",json.loads(self.service.handle({"query":"demo-smile","platform":invalid},platform="cron")))
  self.assertTrue(json.loads(self.service.handle({"query":"demo-smile","platform":"telegram","mode":"mixed"},platform="cron"))["candidates"][0]["directive"].endswith(".png"))
 def test_mixed(self):self.assertTrue(self.call("demo-smile","telegram",mode="mixed")["candidates"][0]["directive"].endswith(".png"))
 def test_missing(self):self.assertFalse(self.call("demo-gone")["matched"])
 def test_deleted(self):
  self.call("demo-smile");(self.root/"smile.png").unlink();(self.root/"smile.webp").unlink()
  self.assertFalse(self.call("demo-smile")["matched"])
 def test_reload(self):
  self.call("demo-smile");self.data["stickers"][0]["labels"]["en"]="Gentle smile";self.save()
  self.assertEqual(self.call("demo-smile")["candidates"][0]["label"],"Gentle smile")
 def test_escape(self):
  for p in ["../a.png","C:/outside.png","/outside.png","a/../../b.png","a\nb.png"]:
   self.assertIsNone(media_file(self.root,p,"png"))
 def test_duplicate(self):
  self.data["stickers"].append(self.data["stickers"][0]);self.save()
  self.assertIn("error",self.call("happy"))
 def test_invalid(self):
  for args in [{"query":""},{"query":"happy","limit":True},{"query":"happy","emotion":"joy"},{"query":"happy","intensity":6}]:
   self.assertIn("error",json.loads(self.service.handle(args)))
 def test_no_match(self):self.assertFalse(self.call("ZZX998800")["matched"])
 def test_output_compact(self):
  c=self.call("demo-smile")["candidates"][0]
  self.assertEqual(set(c),{"id","label","description","directive"})
 def test_schema(self):
  self.assertNotIn("sparingly",mod.schema("manual")["description"])
  self.assertIn("sparingly",mod.schema("rare")["description"])
if __name__=="__main__":unittest.main()
