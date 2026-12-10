# Annotation specification v0.1.1 draft

The canonical taxonomy is spec/taxonomy.json. make_taxonomy.py is a historical bootstrap, not a regeneration command.

Required: stable ID, at least one localized label, and relative file paths.
Recommended reviewed metadata: short objective description, one primary communicative intent, optional secondary intents, one primary emotion with optional secondary emotions, five-level expression intensity, intent-specific targets if known.
Use primary/secondary/contextual for intended usage; do not treat a visible gesture as proof of a specific conversational meaning.
Use the actual image and original description as evidence. Preserve unknown values as unknown.
Intensity: 1 subtle; 2 mild; 3 moderate; 4 strong; 5 exaggerated. Do not confuse intensity of expression with importance of a conversation.
Variant family describes visually interchangeable alternatives, not all expressions sharing an emotion.
Review status means inspected, not independently double-rated. Draft legacy hints never become verified metadata automatically.
No taxonomy or catalog injection into normal agent context. Frequency is a soft agent preference, never a quota.
