"""Generic, local-only sticker plugin."""
from pathlib import Path
from .service import StickerService

BASE_DESCRIPTION=("Search reaction stickers by desired expression. Use concise keywords or describe the intended reaction; optional intent, emotion, intensity and target refine results. Choose a fitting candidate and copy only its directive into the reply, or send none.")
FREQUENCY={"manual":"","rare":"Use stickers sparingly.","natural":"Use stickers when they naturally fit.","frequent":"Use stickers generously when appropriate.","always":"Try to include a fitting sticker in each reply when appropriate."}
def schema(frequency="natural"):
    return {"name":"sticker_search","description":(BASE_DESCRIPTION+" "+FREQUENCY.get(frequency,FREQUENCY["natural"])).strip(),
        "parameters":{"type":"object","properties":{
        "query":{"type":"string","description":"Desired expression, action, or exact sticker ID."},
        "intent":{"type":"string","description":"Optional short purpose, e.g. comfort, retry, or task.completed."},
        "emotion":{"type":"array","items":{"type":"string"},"description":"Desired emotions in natural language."},
        "intensity":{"type":"integer","minimum":1,"maximum":5,"description":"Desired strength: subtle 1 to exaggerated 5."},
        "target":{"type":"string","enum":["self","recipient","shared","other"]},
        "exclude":{"type":"array","items":{"type":"string"},"description":"Undesired expressions or visual features."},
        "limit":{"type":"integer","minimum":1,"maximum":20},
        "variants":{"type":"boolean","description":"Include closely related visual variants."},
        "platform":{"type":"string","description":"Eventual delivery platform for media formatting only (e.g. telegram, photon). Set explicitly when a detached Cron task provides a target; real chat or Cron delivery targets take precedence. Does not route messages."},
        "mode":{"type":"string","enum":["auto","photo","mixed"],"description":"Use mixed/photo when sending other images in the same reply."}},
        "required":["query"],"additionalProperties":False}}
def register(ctx):
    from hermes_constants import get_hermes_home
    from gateway.session_context import get_session_env
    try:
        from gateway.session_context import bound_session_env as cron_session_env
    except ImportError:
        cron_session_env=get_session_env
    path=ctx.get_config("catalog_path") or str(get_hermes_home()/"assets"/"stickers"/"catalog.json")
    enabled=ctx.get_config("usage_enabled",True)
    rotation=ctx.get_config("rotation",True)
    frequency=ctx.get_config("frequency","natural")
    if type(enabled) is not bool or type(rotation) is not bool:
        raise ValueError("usage_enabled and rotation must be booleans")
    if not isinstance(frequency,str) or frequency not in FREQUENCY:
        raise ValueError("Invalid sticker frequency preference")
    usage_path=ctx.get_config("usage_path") or get_hermes_home()/"state"/"hermes-stickers.sqlite3"
    service=StickerService(Path(path).expanduser(),Path(__file__).parent/"spec"/"taxonomy.json",locale=ctx.get_config("locale","en"),usage_path=Path(usage_path).expanduser() if enabled else None,rotation=rotation,asset_root=ctx.get_config("asset_root") or None)
    def handle(args,**kwargs):
        platform=get_session_env("HERMES_SESSION_PLATFORM") or "unknown"
        session=kwargs.get("session_id") or get_session_env("HERMES_SESSION_ID") or None
        return service.handle(args,platform=platform,session=session,cron_platform=cron_session_env("HERMES_CRON_AUTO_DELIVER_PLATFORM"))
    tool=schema(frequency)
    ctx.register_tool(name="sticker_search",toolset="stickers",schema=tool,handler=handle,description=tool["description"])
    if enabled:
        def observe(assistant_response=None,session_id=None,turn_id=None,**kwargs):
            if not isinstance(assistant_response,str) or "MEDIA:" not in assistant_response:return
            if not session_id or not turn_id:return
            from gateway.platforms.base import BasePlatformAdapter
            media,_=BasePlatformAdapter.extract_media(assistant_response)
            service.usage_call("record_emitted",[Path(p).as_posix() for p,_ in media],session_id,turn_id)
        ctx.register_hook("post_llm_call",observe)
