# Requirements traceability

Normative source: owner-provided PRD v2.0 (27 Dec 2026), 160 stable IDs. Page numbers refer to that edition. [ADR 0001](adr/0001-methodology.md) is proposed. Prototype evidence is partial for product requirements. Future tests name the planned verification area. No individual waiver is recorded.

| ID | Priority / page | Scope | Status | Evidence or planned verification |
|---|---|---|---|---|
| CLI-01 | MUST, p14 | Headless feature coverage | Not implemented | M8 shared-engine CLI parity and export suite |
| CLI-02 | MUST, p14 | Settings parity | Not implemented | M8 shared-engine CLI parity and export suite |
| CLI-03 | MUST, p14 | Shared decisions | Not implemented | M8 shared-engine CLI parity and export suite |
| CLI-04 | MUST, p15 | Exports and exit codes | Not implemented | M8 shared-engine CLI parity and export suite |
| CLI-05 | MUST, p15 | Actionable CLI errors | Not implemented | M8 shared-engine CLI parity and export suite |
| CLI-06 | SHOULD, p15 | Distinct v2 commands | Not implemented | M8 shared-engine CLI parity and export suite |
| DR-01 | MUST, p10 | Duration and source | Not implemented | M4 schema and M8 import or journal tests |
| DR-02 | MUST, p10 | Raw timed cues | Not implemented | M4 schema and M8 import or journal tests |
| DR-03 | MUST, p10 | Optional independent v1 import | Not implemented | M4 schema and M8 import or journal tests |
| DR-04 | MUST, p10 | Writable v2 library storage | Not implemented | M4 schema and M8 import or journal tests |
| DR-05 | MUST, p10 | Transactional writes | Not implemented | M4 schema and M8 import or journal tests |
| DR-06 | MUST, p10 | Concurrent readers | Not implemented | M4 schema and M8 import or journal tests |
| DR-07 | MUST, p10 | Optional credential storage | Not implemented | M4 schema and M8 import or journal tests |
| DR-08 | SHOULD, p10 | Metadata cache | Not implemented | M4 schema and M8 import or journal tests |
| DR-09 | MUST, p10 | Canonical episodes and variants | Not implemented | M4 schema and M8 import or journal tests |
| DR-10 | MUST, p11 | Consistent v1 snapshot | Not implemented | M4 schema and M8 import or journal tests |
| DR-11 | MUST, p11 | Durable operation journal | Not implemented | M4 schema and M8 import or journal tests |
| FR-01 | MUST, p9 | Local and opt-in online intake | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-02 | MUST, p9 | Subtitle formats | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-03 | MUST, p9 | Parse episode metadata | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-04 | MUST, p9 | Batch show override | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-05 | MUST, p9 | Skip or rebuild duplicate sources | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-06 | SHOULD, p9 | Optional trusted runtimes | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-07 | MUST, p9 | Parallel cancellable import | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-08 | SHOULD, p9 | Reference language | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-09 | MUST, p9 | Embedded text and bitmap packets | Partial | benchmarks/live_text.py and bitmap_ocr.py; codec smoke |
| FR-10 | MUST, p7 | File and depth-aware discovery | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-11 | MUST, p7 | Configurable media extensions | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-12 | MUST, p7 | Per-file result contract | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-13 | MUST, p7 | Content and naming verdict rules | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-14 | MUST, p7 | Ambiguity and Review | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-15 | SHOULD, p7 | Soft show hint | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-16 | MUST, p7 | Parallel streaming and cancel | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-17 | MUST, p7 | Duplicate assignments | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-18 | MUST, p7 | Composite and extra detection | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-19 | MUST, p7 | Equivalent part titles | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-20 | SHOULD, p8 | Evidence cache and resume | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-21 | MUST, p8 | Results filtering and counts | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-22 | MUST, p8 | Selection and override | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-23 | MUST, p8 | Safe naming templates | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-24 | MUST, p8 | Preview and confirm | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-25 | MUST, p8 | Copy default and mode choice | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-26 | MUST, p8 | Exclusive destination handling | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-27 | MUST, p8 | Journal and safe undo | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-28 | MUST, p8 | CSV and JSON export | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-29 | MUST, p8 | Local evidence view | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-30 | MUST, p9 | Library browsing | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-31 | MUST, p9 | Manual metadata edits | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-32 | MUST, p9 | Confirmed reference deletion | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-33 | MUST, p9 | Create or switch library | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-34 | SHOULD, p9 | Stale entry revalidation | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-35 | MUST, p9 | Model and runtime manager | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-36 | MUST, p8 | Preflight and revalidation | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-37 | MUST, p8 | Review queue and override audit | Not implemented | M5-M8 functional and CLI/GUI integration |
| FR-38 | MUST, p8 | Interrupted job recovery | Not implemented | M5-M8 functional and CLI/GUI integration |
| HW-01 | MUST, p11 | Device and feature discovery | Not implemented | M5/M9 per-operation native capability matrix |
| HW-02 | MUST, p11 | Per-operation backend selection | Not implemented | M5/M9 per-operation native capability matrix |
| HW-03 | MUST, p11 | Multi-vendor and CPU execution | Not implemented | M5/M9 per-operation native capability matrix |
| HW-04 | MUST, p11 | Provider fallback | Not implemented | M5/M9 per-operation native capability matrix |
| HW-05 | MUST, p11 | Backend override | Not implemented | M5/M9 per-operation native capability matrix |
| HW-06 | MUST, p12 | Visible active provider | Not implemented | M5/M9 per-operation native capability matrix |
| HW-07 | MUST, p12 | Concurrency and memory budget | Not implemented | M5/M9 per-operation native capability matrix |
| HW-08 | SHOULD, p12 | Warm capability benchmark | Partial | benchmarks/ct2_batch.py; failed CUDA exit |
| HW-09 | SHOULD, p12 | Quantization evaluation | Not implemented | M5/M9 per-operation native capability matrix |
| HW-10 | SHOULD, p12 | Optional packaged runtimes | Not implemented | M5/M9 per-operation native capability matrix |
| HW-11 | MUST, p12 | UI thread isolation | Not implemented | M5/M9 per-operation native capability matrix |
| HW-12 | MUST, p12 | Real inference probe and retry | Partial | benchmarks/RESULTS.md; CPU, successful Intel/NVIDIA Vulkan and failed CUDA probe |
| HW-13 | SHOULD, p12 | Persistent inference workers | Not implemented | M5/M9 per-operation native capability matrix |
| MR-01 | MUST, p5 | Independent subtitle reference | Not implemented | M6 matching and held-out policy evaluation |
| MR-02 | MUST, p5 | Offline operation | Not implemented | M6 matching and held-out policy evaluation |
| MR-03 | MUST, p5 | Shared non-episode material | Not implemented | M6 matching and held-out policy evaluation |
| MR-04 | MUST, p5 | Timing changes and cuts | Not implemented | M6 matching and held-out policy evaluation |
| MR-05 | MUST, p5 | Calibrated confidence and margin | Partial | benchmarks/RESULTS.md; calibration absent |
| MR-06 | MUST, p5 | No user training requirement | Not implemented | M6 matching and held-out policy evaluation |
| MR-07 | SHOULD, p5 | Adaptive stopping | Not implemented | M6 matching and held-out policy evaluation |
| MR-08 | SHOULD, p5 | Library scaling | Not implemented | M6 matching and held-out policy evaluation |
| MR-09 | MUST, p5 | Clean-slate matcher | Not implemented | M6 matching and held-out policy evaluation |
| MR-10 | MUST, p5 | Independent temporal evidence | Partial | benchmarks/retrieval.py; ranking tests |
| MR-11 | MUST, p5 | Open-set calibration | Partial | benchmarks/evaluate.py; withheld-show trial |
| MR-12 | SHOULD, p6 | Least-cost evidence acquisition | Partial | benchmarks/RESULTS.md; first-two ablation |
| MR-13 | MUST, p6 | Language and provenance | Not implemented | M6 matching and held-out policy evaluation |
| NFR-01 | MUST, p19 | Eligible top-1 accuracy | Partial | benchmarks/RESULTS.md; development season only |
| NFR-02 | MUST, p19 | Confident-error limit | Partial | benchmarks/RESULTS.md; no calibrated v2 decisions |
| NFR-03 | SHOULD, p19 | Clean Review rate | Not implemented | M9/M10 measured acceptance |
| NFR-04 | SHOULD, p19 | GPU season throughput | Not implemented | M9/M10 measured acceptance |
| NFR-05 | SHOULD, p19 | CPU season throughput | Not implemented | M9/M10 measured acceptance |
| NFR-06 | SHOULD, p19 | Cached file latency | Not implemented | M9/M10 measured acceptance |
| NFR-07 | SHOULD, p19 | Reference ingest time | Not implemented | M9/M10 measured acceptance |
| NFR-08 | SHOULD, p19 | GUI startup | Not implemented | M9/M10 measured acceptance |
| NFR-09 | MUST, p19 | Process memory limits | Not implemented | M9/M10 measured acceptance |
| NFR-10 | MUST, p19 | Data loss prevention | Not implemented | M9/M10 measured acceptance |
| NFR-11 | MUST, p19 | Per-file fault isolation | Not implemented | M9/M10 measured acceptance |
| NFR-12 | MUST, p19 | Leveled local logging | Not implemented | M9/M10 measured acceptance |
| NFR-13 | MUST, p19 | Offline privacy | Not implemented | M9/M10 measured acceptance |
| NFR-14 | MUST, p19 | Windows and Ubuntu support | Not implemented | M9/M10 measured acceptance |
| NFR-15 | MUST, p19 | Independent engine and UI | Not implemented | M9/M10 measured acceptance |
| NFR-16 | SHOULD, p19 | Individual file latency target | Partial | benchmarks/live_text.py; 23-minute cohort |
| NFR-17 | MUST, p20 | UI under heavy work | Not implemented | M9/M10 measured acceptance |
| NFR-18 | MUST, p20 | Release acceptance | Not implemented | M9/M10 measured acceptance |
| PK-01 | MUST, p21 | Windows ZIP and MSIX | Not implemented | M10 package and distribution validation |
| PK-02 | MUST, p21 | Read-only installation | Not implemented | M10 package and distribution validation |
| PK-03 | MUST, p21 | Monotonic independent version | Not implemented | M10 package and distribution validation |
| PK-04 | MUST, p21 | Ubuntu packages | Not implemented | M10 package and distribution validation |
| PK-05 | MUST, p21 | Authorized release tagging | Not implemented | M10 package and distribution validation |
| PK-06 | MUST, p21 | Version bump tooling | Not implemented | M10 package and distribution validation |
| PK-07 | SHOULD, p21 | Runtime provisioning | Not implemented | M10 package and distribution validation |
| PK-08 | MUST, p21 | CI matrix and timeout | Partial | .github/workflows/research.yml; research scope |
| PK-09 | MUST, p21 | Source and documentation character policy | Not implemented | M10 package and distribution validation |
| PK-10 | MUST, p21 | Local Git identity and feature PRs | Verified for M0 | local Git identity, feature branch and PR |
| PK-11 | MUST, p21 | Maintainer documentation | Partial | README, CHANGELOG and docs/experiments.md; install guides pending |
| PK-12 | MUST, p21 | Licenses and notices | Partial | NOTICE; production distribution audit pending |
| PK-13 | MUST, p21 | Independent public repository | Verified for M0 | new repository and tracking files |
| PK-14 | MUST, p21 | Owner release approval and private evidence | Partial | AGENTS.md and .gitignore; release remains gated |
| SR-01 | MUST, p15 | Independent user settings | Not implemented | M4/M8 atomic settings and migration suite |
| SR-02 | MUST, p15 | Test directory override | Not implemented | M4/M8 atomic settings and migration suite |
| SR-03 | MUST, p15 | Atomic persistence | Not implemented | M4/M8 atomic settings and migration suite |
| SR-04 | MUST, p15 | Visible save errors | Not implemented | M4/M8 atomic settings and migration suite |
| SR-05 | MUST, p15 | Validation and defaults | Not implemented | M4/M8 atomic settings and migration suite |
| SR-06 | MUST, p15 | Isolated migration | Not implemented | M4/M8 atomic settings and migration suite |
| SR-07 | MUST, p15 | Settings location UI | Not implemented | M4/M8 atomic settings and migration suite |
| SR-08 | SHOULD, p15 | Consistent v2 state paths | Not implemented | M4/M8 atomic settings and migration suite |
| SR-09 | SHOULD, p15 | Central tuning controls | Not implemented | M4/M8 atomic settings and migration suite |
| SR-10 | MUST, p15 | Versioned typed settings | Not implemented | M4/M8 atomic settings and migration suite |
| TR-01 | MUST, p17 | Behavioral regression suite | Partial | tests/test_research.py; research regressions only |
| TR-02 | MUST, p17 | Headless and native layout | Partial | benchmarks/ui_qt.py; limited layouts |
| TR-03 | MUST, p18 | Representative verified corpus | Partial | private 13-file owner confirmation; one video show |
| TR-04 | MUST, p18 | Hardware matrix | Partial | benchmarks/RESULTS.md; incomplete hardware matrix |
| TR-05 | MUST, p18 | Simulated backend failure | Not implemented | M9/M10 integration and release validation |
| TR-06 | MUST, p18 | Settings isolation | Not implemented | M9/M10 integration and release validation |
| TR-07 | MUST, p18 | CLI and GUI parity | Not implemented | M9/M10 integration and release validation |
| TR-08 | SHOULD, p18 | Side-by-side package tests | Not implemented | M9/M10 integration and release validation |
| TR-09 | MUST, p18 | Versioned truth manifest | Partial | tools/build_benchmark_manifest.py; tests/test_research.py; private owner-reviewed truth |
| TR-10 | MUST, p18 | Evaluation leakage protection | Partial | benchmarks/v1_control.py and evaluate.py; blind queries, development only |
| TR-11 | MUST, p18 | Isolated v1 comparison | Partial | benchmarks/v1_control.py; CPU comparator |
| TR-12 | MUST, p18 | Metrics and uncertainty | Partial | benchmarks/RESULTS.md; missing calibration and resource metrics |
| TR-13 | MUST, p18 | File operation fault tests | Not implemented | M9/M10 integration and release validation |
| TR-14 | MUST, p18 | M3 and release gates | Partial | adr/0001-methodology.md; owner decision pending |
| TR-15 | MUST, p18 | v1 import verification | Not implemented | M9/M10 integration and release validation |
| UI-01 | MUST, p13 | Primary workflow surfaces | Not implemented | M4-M9 native workflow, accessibility and layout suite |
| UI-02 | MUST, p13 | First-run guidance | Not implemented | M4-M9 native workflow, accessibility and layout suite |
| UI-03 | MUST, p13 | Status text and color | Not implemented | M4-M9 native workflow, accessibility and layout suite |
| UI-04 | MUST, p13 | Numeric visibility by DPI | Partial | benchmarks/ui_qt.py; simulated four scales |
| UI-05 | MUST, p13 | Resizable results grid | Partial | benchmarks/ui_wpf.ps1 and ui_qt.py; grid growth |
| UI-06 | MUST, p13 | Responsive layout | Not implemented | M4-M9 native workflow, accessibility and layout suite |
| UI-07 | MUST, p13 | Native paths | Not implemented | M4-M9 native workflow, accessibility and layout suite |
| UI-08 | MUST, p13 | Persist window and table state | Not implemented | M4-M9 native workflow, accessibility and layout suite |
| UI-09 | SHOULD, p13 | Themes and density | Not implemented | M4-M9 native workflow, accessibility and layout suite |
| UI-10 | MUST, p13 | Progress and cancel | Not implemented | M4-M9 native workflow, accessibility and layout suite |
| UI-11 | MUST, p13 | Tabbed settings changes | Not implemented | M4-M9 native workflow, accessibility and layout suite |
| UI-12 | MUST, p13 | Nonblocking errors | Not implemented | M4-M9 native workflow, accessibility and layout suite |
| UI-13 | SHOULD, p13 | Extension editor | Not implemented | M4-M9 native workflow, accessibility and layout suite |
| UI-14 | MUST, p13 | Hidden helper consoles | Not implemented | M4-M9 native workflow, accessibility and layout suite |
| UI-15 | MUST, p14 | Keyboard and accessibility | Not implemented | M4-M9 native workflow, accessibility and layout suite |
| UI-16 | MUST, p14 | Framework evaluation | Partial | docs/v1-audit.md; two native prototypes |
| UI-17 | MUST, p14 | Flexible layouts and state ownership | Not implemented | M4-M9 native workflow, accessibility and layout suite |
| UI-18 | MUST, p14 | DPI and stress coverage | Not implemented | M4-M9 native workflow, accessibility and layout suite |
| UI-19 | MUST, p14 | Deterministic job lifecycle | Not implemented | M4-M9 native workflow, accessibility and layout suite |
| UI-20 | MUST, p14 | Native and offscreen UI tests | Partial | benchmarks/ui_qt.py; geometry and synthetic screenshots |
| UI-21 | MUST, p14 | Local evidence details | Not implemented | M4-M9 native workflow, accessibility and layout suite |
| UI-22 | SHOULD, p14 | Simple and advanced display | Not implemented | M4-M9 native workflow, accessibility and layout suite |
