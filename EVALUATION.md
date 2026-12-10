# Evaluating a sticker pack

Run the actual service against a labeled test set without a model or usage database:

    python tests/evaluate_pack.py /path/to/catalog.json /path/to/cases.json --asset-root /path/to/media --output /path/to/report.json

Example cases (use IDs from your own pack):

    [
      {"name":"smile","args":{"query":"gentle smile","intensity":1},"acceptable":["demo-smile"]},
      {"name":"irrelevant","args":{"query":"ZZQ998800"},"acceptable":[]}
    ]

Each case may specify forbidden IDs. A positive case succeeds at Top-1 if its first candidate is in the acceptable set, and at candidate hit if any returned candidate is acceptable. The default candidate limit is five; set the same limit across comparisons. A negative case passes only when no candidate and no tool error are returned. Missing files, invalid metadata and argument errors must not count as successful rejection.

Keep labeled query sets and reports outside the public plugin repository when they contain private pack IDs. Evaluate raw conversation phrases separately from concise structured queries. A manually supplied intent is an oracle-style formulation, not evidence of a model's skill. A model integration evaluation must separately record tool-call decision, arguments, candidate hit, final selection, and exact-output compliance. A final MEDIA reference is not proof of delivery.

Use held-out scenarios for future tuning. Avoid interpreting a small manually labeled suite as a production accuracy estimate; multiple acceptable candidates may exist beyond the provided list.
