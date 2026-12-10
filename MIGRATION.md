# Migration and rollback

This is an operator checklist, not an automatic production deployment.

## Stage

1. Keep the current plugin, configuration, skills, catalog and statistics unchanged. Take backups of the active profile configuration and previous plugin code before any cutover.
2. Install hermes-stickers under a separate plugin directory. Stage a new version-1 catalog at a separate path. Set asset_root to the existing media directory if needed; no image copy is required.
3. Run manage.py validate with --all-formats and --asset-root if applicable. Run coverage and review missing categories. This checks paths, not image content.
4. Preview import-legacy, then use --apply against the new plugin database if the summary is correct. Do not overwrite or delete the old statistics. Keep the catalog path stable because usage is namespaced by its resolved path.
5. Use an isolated Hermes profile to verify tool registration, direct ID retrieval, no-match behavior, candidate selection and final-reply observation. Test actual delivery on an explicitly chosen test chat before considering the migration successful.

## Cutover

Only after approval, edit the active profile to enable hermes-stickers and disable the old sticker plugin. Review old skills and tool allowlists that refer to the previous tool name; do not leave stale instructions requiring it. Use a graceful Hermes restart or the supported reload mechanism. Verify a fresh session sees sticker_search and not the retired tool. Observe resource use and real delivery before removing any backups.

## Rollback

Restore the backed-up profile configuration and any adjusted skills/allowlists, disable the new plugin and re-enable the old one. Gracefully restart or reload. Verify the old tool is registered and can resolve an existing sticker. Original assets and legacy stats should still be intact. Preserve the new SQLite database separately; no attempt is made to synthesize equivalent legacy query or pick history.

## Known limitations

Final-response references are not delivery receipts. Interim messages are not counted. Current rotation and history are local to the configured catalog path and session; no multi-pack discovery is implemented. The tool requires usable media paths without whitespace. A full live-channel cutover and rollback have not been executed by this checklist.
