<div align="center">

# Hermes Stickers

**Let your Agent express itself.**

Give your Hermes Agent its own reaction stickers — expressive, context-aware,
and chosen by the Agent itself.

![Status](https://img.shields.io/badge/status-beta-orange)
![Release](https://img.shields.io/github/v/release/RavelloH/hermes-stickers?include_prereleases)
![Tests](https://github.com/RavelloH/hermes-stickers/actions/workflows/tests.yml/badge.svg)
![License](https://img.shields.io/badge/license-MIT-blue)
![Hermes Agent](https://img.shields.io/badge/Hermes-Agent-555555)

</div>

> [!NOTE]
> **Beta:** bring your own sticker pack. Tested with Hermes Agent v0.23.6
> in an isolated environment. Live channel delivery and behavior across
> different models are not yet fully validated.

## Make it expressive

Give your Agent a sticker pack and let it choose how to express itself.

> "Use more gentle reactions in casual conversations."

> "Find a sticker that expresses quiet determination."

> "No stickers in this reply, please."

- **Local-first** — Intent, emotion, text and visual search; no mandatory model API or vector database.
- **Agent-driven** — Compact candidates, optional query conditions, no per-turn reminders.
- **Natural variety** — Optional recent-use ranking preferences, never a sending quota.
- **Your own pack** — Import PNG/WebP files, annotate them and inspect coverage.
- **Privacy-conscious** — Optional local usage statistics, no stored queries or chat text.

## Install

Requires a compatible Hermes Agent installation. Start with Hermes v0.23.6,
the version used for isolated integration tests.

```sh
hermes plugins install RavelloH/hermes-stickers --enable
```

For manual installation, clone the repository into
`<HERMES_HOME>/plugins/hermes-stickers` and run
`hermes plugins enable hermes-stickers`.

For Docker, run Hermes commands inside the container and ensure the media
directory is accessible to Hermes.

## Add your stickers

From the installed plugin directory, with Python 3.10+:

```sh
python manage.py import /path/to/pack --pack-id my-character
python manage.py validate /path/to/pack/catalog.json --all-formats
```

The importer creates a draft catalog, pairs same-stem PNG/WebP files, and
never overwrites an existing catalog. File-derived labels are not visual
annotations. No character pack is bundled.

Configure the active Hermes profile:

```yaml
plugins:
  enabled:
    - hermes-stickers
  entries:
    hermes-stickers:
      settings:
        catalog_path: /path/to/pack/catalog.json
        locale: en
        frequency: natural
        usage_enabled: true
        rotation: true
```

Enable the `stickers` toolset for your Agent if it is not already available,
then reload the Gateway or start a fresh session as appropriate. The media
root can be configured separately using `asset_root`. Media paths must be
accessible to Hermes and contain no whitespace or quote characters.

Ask your Agent to use a reaction sticker. It can search, refine the query,
select a candidate, or decide not to use one.

## Preferences

| Setting | Meaning |
| --- | --- |
| manual | No additional frequency preference |
| rare | Use stickers sparingly |
| natural | Use stickers when they naturally fit (default) |
| frequent | Use stickers generously when appropriate |
| always | Try to include a fitting sticker when appropriate |

All preferences are advisory. The Agent can always decline to send a sticker.
Set `usage_enabled: false` to disable local statistics and rotation, or
`rotation: false` to disable rotation independently.

## Manage

```sh
python manage.py coverage /path/to/pack/catalog.json
python manage.py stats /path/to/pack/catalog.json --db /path/to/state.sqlite3
```

See [Configuration and pack management](docs/configuration.md),
[Annotation guide](spec/ANNOTATION.md), [Migration](MIGRATION.md),
and [Evaluation](EVALUATION.md).

Final-reply media references are not delivery receipts. This beta supports one
configured pack and requires no external search service. Actual media delivery
is handled by Hermes.

## Test

```sh
python -m unittest discover -s tests -v
python tests/stress_usage.py
```

See [release checks](RELEASE_CHECKLIST.md) for the optional Hermes integration
test and remaining limitations.

## License

Released under the [MIT License](LICENSE). User-provided sticker packs and
media are not covered by this repository's license.

---

<div align="center">

Built for Hermes Agent.

</div>

### Detached tasks and delivery formats

`sticker_search` selects the format from the real chat or known Cron auto-delivery platform. For a detached task whose Cron output is local but whose eventual destination is supplied in the prompt, pass `platform` (for example `telegram` or `photon`). This is a media-format hint, not a delivery route. Telegram auto mode uses WebP with `[[as_document]]`; mixed/photo modes prefer PNG. Copy the returned directive verbatim.
