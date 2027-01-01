# Requirements traceability

Normative source: owner-provided PRD v2.0 (27 Dec 2026), 160 stable IDs. Page numbers refer to that edition. [ADR 0001](adr/0001-methodology.md) was approved by the owner. Application evidence is described in [the preview guide](docs/preview.md) and [measurements](benchmarks/production.md). Partial includes working features with verification still outstanding. Future tests name the planned verification area. No individual waiver is recorded.

| ID | Priority / page | Scope | Status | Evidence or planned verification |
|---|---|---|---|---|
| CLI-01 | MUST, p14 | Headless feature coverage | Partial | cli.py and desktop.py use Engine and Settings. Export and exit paths need full parity tests. |
| CLI-02 | MUST, p14 | Settings parity | Partial | cli.py and desktop.py use Engine and Settings. Export and exit paths need full parity tests. |
| CLI-03 | MUST, p14 | Shared decisions | Partial | cli.py and desktop.py use Engine and Settings. Export and exit paths need full parity tests. |
| CLI-04 | MUST, p15 | Exports and exit codes | Partial | cli.py and desktop.py use Engine and Settings. Export and exit paths need full parity tests. |
| CLI-05 | MUST, p15 | Actionable CLI errors | Partial | cli.py and desktop.py use Engine and Settings. Export and exit paths need full parity tests. |
| CLI-06 | SHOULD, p15 | Distinct v2 commands | Implemented | pyproject.toml and tools/windows.spec provide distinct names. |
| DR-01 | MUST, p10 | Duration and source | Implemented and tested | library.py and test_production.py cover raw cues, variants, manual duration, WAL snapshots and rollback. |
| DR-02 | MUST, p10 | Raw timed cues | Implemented and tested | library.py and test_production.py cover raw cues, variants, manual duration, WAL snapshots and rollback. |
| DR-03 | MUST, p10 | Optional independent v1 import | Partial | Library.import_legacy, generated snapshot test and 190-row control backup. More migration cases pending. |
| DR-04 | MUST, p10 | Writable v2 library storage | Implemented and tested | library.py and test_production.py cover raw cues, variants, manual duration, WAL snapshots and rollback. |
| DR-05 | MUST, p10 | Transactional writes | Implemented and tested | library.py and test_production.py cover raw cues, variants, manual duration, WAL snapshots and rollback. |
| DR-06 | MUST, p10 | Concurrent readers | Implemented and tested | library.py and test_production.py cover raw cues, variants, manual duration, WAL snapshots and rollback. |
| DR-07 | MUST, p10 | Optional credential storage | Not implemented | M4 schema and M8 import or journal tests |
| DR-08 | SHOULD, p10 | Metadata cache | Not implemented | M4 schema and M8 import or journal tests |
| DR-09 | MUST, p10 | Canonical episodes and variants | Implemented and tested | library.py and test_production.py cover raw cues, variants, manual duration, WAL snapshots and rollback. |
| DR-10 | MUST, p11 | Consistent v1 snapshot | Partial | Library.import_legacy, generated snapshot test and 190-row control backup. More migration cases pending. |
| DR-11 | MUST, p11 | Durable operation journal | Partial | organize.Journal, recovery and destination fault tests |
| FR-01 | MUST, p9 | Local and opt-in online intake | Partial | subtitles.py and Engine.run, local imports and generated fixtures. Online providers and format edge cases pending. |
| FR-02 | MUST, p9 | Subtitle formats | Partial | subtitles.py and test_acquisition.py cover SRT, WebVTT and styled ASS/SSA events. Archives pending. |
| FR-03 | MUST, p9 | Parse episode metadata | Partial | subtitles.py and Engine.run, local imports and generated fixtures. Online providers and format edge cases pending. |
| FR-04 | MUST, p9 | Batch show override | Partial | subtitles.py and Engine.run, local imports and generated fixtures. Online providers and format edge cases pending. |
| FR-05 | MUST, p9 | Skip or rebuild duplicate sources | Partial | subtitles.py and Engine.run, local imports and generated fixtures. Online providers and format edge cases pending. |
| FR-06 | SHOULD, p9 | Optional trusted runtimes | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-07 | MUST, p9 | Parallel cancellable import | Partial | subtitles.py and Engine.run, local imports and generated fixtures. Online providers and format edge cases pending. |
| FR-08 | SHOULD, p9 | Reference language | Partial | subtitles.py and Engine.run, local imports and generated fixtures. Online providers and format edge cases pending. |
| FR-09 | MUST, p9 | Embedded text and bitmap packets | Partial | media.py and benchmarks/bitmap_ocr.py, real EIA-608 and generated PGS, DVD and paired VobSub OCR |
| FR-10 | MUST, p7 | File and depth-aware discovery | Implemented and tested | engine.discover and test_depth_and_fault_isolation |
| FR-11 | MUST, p7 | Configurable media extensions | Implemented and tested | engine.discover and test_depth_and_fault_isolation |
| FR-12 | MUST, p7 | Per-file result contract | Partial | model.Result.finding, reference basename, proposed_name and shared preview naming. Approval still requires Review. |
| FR-13 | MUST, p7 | Content and naming verdict rules | Partial | engine.py and matching.py, development ablation, single-track verdict cache and Review-only decisions |
| FR-14 | MUST, p7 | Ambiguity and Review | Partial | engine.py and matching.py, development ablation, single-track verdict cache and Review-only decisions |
| FR-15 | SHOULD, p7 | Soft show hint | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-16 | MUST, p7 | Parallel streaming and cancel | Partial | engine.py and matching.py, development ablation, single-track verdict cache and Review-only decisions |
| FR-17 | MUST, p7 | Duplicate assignments | Partial | coverage.py and alignment.py, test_coverage.py, desktop part filter and private copy/coverage trials. Cross-reference composites remain open. |
| FR-18 | MUST, p7 | Composite and extra detection | Partial | audit.py flags possible extra content from span mismatch. Separate-reference composite identification is pending. |
| FR-19 | MUST, p7 | Equivalent part titles | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-20 | SHOULD, p8 | Evidence cache and resume | Partial | engine.py and matching.py, development ablation, single-track verdict cache and Review-only decisions |
| FR-21 | MUST, p8 | Results filtering and counts | Partial | audit.py, audit_report.py and test_audit.py. Season Audit covers folders, catalog counts, name comparisons and filtered CSV. Multi-select pending. |
| FR-22 | MUST, p8 | Selection and override | Partial | desktop.py and cli.py, status counts, evidence, manual choice, JSON and CSV. Audit and multi-select pending. |
| FR-23 | MUST, p8 | Safe naming templates | Partial | organize.py, test_safe_copy_move_undo, changed target, race and reconciliation tests. Single operations only. |
| FR-24 | MUST, p8 | Preview and confirm | Partial | organize.py, test_safe_copy_move_undo, changed target, race and reconciliation tests. Single operations only. |
| FR-25 | MUST, p8 | Copy default and mode choice | Partial | organize.py, test_safe_copy_move_undo, changed target, race and reconciliation tests. Single operations only. |
| FR-26 | MUST, p8 | Exclusive destination handling | Partial | organize.py, test_safe_copy_move_undo, changed target, race and reconciliation tests. Single operations only. |
| FR-27 | MUST, p8 | Journal and safe undo | Partial | organize.py, test_safe_copy_move_undo, changed target, race and reconciliation tests. Single operations only. |
| FR-28 | MUST, p8 | CSV and JSON export | Partial | desktop.py and cli.py, status counts, evidence, manual choice, JSON and CSV. Audit and multi-select pending. |
| FR-29 | MUST, p8 | Local evidence view | Partial | desktop.py and cli.py, status counts, evidence, manual choice, JSON and CSV. Audit and multi-select pending. |
| FR-30 | MUST, p9 | Library browsing | Partial | Library.change, switch_library and rebuild. Generated tests exercise edit, removal, switch and stale revision refusal. |
| FR-31 | MUST, p9 | Manual metadata edits | Partial | Library.change, switch_library and rebuild. Generated tests exercise edit, removal, switch and stale revision refusal. |
| FR-32 | MUST, p9 | Confirmed reference deletion | Partial | Library.change, switch_library and rebuild. Generated tests exercise edit, removal, switch and stale revision refusal. |
| FR-33 | MUST, p9 | Create or switch library | Partial | Library.change, switch_library and rebuild. Generated tests exercise edit, removal, switch and stale revision refusal. |
| FR-34 | SHOULD, p9 | Stale entry revalidation | Partial | Library.change, switch_library and rebuild. Generated tests exercise edit, removal, switch and stale revision refusal. |
| FR-35 | MUST, p9 | Model and runtime manager | Partial | Preferences accepts existing local component paths. No provisioning yet. |
| FR-36 | MUST, p8 | Preflight and revalidation | Partial | organize.py, test_safe_copy_move_undo, changed target, race and reconciliation tests. Single operations only. |
| FR-37 | MUST, p8 | Review queue and override audit | Partial | desktop.py and cli.py, status counts, evidence, manual choice, JSON and CSV. Audit and multi-select pending. |
| FR-38 | MUST, p8 | Interrupted job recovery | Partial | organize.py, test_safe_copy_move_undo, changed target, race and reconciliation tests. Single operations only. |
| HW-01 | MUST, p11 | Device and feature discovery | Not implemented | M5/M9 per-operation native capability matrix |
| HW-02 | MUST, p11 | Per-operation backend selection | Partial | media.speech, Vulkan 0 production trial, simulated CPU retry, M2 hardware comparisons |
| HW-03 | MUST, p11 | Multi-vendor and CPU execution | Partial | media.speech, Vulkan 0 production trial, simulated CPU retry, M2 hardware comparisons |
| HW-04 | MUST, p11 | Provider fallback | Partial | media.speech, Vulkan 0 production trial, simulated CPU retry, M2 hardware comparisons |
| HW-05 | MUST, p11 | Backend override | Partial | media.speech, Vulkan 0 production trial, simulated CPU retry, M2 hardware comparisons |
| HW-06 | MUST, p12 | Visible active provider | Partial | media.speech, Vulkan 0 production trial, simulated CPU retry, M2 hardware comparisons |
| HW-07 | MUST, p12 | Concurrency and memory budget | Partial | Engine.run bounded pool, serialized speech and Qt worker. Memory and stress tests pending. |
| HW-08 | SHOULD, p12 | Warm capability benchmark | Partial | benchmarks/ct2_batch.py; failed CUDA exit |
| HW-09 | SHOULD, p12 | Quantization evaluation | Not implemented | M5/M9 per-operation native capability matrix |
| HW-10 | SHOULD, p12 | Optional packaged runtimes | Not implemented | M5/M9 per-operation native capability matrix |
| HW-11 | MUST, p12 | UI thread isolation | Partial | Engine.run bounded pool, serialized speech and Qt worker. Memory and stress tests pending. |
| HW-12 | MUST, p12 | Real inference probe and retry | Partial | media.speech, Vulkan 0 production trial, simulated CPU retry, M2 hardware comparisons |
| HW-13 | SHOULD, p12 | Persistent inference workers | Not implemented | M5/M9 per-operation native capability matrix |
| MR-01 | MUST, p5 | Independent subtitle reference | Partial | subtitles.py, matching.py and engine.py. See benchmarks/production.md for measured scope. |
| MR-02 | MUST, p5 | Offline operation | Partial | subtitles.py, matching.py and engine.py. See benchmarks/production.md for measured scope. |
| MR-03 | MUST, p5 | Shared non-episode material | Partial | subtitles.py, matching.py and engine.py. See benchmarks/production.md for measured scope. |
| MR-04 | MUST, p5 | Timing changes and cuts | Partial | subtitles.py, matching.py and engine.py. See benchmarks/production.md for measured scope. |
| MR-05 | MUST, p5 | Calibrated confidence and margin | Partial | Distinct candidate margin only. Confidence remains unset and every result needs Review. |
| MR-06 | MUST, p5 | No user training requirement | Partial | subtitles.py, matching.py and engine.py. See benchmarks/production.md for measured scope. |
| MR-07 | SHOULD, p5 | Adaptive stopping | Partial | engine.py, media.py, tests/test_wording.py. Extra windows for inconclusive speech, no early acceptance. |
| MR-08 | SHOULD, p5 | Library scaling | Partial | subtitles.py, matching.py and engine.py. See benchmarks/production.md for measured scope. |
| MR-09 | MUST, p5 | Clean-slate matcher | Partial | subtitles.py, matching.py and engine.py. See benchmarks/production.md for measured scope. |
| MR-10 | MUST, p5 | Independent temporal evidence | Partial | subtitles.py, matching.py and engine.py. See benchmarks/production.md for measured scope. |
| MR-11 | MUST, p5 | Open-set calibration | Partial | benchmarks/holdout.py removes each true episode in RAM. Independent calibration pending. |
| MR-12 | SHOULD, p6 | Least-cost evidence acquisition | Partial | Engine defers OCR and speech until after text verification. See test_acquisition.py and benchmarks/production.md. |
| MR-13 | MUST, p6 | Language and provenance | Partial | subtitles.py, matching.py and engine.py. See benchmarks/production.md for measured scope. |
| NFR-01 | MUST, p19 | Eligible top-1 accuracy | Partial | benchmarks/production.md, single-season development timings and 100% Review. No release estimate. |
| NFR-02 | MUST, p19 | Confident-error limit | Partial | benchmarks/production.md, single-season development timings and 100% Review. No release estimate. |
| NFR-03 | SHOULD, p19 | Clean Review rate | Partial | benchmarks/production.md, single-season development timings and 100% Review. No release estimate. |
| NFR-04 | SHOULD, p19 | GPU season throughput | Partial | benchmarks/production.md, single-season development timings and 100% Review. No release estimate. |
| NFR-05 | SHOULD, p19 | CPU season throughput | Not implemented | M9/M10 measured acceptance |
| NFR-06 | SHOULD, p19 | Cached file latency | Partial | benchmarks/production.md, single-season development timings and 100% Review. No release estimate. |
| NFR-07 | SHOULD, p19 | Reference ingest time | Partial | benchmarks/production.md, single-season development timings and 100% Review. No release estimate. |
| NFR-08 | SHOULD, p19 | GUI startup | Partial | tests/test_production.py, tests/test_desktop.py and private smoke tests. Broader acceptance pending. |
| NFR-09 | MUST, p19 | Process memory limits | Not implemented | M9/M10 measured acceptance |
| NFR-10 | MUST, p19 | Data loss prevention | Partial | tests/test_production.py, tests/test_desktop.py and private smoke tests. Broader acceptance pending. |
| NFR-11 | MUST, p19 | Per-file fault isolation | Partial | tests/test_production.py, tests/test_desktop.py and private smoke tests. Broader acceptance pending. |
| NFR-12 | MUST, p19 | Leveled local logging | Partial | tests/test_production.py, tests/test_desktop.py and private smoke tests. Broader acceptance pending. |
| NFR-13 | MUST, p19 | Offline privacy | Partial | tests/test_production.py, tests/test_desktop.py and private smoke tests. Broader acceptance pending. |
| NFR-14 | MUST, p19 | Windows and Ubuntu support | Partial | tests/test_production.py, tests/test_desktop.py and private smoke tests. Broader acceptance pending. |
| NFR-15 | MUST, p19 | Independent engine and UI | Partial | tests/test_production.py, tests/test_desktop.py and private smoke tests. Broader acceptance pending. |
| NFR-16 | SHOULD, p19 | Individual file latency target | Partial | benchmarks/live_text.py; 23-minute cohort |
| NFR-17 | MUST, p20 | UI under heavy work | Partial | tests/test_production.py, tests/test_desktop.py and private smoke tests. Broader acceptance pending. |
| NFR-18 | MUST, p20 | Release acceptance | Not implemented | M9/M10 measured acceptance |
| PK-01 | MUST, p21 | Windows ZIP and MSIX | Partial | pyproject.toml, tools/windows.spec, tools/build_linux.py, CI and docs/preview.md. Development builds only. |
| PK-02 | MUST, p21 | Read-only installation | Partial | pyproject.toml, tools/windows.spec, tools/build_linux.py, CI and docs/preview.md. Development builds only. |
| PK-03 | MUST, p21 | Monotonic independent version | Partial | pyproject.toml, tools/windows.spec, tools/build_linux.py, CI and docs/preview.md. Development builds only. |
| PK-04 | MUST, p21 | Ubuntu packages | Partial | pyproject.toml, tools/windows.spec, tools/build_linux.py, CI and docs/preview.md. Development builds only. |
| PK-05 | MUST, p21 | Authorized release tagging | Not implemented | M10 package and distribution validation |
| PK-06 | MUST, p21 | Version bump tooling | Not implemented | M10 package and distribution validation |
| PK-07 | SHOULD, p21 | Runtime provisioning | Not implemented | M10 package and distribution validation |
| PK-08 | MUST, p21 | CI matrix and timeout | Partial | pyproject.toml, tools/windows.spec, tools/build_linux.py, CI and docs/preview.md. Development builds only. |
| PK-09 | MUST, p21 | Source and documentation character policy | Partial | pyproject.toml, tools/windows.spec, tools/build_linux.py, CI and docs/preview.md. Development builds only. |
| PK-10 | MUST, p21 | Local Git identity and feature PRs | Verified for M0 | local Git identity, feature branch and PR |
| PK-11 | MUST, p21 | Maintainer documentation | Partial | pyproject.toml, tools/windows.spec, tools/build_linux.py, CI and docs/preview.md. Development builds only. |
| PK-12 | MUST, p21 | Licenses and notices | Partial | pyproject.toml, tools/windows.spec, tools/build_linux.py, CI and docs/preview.md. Development builds only. |
| PK-13 | MUST, p21 | Independent public repository | Verified for M0 | new repository and tracking files |
| PK-14 | MUST, p21 | Owner release approval and private evidence | Partial | AGENTS.md and .gitignore; release remains gated |
| SR-01 | MUST, p15 | Independent user settings | Implemented and tested | settings.py and test_settings cover typed defaults, directory override and replacement failure. |
| SR-02 | MUST, p15 | Test directory override | Implemented and tested | settings.py and test_settings cover typed defaults, directory override and replacement failure. |
| SR-03 | MUST, p15 | Atomic persistence | Implemented and tested | settings.py and test_settings cover typed defaults, directory override and replacement failure. |
| SR-04 | MUST, p15 | Visible save errors | Partial | settings.py and desktop.Preferences, independent paths, explicit snapshot import, settings UI |
| SR-05 | MUST, p15 | Validation and defaults | Implemented and tested | settings.py and test_settings cover typed defaults, directory override and replacement failure. |
| SR-06 | MUST, p15 | Isolated migration | Partial | settings.py and desktop.Preferences, independent paths, explicit snapshot import, settings UI |
| SR-07 | MUST, p15 | Settings location UI | Partial | settings.py and desktop.Preferences, independent paths, explicit snapshot import, settings UI |
| SR-08 | SHOULD, p15 | Consistent v2 state paths | Partial | settings.py and desktop.Preferences, independent paths, explicit snapshot import, settings UI |
| SR-09 | SHOULD, p15 | Central tuning controls | Partial | settings.py and desktop.Preferences, independent paths, explicit snapshot import, settings UI |
| SR-10 | MUST, p15 | Versioned typed settings | Implemented and tested | settings.py and test_settings cover typed defaults, directory override and replacement failure. |
| TR-01 | MUST, p17 | Behavioral regression suite | Partial | tests/test_production.py, tests/test_desktop.py and benchmarks/production.md. See LIMITATIONS.md. |
| TR-02 | MUST, p17 | Headless and native layout | Partial | tests/test_production.py, tests/test_desktop.py and benchmarks/production.md. See LIMITATIONS.md. |
| TR-03 | MUST, p18 | Representative verified corpus | Partial | private 13-file owner confirmation; one video show |
| TR-04 | MUST, p18 | Hardware matrix | Partial | benchmarks/RESULTS.md; incomplete hardware matrix |
| TR-05 | MUST, p18 | Simulated backend failure | Partial | tests/test_production.py, tests/test_desktop.py and benchmarks/production.md. See LIMITATIONS.md. |
| TR-06 | MUST, p18 | Settings isolation | Partial | tests/test_production.py, tests/test_desktop.py and benchmarks/production.md. See LIMITATIONS.md. |
| TR-07 | MUST, p18 | CLI and GUI parity | Partial | tests/test_production.py, tests/test_desktop.py and benchmarks/production.md. See LIMITATIONS.md. |
| TR-08 | SHOULD, p18 | Side-by-side package tests | Partial | tests/test_production.py, tests/test_desktop.py and benchmarks/production.md. See LIMITATIONS.md. |
| TR-09 | MUST, p18 | Versioned truth manifest | Partial | tools/build_benchmark_manifest.py; tests/test_research.py; private owner-reviewed truth |
| TR-10 | MUST, p18 | Evaluation leakage protection | Partial | benchmarks/v1_control.py and evaluate.py; blind queries, development only |
| TR-11 | MUST, p18 | Isolated v1 comparison | Partial | benchmarks/v1_control.py; CPU comparator |
| TR-12 | MUST, p18 | Metrics and uncertainty | Partial | benchmarks/RESULTS.md; missing calibration and resource metrics |
| TR-13 | MUST, p18 | File operation fault tests | Partial | tests/test_production.py, tests/test_desktop.py and benchmarks/production.md. See LIMITATIONS.md. |
| TR-14 | MUST, p18 | M3 and release gates | Partial | ADR 0001 accepted by owner. Release remains gated. |
| TR-15 | MUST, p18 | v1 import verification | Partial | tests/test_production.py, tests/test_desktop.py and benchmarks/production.md. See LIMITATIONS.md. |
| UI-01 | MUST, p13 | Primary workflow surfaces | Partial | desktop.py and test_desktop.py, native Qt and four simulated scales. See LIMITATIONS.md. |
| UI-02 | MUST, p13 | First-run guidance | Partial | desktop.py and test_desktop.py, native Qt and four simulated scales. See LIMITATIONS.md. |
| UI-03 | MUST, p13 | Status text and color | Partial | desktop.py and test_desktop.py, native Qt and four simulated scales. See LIMITATIONS.md. |
| UI-04 | MUST, p13 | Numeric visibility by DPI | Partial | desktop.py and test_desktop.py, native Qt and four simulated scales. See LIMITATIONS.md. |
| UI-05 | MUST, p13 | Resizable results grid | Partial | desktop.py and test_desktop.py, native Qt and four simulated scales. See LIMITATIONS.md. |
| UI-06 | MUST, p13 | Responsive layout | Partial | desktop.py and test_desktop.py, native Qt and four simulated scales. See LIMITATIONS.md. |
| UI-07 | MUST, p13 | Native paths | Partial | desktop.py and test_desktop.py, native Qt and four simulated scales. See LIMITATIONS.md. |
| UI-08 | MUST, p13 | Persist window and table state | Not implemented | M4-M9 native workflow, accessibility and layout suite |
| UI-09 | SHOULD, p13 | Themes and density | Partial | desktop.py and test_desktop.py, native Qt and four simulated scales. See LIMITATIONS.md. |
| UI-10 | MUST, p13 | Progress and cancel | Partial | desktop.py and test_desktop.py, native Qt and four simulated scales. See LIMITATIONS.md. |
| UI-11 | MUST, p13 | Tabbed settings changes | Partial | desktop.py and test_desktop.py, native Qt and four simulated scales. See LIMITATIONS.md. |
| UI-12 | MUST, p13 | Nonblocking errors | Partial | desktop.py and test_desktop.py, native Qt and four simulated scales. See LIMITATIONS.md. |
| UI-13 | SHOULD, p13 | Extension editor | Partial | desktop.py and test_desktop.py, native Qt and four simulated scales. See LIMITATIONS.md. |
| UI-14 | MUST, p13 | Hidden helper consoles | Partial | desktop.py and test_desktop.py, native Qt and four simulated scales. See LIMITATIONS.md. |
| UI-15 | MUST, p14 | Keyboard and accessibility | Partial | desktop.py and test_desktop.py, native Qt and four simulated scales. See LIMITATIONS.md. |
| UI-16 | MUST, p14 | Framework evaluation | Partial | docs/v1-audit.md; two native prototypes |
| UI-17 | MUST, p14 | Flexible layouts and state ownership | Partial | desktop.py and test_desktop.py, native Qt and four simulated scales. See LIMITATIONS.md. |
| UI-18 | MUST, p14 | DPI and stress coverage | Partial | desktop.py and test_desktop.py, native Qt and four simulated scales. See LIMITATIONS.md. |
| UI-19 | MUST, p14 | Deterministic job lifecycle | Partial | desktop.py and test_desktop.py, native Qt and four simulated scales. See LIMITATIONS.md. |
| UI-20 | MUST, p14 | Native and offscreen UI tests | Partial | desktop.py and test_desktop.py, native Qt and four simulated scales. See LIMITATIONS.md. |
| UI-21 | MUST, p14 | Local evidence details | Partial | desktop.py and test_desktop.py, native Qt and four simulated scales. See LIMITATIONS.md. |
| UI-22 | SHOULD, p14 | Simple and advanced display | Not implemented | M4-M9 native workflow, accessibility and layout suite |
