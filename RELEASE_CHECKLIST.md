# First beta release checklist

- [x] Independent plugin with no mandatory external model or per-turn prompt injection
- [x] Standard-library unit tests on Windows and Linux
- [x] Cross-process SQLite tests and legacy aggregate migration
- [x] Full-catalog validation and local media path checks
- [x] Isolated Hermes registry load/unload/rollback with a synthetic legacy plugin
- [ ] Inspect production tool name references and update affected skills/allowlists
- [x] Reusable service-level evaluation runner (private test sets are external)
- [ ] Evaluate real main-agent query and candidate selection on a larger representative set
- [ ] Verify live-channel media delivery on a designated test chat
- [ ] Rehearse actual configuration cutover and rollback before production migration
- [x] MIT license and public release documentation
- [ ] Verify remote CI before tagging a beta

The lifecycle fixture uses a synthetic legacy tool, not the user's original plugin. It verifies registry behavior, not full production discovery, restart, or delivery. Private catalogs, media, usage databases and credentials must not be committed.

For an opt-in integration check from Hermes's Python environment:

    python /path/to/hermes-stickers/tests/hermes_lifecycle.py --hermes-root /path/to/hermes-agent

The test uses a temporary Hermes home and synthetic assets and does not send any messages.
