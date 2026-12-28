# Project rules

The owner holds the authoritative EpisodeSleuth 2 PRD v2.0 (27 Dec 2026). Its requirement IDs are recorded in TRACEABILITY.md. Later explicit owner decisions take precedence. Candidate methods in the companion research documents require measurement.

- Stop after M3 until the owner explicitly approves the architecture. Record the decision in adr/0001-methodology.md. Release publication requires separate approval.
- Use v1 only as a pinned, isolated control. Keep its install, settings, database and source checkout separate. Write new production code only after approval.
- Keep media, subtitles, transcripts, labels, absolute user paths, private logs and model files outside version control. Use generated captions in public tests. No external media or subtitle acquisition.
- Keep source and comments ASCII. Use feature branches and reviewable PRs. No force pushes to main. Run Ruff and unittest before submitting.
- Update TRACEABILITY.md, CHECKLIST.md and LIMITATIONS.md as evidence changes. A prototype ranking, simulated workflow or device listing alone cannot verify production acceptance.
