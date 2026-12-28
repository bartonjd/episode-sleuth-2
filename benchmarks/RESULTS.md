# M2 measurements

Windows 11 Pro 10.0.26300, Alienware 18 Area-51, Core Ultra 9 275HX, 63.5 GiB addressable RAM, RTX 5080 Laptop GPU (16,303 MiB, driver 592.02). FFmpeg 8.0. The research interpreter was CPython 3.12.14; inference environments used 3.13.14. The library contained 190 SRT sources from two shows. Only one supplied video: 13 episodes of 22.88-23.19 minutes. Manifest preparation took 2.15 s for the paired season and 1.33 s for the reference-only collection. Neutral-name copies totaled 3.76 GB and all 13 matched their source SHA-256.

## Real-media comparison

| Method | Rank 1 agreement with owner-verified label | Measured timing |
|---|---:|---|
| Pinned v1, Vosk small CPU, one worker | 13/13; 12 accepted, 1 Review | Batch 109.16 s; file p50 7.70 s, nearest-rank p95 14.41 s. Ingestion 3.60 + 55.02 s. |
| Embedded EIA-608, lexical positions and timing | 13/13 in three runs | Probe, demux, parse and rank: 1.23, 1.20, 1.22 s per season. File p50 0.092-0.093 s, p95 0.096-0.104 s. Build from parsed cues 1.44 s. |
| Embedded EIA-608, SQLite FTS5 BM25 | 13/13 in three runs | 2.08, 2.26, 2.25 s per season. File p50 0.155-0.173 s, p95 0.223-0.230 s. Build from parsed cues 0.27 s. Retrieval only. |
| Whisper tiny CPU with word positions | 13/13 | Init 1.44 s; acquisition 30.02 s, p50 2.23 s/file, p95 3.85 s/file. Ranking p50 0.44 ms. |
| Vosk small CPU with word positions | 12/13 after timing, 13/13 before | Init 0.53 s; acquisition 117.57 s, p50 9.49 s/file, p95 11.04 s/file. Ranking p50 0.87 ms. |
| CT2 large-v3-turbo FP16 on NVIDIA | 65/65 text outputs; abnormal process exit | Wrapper reported CUDA and 113.423 s for 65 staged windows. Exit code 3221226505. Failed provider trial. |

After the runs, the owner independently confirmed all 13 identities. The private confirmation is keyed to the tested file hashes. The evaluation joined the winning show, season, episode and episode title to a unique reference source. All 13 ranking identities matched the expected reference. V1 had 0 wrong accepts / 13 files and 0 / 12 accepts; Review rate was 1/13. V2 emits research rankings. Automatic coverage under the proposed uncalibrated policy is zero. Wrong/accepted, Brier and ECE are undefined without the relevant decisions and probabilities. Even under independence and representative sampling, 0/13 has a one-sided 95% error upper bound of 20.6%. This development season lacks both guarantees.

The Vosk comparison controls model, stream, windows, library, show hint (none) and CPU tier. Decoder chunking, scheduling and WAV handling differ. All audio methods used five 12 s windows at 10/30/50/70/90% of duration. Caption methods demuxed the full track and selected the same time spans. Single-run times include background workload variation. The three live-text repeats kept the index resident and recomputed each decision with warm filesystem caches. Staging and library preparation are excluded from identification time. CUDA used a larger model and intermediate WAVs.

## Matched speech backend comparison

The same local Whisper tiny checkpoint was converted once with whisper.cpp's v1.8.3 converter. The same whisper.cpp executable, model, 65 predecoded 12 s windows and decoder settings ran on all three devices. Device selection was checked against the actual provider log and successful exit. Each ranked 13/13 correct after word-based temporal verification.

| Device | Provider time, monitored run | Peak sampled provider-tree working set | Earlier run without sampler |
|---|---:|---:|---:|
| CPU, GPU explicitly disabled | 27.14 s | 204.2 MiB | Not run |
| RTX 5080 Laptop, Vulkan device 0 | 12.30 s | 153.7 MiB | 17.63 s |
| Intel integrated graphics, Vulkan device 1 | 21.93 s | 357.1 MiB | 22.17 s |

Provider times include process/model start through exit, consume staged PCM and exclude demux, retrieval and UI. The 100 ms working-set sampler excludes GPU device allocations and other application components. Both graphics devices completed two separate process runs. This supports testing Vulkan first for GPU ASR; OOM recovery, isolated VRAM and production packaging remain open. Converted checkpoint SHA-256 a38bcb31dcd68cf7d9a630e2148ccf0656f95ac87c5bcbc4064a689f383b2059 (77,691,713 bytes); executable SHA-256 fa9c3a522440c7bb50cffd2d101ab9fed90b43c22036949e4d61cce0ed2299e9.

## Retrieval ablations

Each entry is a count out of 13. The last column counts queries for which the verifier found any timed candidate after all episodes of the target show were removed before building a new 177-reference index. This is a diagnostic for unsafe acceptance based on temporal support alone.

| Channel and source | Raw top 1 | Recall@32 | Timed top 1 | First two regions only | Withheld returned candidate |
|---|---:|---:|---:|---:|---:|
| Word bigrams, embedded | 13 | 13 | 13 | 12 | 6 |
| Phonetic bigrams, embedded | 13 | 13 | 13 | 12 | 12 |
| Word-internal 4-grams, embedded | 13 | 13 | 13 | 4 | 7 |
| Word bigrams, Whisper | 13 | 13 | 13 | 6 | 5 |
| Phonetic bigrams, Whisper | 13 | 13 | 13 | 5 | 7 |
| Character 4-grams, Whisper | 11 | 13 | 8 | 1 | 5 |
| Word bigrams, Vosk | 13 | 13 | 12 | 6 | 4 |
| Phonetic bigrams, Vosk | 13 | 13 | 12 | 6 | 4 |
| Character 4-grams, Vosk | 8 | 12 | 7 | 1 | 2 |

All three same-reference controls ranked 13/13. The embedded track and sidecar had different normalized full-file word sequences in all 13 cases, but may share provenance. CPU ASR provides the independent audio condition. Coarse timing dropped one correct Vosk candidate. An unconditional two-window early exit lost seven correct Whisper guesses.

## Synthetic, bitmap, WSL and UI results

- The supplied seed-42 experiment reproduced all 205 non-timing case records on 1,000 synthetic documents. Zero incorrect accepts. Index build 0.1702 s, median query 0.3007 ms. Random words are unusually distinctive, unknown tokens never collide, duplicate anchors can inflate support and clean/degraded examples share episodes.
- Tesseract exactly recognized one generated caption after both PGS and DVD packet decoding. Single-process PGS decode/OCR 0.084/0.407 s; DVD subtitle in Matroska 0.079/0.163 s. Single known crop and clean palette.
- WSL2 Ubuntu 24.04 CPU replay: embedded evidence, same 190 references, 13/13 top guesses, 1.605 s word-index build, rank p50/p95 0.62/1.18 ms. GPU visibility was confirmed. WSL inference remains untested.
- Windows PySide6 6.11.2 and WPF: 1,000 synthetic rows. Qt grid height grew from 514 to 994 logical units on resizing 800x600 to 1920x1080; WPF grew from 490.48 to 970.48. Both resized back, retained numeric text and reached Cancelled. WPF reported native 125% scaling. Qt offscreen runs verified effective 100/125/150/200%. Native process overrides produced monitor-dependent ratios.

## Fingerprints of experiment inputs

| Input | SHA-256 |
|---|---|
| Supplied synthetic script | 55100e7888ec286debe8ab643d8538c2942b2d95c50c826dcb47f33319f75aca |
| Whisper tiny, 75,572,083 bytes | 65147644a518d12f04e32d6f3b26facc3f8dd46e5390956a9424a650c0ce22b9 |
| CT2 turbo model.bin, 1,617,884,929 bytes | e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da |
| Vosk small tree, 70,898,967 bytes | 57929637421baa20ff74ffb194f48e7c4a5bd0c09eac1c79a3c305ddf32db038 |

Vosk tree hash input is each sorted relative POSIX path, NUL delimiter and binary file SHA-256. The CUDA wrapper identified itself as standalone Faster-Whisper-XXL r245.4. The private manifests retain individual corpus hashes.
