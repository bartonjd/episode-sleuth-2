# Development measurements for the first v2 application

These trials use the production code in episodesleuth2, separate from the [M2 prototypes](RESULTS.md). The primary host ran Windows 11 with local media and an RTX 5080 Laptop GPU. The same 13 owner-verified files from one season served as development queries. Only the private scoring step could access the expected labels. Media copies used neutral names with no adjacent subtitle files. References included 13 same-show and 177 other-show subtitles. Embedded text may share an upstream source with the references.

## Local measurements

| Exercise | Result | Wall time |
|---|---|---:|
| Build from 190 local SRTs | 190 canonical episodes | 18.125 s |
| Full library, embedded EIA-608, empty verdict cache | 13/13 first candidates correct, 13 Review | 7.422 s |
| Repeat with 13 verdict cache hits | 13/13 first candidates correct, 13 Review | 0.547 s |
| Other-show library only, 177 entries | 0/13 suggestions, 13 Review | 6.969 s |
| Speech adapter forced on all 13, Vulkan 0 | 13/13 first candidates correct | 37.48 s |
| Rebuild from isolated v1 control backup | 190/190 imported, no missing sources, control database and settings hashes unchanged | 7.469 s |

The first withheld-show pass returned weak suggestions for all 13 despite the Review outcome. The verifier now requires supported anchors in at least two separated regions. These tables report a rerun on the same development set after that change. The withheld trial is a development ablation. It cannot estimate false acceptance on independent unknowns. Automatic acceptance was disabled for all inputs. Wrong accepts per accepted file is undefined. The timing comparisons are single local runs with uncontrolled OS cache and background load. The application did not establish a speed or accuracy improvement over v1.

## Repeat locally

1. Use the private manifest and neutral-copy process in [experiments](../docs/experiments.md). Keep labels and source paths out of the matching process. Use a fresh configuration folder for each library.
2. Follow the [CLI instructions](../docs/preview.md) to build both directories into the full library and only the decoy directory into the withheld library. Use the default settings and separate state for each. This preview uses index algorithm 1 and policy word-time-review-1.
3. Time iteration over Engine.run for identify with a monotonic clock. Count returned results, cached flags, candidates and status. Score the first candidate against the private ID map only after identification. Repeat without rebuilding. The caption timer includes discovery, probes, extraction and hashing, ranking and cache writes. It excludes preparing media, opening the library and loading labels.
4. To isolate speech, invoke media.probe and media.speech per file with language en and the same whisper.cpp tiny model used for M2. Rank each track with matching.rank in a single read snapshot. The speech timer includes five 12-second clips per file at 10, 30, 50, 70 and 90 percent, helper startup, inference and retrieval. The earlier predecoded GPU prototype used a different timing boundary.
5. Use SQLite backup on the isolated control. Time v2 library initialization and import_legacy, inspect counts and confirm control hashes after closing. Use only a consistent backup and trusted local originals.
6. Run the generated unittest suite. Local Windows passed 21 tests, including the native Qt workflow. The same workflow passed four offscreen scale factors. WSL Ubuntu 24.04 passed 20 tests and skipped Qt. A local Windows frozen build opened against disposable state and its CLI reproduced the 13 cached rankings. The extracted Ubuntu deb started and the tar application ingested and ranked a generated example.

## M5 acquisition follow-up

The updated preview passed 26 Windows tests and 25 headless Ubuntu tests with one desktop skip. Four simulated scale factors passed. The same 13 queries ranked correctly in 7.031 s with an empty verdict cache and 0.593 s on repeat. The withheld library returned zero candidates in 6.547 s. These remain development observations.

A separate test placed an incorrect same-show subtitle beside a disposable neutral video copy. The embedded captions and speech retained the correct lead, the sidecar pointed to the wrong episode, and the result displayed a conflict with all three sources in Review. A generated test also checks that a strong embedded match skips bitmap recognition even when the bitmap stream comes first.

Generated PGS, Matroska DVD and paired VobSub IDX/SUB packets produced the exact expected text with the local Tesseract adapter. Real disc sources remain outstanding. [Limitations and remaining evidence](../LIMITATIONS.md).

## M6 same-show negative controls

The harder control keeps all other episodes from the same show available. For each query, remove its canonical episode and every variant from a temporary RAM snapshot and run the embedded text ranker. Roll back before the next query. The original two-region rule returned a wrong suggestion in 11 of 13 trials. Every result still required Review.

Requiring at least a quarter of usable query regions, with a minimum of two, reduced these suggestions to 1 of 13. For dense queries the verifier then excluded phrases found in at least three episodes and at least one quarter of the candidate show. The combined policy returned zero suggestions in the same 13 negative trials. The five-window speech path retains its two-region floor. The change invalidates old decision cache entries.

Policy word-time-review-4 ranked all 13 correct first in 6.843 s, repeated in 0.610 s, and gave no suggestions with the whole show withheld in 6.422 s. These wall times use the earlier Engine.run protocol. The development negatives influenced both choices. They cannot establish release risk, generalization or probability calibration.

Reproduce the final control with a verified local JSON manifest containing files with file_id, sha256 and label (show, optional year, season and a single-element episodes array). Use one neutral MP4 named for each ID and exactly one embedded text track per video. The script checks hashes and prints aggregate counts only.

```text
python -m benchmarks.holdout LIBRARY.sqlite3 NEUTRAL_FOLDER VERIFIED.json
```

Local regression checks passed 28 Windows tests and 27 Ubuntu headless tests with Qt skipped. Four simulated desktop scales passed on Windows.
