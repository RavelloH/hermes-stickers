"""Opt-in Hermes integration smoke test. Run using Hermes's Python environment."""
import argparse,json,os,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hermes-root",required=True,type=Path)
    args=parser.parse_args()
    sys.path.insert(0,str(args.hermes_root.resolve()))
    with tempfile.TemporaryDirectory(prefix="stickers-hermes-test-") as tmp:
        home=Path(tmp).resolve()
        os.environ["HERMES_HOME"]=str(home)
        pack=home/"assets/stickers";pack.mkdir(parents=True)
        (pack/"catalog.json").write_text(json.dumps({"schema_version":1,"stickers":[{"id":"demo-smile","labels":{"en":"Smile"},"files":{"png":"smile.png"}}]}),encoding="utf-8")
        # This exercises path resolution, not image decoding or channel delivery.
        (pack/"smile.png").write_bytes(b"fixture")
        (home/"config.yaml").write_text("plugins:\n  entries:\n    hermes-stickers:\n      settings:\n        frequency: manual\n",encoding="utf-8")
        old=home/"old-stickers-fixture";old.mkdir()
        (old/"__init__.py").write_text("def register(ctx):\n    ctx.register_tool(name='legacy_sticker_fixture',toolset='legacy_sticker_fixture',schema={'name':'legacy_sticker_fixture','description':'Test fixture','parameters':{'type':'object','properties':{}}},handler=lambda args,**kwargs:'fixture-ok',description='Test fixture')\n",encoding="utf-8")
        from hermes_cli.plugins import PluginManager,PluginManifest
        from tools.registry import registry
        m=PluginManager(scope_key=str(home),owner_home=home)
        scope=m.scope_key
        legacy=PluginManifest(name="old-stickers-fixture",source="user",path=str(old),provides_tools=["legacy_sticker_fixture"])
        new=PluginManifest(name="hermes-stickers",source="user",path=str(ROOT),provides_tools=["sticker_search"],provides_hooks=["post_llm_call"])
        def has(name):return registry.get_entry(name,scope=scope) is not None
        try:
            m._load_plugin(legacy)
            assert has("legacy_sticker_fixture") and not has("sticker_search")
            assert registry.dispatch("legacy_sticker_fixture",{},scope=scope)=="fixture-ok"
            assert m.unload("old-stickers-fixture") and not has("legacy_sticker_fixture")
            m._load_plugin(new)
            assert has("sticker_search") and not has("legacy_sticker_fixture")
            assert m.has_hook("post_llm_call") and not m.has_hook("pre_llm_call")
            result=json.loads(registry.dispatch("sticker_search",{"query":"demo-smile"},scope=scope))
            assert result["matched"] and result["candidates"][0]["id"]=="demo-smile",result
            assert m.unload("hermes-stickers") and not has("sticker_search")
            assert not m.has_hook("post_llm_call")
            m._load_plugin(legacy)
            assert has("legacy_sticker_fixture") and not has("sticker_search")
            assert registry.dispatch("legacy_sticker_fixture",{},scope=scope)=="fixture-ok"
            print("Hermes isolated registry lifecycle: PASS")
        finally:
            m.unload()
if __name__=="__main__":main()
