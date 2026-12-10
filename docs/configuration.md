# Configuration and pack management

## Pack format

```json
{
  "schema_version": 1,
  "pack_id": "example",
  "stickers": [
    {
      "id": "smile",
      "labels": {"en": "Gentle smile"},
      "descriptions": {"en": "A quiet smile."},
      "aliases": {"en": ["happy", "smile"]},
      "emotion": {"primary": "joy", "intensity": 1},
      "files": {"png": "images/smile.png"}
    }
  ]
}
```

Supply your own image at the indicated relative path. Only IDs, labels, and files are essential per entry. See spec/sticker.schema.json and spec/taxonomy.json for optional metadata. This repository does not include any private character pack.

## Agent tool

sticker_search accepts query and optional intent, emotion, intensity, target, exclude, limit, variants, mode. It returns up to five compact candidates by default. The agent can select one directive, search again, or decline. Frequency settings are soft preferences, not limits. The plugin does not send messages itself or inject a per-turn reminder.

Telegram prefers WebP as a document unless photo/mixed is requested; Discord prefers WebP; other channels prefer PNG. Actual delivery is handled by Hermes. Only existing contained PNG/WebP paths are returned.

## Pack management and usage

Run the following commands from the plugin directory:

    python manage.py import /path/to/pack --pack-id example --locale en
    python manage.py validate /path/to/pack/catalog.json --all-formats
    python manage.py coverage /path/to/pack/catalog.json
    python manage.py stats /path/to/pack/catalog.json --db /path/to/hermes/state/hermes-stickers.sqlite3

Import creates a new draft catalog based on PNG/WebP filenames and pairs matching stems. It never overwrites an existing catalog. Labels derived from filenames are not visual annotations. Validation checks the supported catalog structure, taxonomy IDs, duplicate IDs and paths, and whether each entry has at least one usable media path. Use --all-formats to check every declared asset; use --asset-root when metadata and assets live in different directories. It does not decode images or guarantee delivery. Coverage counts reviewed rows only. The published JSON Schema documents entry structure; runtime validation is standard-library-only.

Usage is local, opt-out with usage_enabled: false. The database records searches, matched searches, candidate exposures and final-response media references previously exposed by this plugin. Emitted does not mean delivered. Interim messages and unknown paths are not counted. No query text, chat content, or raw session/turn identifiers are stored; hashes are pseudonymous, not anonymous. Rotation uses up to six recent adopted stickers per session, up to 256 sessions, with a seven-day active window. Deduplication also uses a seven-day window; cleanup occurs when adoption is recorded. The rotation penalty is at most 0.04 on the ranking score, never a frequency limit. Disable rotation independently with rotation: false. Exact IDs bypass rotation.

## Legacy statistics migration

    python manage.py import-legacy /path/to/catalog.json /path/to/legacy-stats.json --db /path/to/state.sqlite3

Preview is the default. Add --apply to store the aggregate snapshot. Reimport replaces the historical snapshot, not the live counters. Old picks and emitted references remain distinct from new exposures and emitted references. No search text is imported.

See MIGRATION.md for staging and rollback.
