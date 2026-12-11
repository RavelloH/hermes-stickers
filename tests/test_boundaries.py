import copy,importlib,json,sys,tempfile,types,unittest
from pathlib import Path
from unittest.mock import patch
import test_service
import test_manage
from stickers_plugin.validation import validate

class Boundaries(unittest.TestCase):
    save=test_service.ServiceTests.save
    def setUp(self):test_service.ServiceTests.setUp(self)
    def test_unicode_import(self):
        folder=self.root/"unicode";folder.mkdir()
        for stem in ("开心","思考","开心一点"):
            for ext in ("png","webp"):
                (folder/(stem+"."+ext)).write_bytes(b"fixture")
        test_manage.m.import_pack(folder,"unicode-demo","zh-CN")
        a=json.loads((folder/"catalog.json").read_text(encoding="utf-8"))
        self.assertEqual(len({x["id"] for x in a["stickers"]}),3)
        self.assertEqual({x["labels"]["zh-CN"] for x in a["stickers"]},{"开心","思考","开心一点"})
        self.assertTrue(all(len(x["files"])==2 for x in a["stickers"]))
        self.assertFalse(validate(a,self.service.tax))
    def test_invalid_args(self):
        for extra in [{"unexpected":1},{"intent":None},{"intent":""},{"intent":"x"*161},{"variants":"false"}]:
            self.assertIn("error",json.loads(self.service.handle({"query":"happy",**extra})))
    def test_review_requires_nonblank_description(self):
        a=copy.deepcopy(self.data);a["stickers"][0].update(annotation={"status":"reviewed"},descriptions={"en":" "})
        self.assertTrue(validate(a,self.service.tax))
    def test_secondary_emotion_search(self):
        self.data["stickers"][0]["emotion"]={"secondary":["joy"],"intensity":1}
        self.data["stickers"][0]["labels"]={"en":"Example"}
        self.data["stickers"][0]["aliases"]={}
        self.save()
        result=json.loads(self.service.handle({"query":"joy","emotion":["joy"]}))
        self.assertEqual(result["candidates"][0]["id"],"demo-smile")
    def test_config_and_no_dynamic_hooks(self):
        mod=sys.modules["stickers_plugin"]
        class Context:
            def __init__(self,settings):
                self.settings=settings;self.tools={};self.hooks={}
            def get_config(self,k,default=None):return self.settings.get(k,default)
            def register_tool(self,**kw):self.tools[kw["name"]]=kw
            def register_hook(self,name,fn):self.hooks[name]=fn
        modules={"hermes_constants":types.SimpleNamespace(get_hermes_home=lambda:self.root),"gateway.session_context":types.SimpleNamespace(get_session_env=lambda _:None)}
        with patch.dict(sys.modules,modules):
            ctx=Context({"catalog_path":str(self.path),"usage_enabled":False,"frequency":"manual"})
            mod.register(ctx)
            self.assertEqual(list(ctx.tools),["sticker_search"]);self.assertFalse(ctx.hooks)
            self.assertTrue(json.loads(ctx.tools["sticker_search"]["handler"]({"query":"happy"}))["matched"])
            with patch.dict(sys.modules,{"gateway.session_context":types.SimpleNamespace(get_session_env=lambda k:{"HERMES_SESSION_PLATFORM":"cron","HERMES_CRON_AUTO_DELIVER_PLATFORM":"telegram"}.get(k))}):
                cron_ctx=Context({"catalog_path":str(self.path),"usage_enabled":False})
                mod.register(cron_ctx)
                result=json.loads(cron_ctx.tools["sticker_search"]["handler"]({"query":"happy"}))
                self.assertTrue(result["candidates"][0]["directive"].startswith("[[as_document]]"))
            self.assertFalse((self.root/"state").exists())
            ctx=Context({"catalog_path":str(self.path)})
            mod.register(ctx);self.assertEqual(set(ctx.hooks),{"post_llm_call"})
            for settings in [{"frequency":"invalid"},{"usage_enabled":"false"},{"rotation":1}]:
                with self.assertRaises(ValueError):mod.register(Context(settings))
