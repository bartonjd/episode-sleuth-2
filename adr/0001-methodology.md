# ADR 0001 - EpisodeSleuth 2 architecture

**Proposed for owner approval.** M4 requires a separate explicit decision. Architecture approval authorizes production foundation work. All acceptance tests and the later release decision remain open.

## Decision requested

Approve an independent Python engine with a headless typed interface, SQLite canonical library and versioned positional indexes, stock PySide6 desktop UI, and reference-anchored lexical retrieval followed by local temporal verification. Default to Review until the actual decision policy is calibrated for its evidence. Choose whisper.cpp with Vulkan as the leading GPU ASR adapter and preserve a CPU fallback. Require a successful inference self-test for the exact device/runtime/model and keep automatic backend switching gated on recovery tests.

## Evidence and ranking

The owner independently verified all 13 episode identities after the experiments. The caption prototype and v1 both ranked the correct episode first on 13/13 files. On this laptop, probing, extracting and ranking the embedded caption tracks took roughly 1.2 s for the season. On the same Vosk model, temporal ranking lost one correct top guess. [Measurements](../benchmarks/RESULTS.md) and [baseline audit](../docs/v1-audit.md).

This scorecard ranks *retrieval channels for development*. Accuracy uses five-region top-1 across embedded, Whisper and Vosk (39 correlated trials). The reliability proxy is the fraction returning no timed candidate in the withheld-show ablation. For speed, scale 20 points by fastest/measured embedded rank p50 (0.48/0.79/0.61 ms for word/phonetic/character). Assign equal effort and sustainability points to these model-free research implementations as a design judgment. No channel has passed the product reliability gate.

| Channel | Accuracy /35 | Withheld proxy /25 | Speed /20 | Effort /10 | Sustainability /10 | Total /100 |
|---|---:|---:|---:|---:|---:|---:|
| Word bigrams | 34.1 | 15.4 | 20.0 | 10 | 10 | 89.5 |
| Character 4-grams | 25.1 | 16.0 | 15.7 | 10 | 10 | 76.8 |
| Phonetic bigrams | 34.1 | 10.3 | 12.2 | 10 | 10 | 76.6 |

Word features lead. The two rescue channels are nearly tied on this rubric; prioritize phonetic rescue for English ASR and character rescue for OCR only after held-out ablations. FTS5/BM25 reached 13/13 on embedded retrieval and indexed faster. Retain it as a candidate generator. Semantic retrieval may help paraphrases and translation, but needs local weights, an independently measured recall gain and hard same-show negatives. No semantic result is claimed. Consider compiled verification only if profiling shows it dominates latency.

## Acquisition, verification and decisions

1. Probe streams and provenance. Prefer viable same-language text. Keep sidecar, embedded, bitmap and ASR separate. Unknown rips cannot enroll themselves as truth. Inspect forced tracks, commentary, sparse captions and contradictions before selecting a channel.
2. Search globally with capped episode-level rarity and neutral weighting for tiny libraries. Retrieve distinct episodes from reference variants. Start at K=32 and expand when retrieval is weak or channels disagree.
3. Verify ordered non-overlapping regions per variant. Fit offset and PAL-rate hypotheses, then assess local edit alignment, coverage and contradictory cues. Deduplicate repeated anchors. Require independent support for any piecewise monotonic alignment. Surface partial/composite hypotheses and near-identical rivals.
4. Test two-region acquisition only as an initial stage. Choose additional non-overlapping regions where the leading candidates differ. With five Whisper regions the word ranker reached 13/13; with the first two it reached 6/13. Do not authorize automatic early acceptance from this evidence.
5. Fit probabilities on independently verified, episode-grouped calibration data and held-out shows. Evaluate the full sequential policy by source and stage. Compare regularized logistic calibration and isotonic given sufficient data. Freeze thresholds before final evaluation. Invalid calibration, a near tie, insufficient coverage or unresolved contradictions yield Review. Report Brier, ECE, risk-coverage and both wrong-accept denominators.
6. Compare filenames only after identification. Duration differences are notes on strong content matches. Show duplicate assignments and preserve the original decision on manual override. Export local evidence only through explicit user action.

## Data, execution and UI

SQLite entities: Show, Episode, SourceVariant, TimedCue, IndexGeneration, FileEvidence, Decision and Operation. Store raw text, timing, language, cut, source hash, editable metadata and duration provenance. Build indexes beside the active generation and switch transactionally. Key evidence by file/stream/model/configuration; key verdicts additionally by reference generation and verifier/calibration versions. Keep settings, models and databases in independent v2 paths. Import through an explicit read-only consistent v1 snapshot including committed WAL state. Verify row counts and manual edits. Flag missing raw cues for reimport.

GUI and CLI share typed commands for probe, ingest, identify, cancel, inspect, plan and confirm. Stream job-ID-tagged progress and final events and discard stale events after restart. Separate I/O from CPU verification and persistent inference workers; bound queue bytes, concurrency and model count. Warm-probe real operations. On OOM reduce batch size once, then retry the next validated provider. Preserve completed evidence. CPU demux/retrieval and whisper.cpp speech on CPU, RTX Vulkan and Intel Vulkan were exercised. With the same 65 staged windows and tiny model, the timed provider runs took 27.14, 12.30 and 21.93 seconds respectively. Each ranked all 13 correctly. The larger CT2 CUDA wrapper exited abnormally and remains experimental. GPU availability alone cannot select a backend. Prompt before optional downloads.

WPF and stock Qt passed the limited native layout/state probe. Choose stock Qt for Windows and Ubuntu using one UI. WPF would require another Ubuntu UI. Avalonia remains a cross-platform .NET option without an equivalent benchmark in this record. Revisit if Qt fails accessibility, mixed-DPI or packaging gates. Use flexible forms, a virtualized model/view grid, dedicated progress/cancel controls and one state owner per workflow. Build vertical UI slices from M4 onward. Test long paths, grid resize, text scaling, screen readers and native multi-monitor transitions under actual processing load.

## Operation safety, packaging and targets

Preview every operation and require confirmation. Default to verified copies. Reserve destinations exclusively and recheck collisions. Journal intent before side effects. Verify cross-volume copies before deleting the source. On recovery/undo validate identity and contents. Prune only owned empty directories. Test interrupted batches, target races, changed destinations and insufficient space in isolated directories.

Target distinct Windows ZIP and signed MSIX plus Ubuntu tar.gz/deb. Keep state outside installation roots. Require opt-in, checksum verification, size display, repair and CPU fallback for optional runtimes. Review redistribution licenses per actual binary, codec, Qt module and model before packaging. Final installation size is unmeasured. The benchmark speech models span 70.9 MB to 1.62 GB.

Retain existing season throughput goals. Propose a warm-index **p95 of 5 s** per caption-bearing 45-minute episode on the primary laptop and **30 s** for five-window CPU speech. These are targets for new trials. Measured p95 on the 23-minute development videos was at most 0.104 s for captions and 3.85 s for tiny-model audio acquisition. Measure model initialization, queue time, cache state and end-to-end time separately.

Expand to at least three video shows plus mixed, partial, dubbed, bitmap and out-of-library cases. Keep variants together across splits. A 0.5% confident-error gate needs hundreds of independent files even at zero observed errors. Revisit for shortlist misses, loss of correct candidates during alignment, GPU process failures, memory over 4 GB, inaccessible native UI, or loss of manual metadata on import. [Limitations](../LIMITATIONS.md) and [reproduction instructions](../docs/experiments.md).
