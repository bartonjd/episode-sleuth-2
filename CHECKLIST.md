# Milestone status

| Milestone | Status | Evidence |
|---|---|---|
| M0 | Foundation merged | Separate public repository, pinned code/test/packaging audit, independent state, CI, all 160 PRD IDs inventoried. |
| M1 | Harness exercised; owner verified the 13 identities | 13 neutral media copies, 190 SRT files, zero structural manifest flags, isolated 190-entry v1 control. Owner confirmation is recorded privately against the 13 media hashes. |
| M2 | Experiments run; matrix partial | Synthetic reproduction, two acquisition models on CPU, CUDA and two Vulkan GPU trials, two bitmap codec smoke tests, three retrieval channels, FTS5, WSL replay and two Windows UI prototypes. See limitations. |
| M3 | Approved by owner | [Methodology and architecture](adr/0001-methodology.md). No waiver recorded. |
| M4 | Foundation implemented and exercised | Typed commands and results, separate settings, WAL snapshots, canonical episodes and source variants, positional index, rebuild, Qt and CLI tests. |
| M5 | Partial | SRT, WebVTT, ASS/SSA, EIA-608, language-tagged sidecars, three generated bitmap formats and five-window speech. Validate real DVD and Blu-ray streams and optional providers. |
| M6 | Partial | Weighted lexical retrieval, density-dependent timing coverage, same-show phrase suppression, source conflicts, deferred OCR, approximate wording, adaptive speech retry and subtitle naming. Single-reference parts, complete recordings and exact-copy checks added. Independent calibration and composites spanning different references remain open. |
| M7 | Partial | Single-file preview, confirmation, copy, move, rename, collision refusal, journal, reconciliation and checked undo. Batch planning, templates and broader fault tests remain. |
| M8 | Partial | Read-only Season Audit, catalog and video views, filtered exports, desktop and CLI, library management, settings, export and snapshot import. More parity and component management work remains. |
| M9 | Partial | Local Windows, WSL, simulated DPI, generated fault cases and private development trials. Independent corpora and hardware checks remain open. |
| M10 | Local preview only | Private packaging tools for Windows and Ubuntu. Installation, upgrades, signing, licensing, acceptance and owner release approval remain open. |

See [development measurements](benchmarks/production.md) and [the benchmark report](benchmarks/RESULTS.md). Repeatable commands are in [the runbook](docs/experiments.md).
