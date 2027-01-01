# Development measurements for the first v2 application

These trials use the production code in episodesleuth2, separate from the [M2 prototypes](RESULTS.md). The primary host ran Windows 11 with local media and an RTX 5080 Laptop GPU. The same 13 owner-verified files from one season served as development queries. Only the private scoring step could access the expected labels. Media copies used neutral names with no adjacent subtitle files. References included 13 same-show and 177 other-show subtitles. Embedded text may share an upstream source with the references.

## Season Audit validation

The recovery collection is intentionally disordered. Retire any interpretation of agreement with its filenames as accuracy. Timing agreement with a prior matcher is a consistency observation. Equal hashes establish identical file bytes. Overlapping excerpts support related recordings. Neither establishes an official episode label. The reference folder supplies the requested naming convention and is itself subject to labeling errors.

The audit uses embedded captions and speech without sibling subtitle files. Other SRT numbers are compared only after identification. A warning requires at least 300 shared unique five-word phrases covering at least 70 percent of the larger phrase set. This heuristic can also detect different episode ordering conventions.

The separate owner-confirmed development set contains 13 distinct recordings, verified by digest. Each missing-answer trial removes all variants for the correct episode and other entries with the same subtitle digest from a disposable database. Each row below reuses the same 13 identities.

| Evidence | Top choice correct | Wrong top choice | Unresolved | Any suggestion with answer removed |
| --- | ---: | ---: | ---: | ---: |
| Embedded text | 13 | 0 | 0 | 0 |
| Saved Whisper regions | 13 | 0 | 0 | 1 |
| Saved Vosk regions | 12 | 0 | 1 | 0 |
| Fresh speech only, including retries | 13 | 0 | 0 | 2 |

The live trial disabled caption acquisition, used the installed local speech provider and ran the audit recheck for weak results. Both wrong suggestions with the answer absent stayed in Review without a proposed name. The other 11 had no candidate. The packaged audit CLI also supplied 13 matching proposals with the verified subtitle folder present. These small development trials cannot measure general accuracy or justify automatic actions.

## Coverage experiments

Independent development trials preceded the batch comparison.

| Method | Observation |
| --- | --- |
| Quarter-second caption activity | In 12 additional embedded tracks, at least three of five independent windows agreed within 35 seconds of the dialogue offset. None of 12 deliberately different references produced three offsets near the predicted position. |
| Fixed audio excerpts | Two or three of three 18-second samples aligned in each of four suspected overlapping pairs. Neither of two negative pairs aligned. |
| Audio energy against caption activity | The prior speech candidate won only 13 of 30 windows among five choices. Excluded from ranking. |
| Consonant classes between exact neighbors | On saved speech samples, unchanged at 13/13 and 12/13 with two recognizers. Removing the correct reference still yielded one and zero suggestions respectively. Kept in benchmarks only. |
| Targeted retry | Tested candidate-specific window selection separately with generated captions and six speech cases with an injected competitor. Three controls remain fixed. Accuracy on real near ties is unknown. |
| Local synthesized speech with cepstral features and subsequence dynamic time warping | The expected passage won 8 of 13 trials against two controls per excerpt. The local prototype used an installed voice and no external alignment package. Excluded from the app. |
| File identity | Equal sizes triggered whole-file SHA-256 comparison. Two pairs in a separate DVD collection matched. |

The combined development run on 18 recordings returned 11 ordinary matches, two same-coverage pairs and one group containing two parts plus a combined recording. The separate 25-file trial produced four exact-copy rows and a short partial recording. These are observations from development folders. They cannot establish a general error rate. All results still require review.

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

## Subtitle naming and transcription differences

The updated policy word-time-review-7 uses a separate match finding while keeping approval in Review. The naming test compares original files, neutral-name copies with no neighboring captions and a forced speech pass. In a second private development season, all 18 videos produced the same library choices across those runs. Eleven files had a unique target. Seven shared three targets. The proposed names reproduced the reference stems with the media extension. This checks consistency against the supplied reference titles. It cannot establish whether an upstream title is correct. The six files requiring speech in the main run reuse that method in the speech comparison.

Two controlled wording tests used five 12-second windows per reference at 10, 30, 50, 70 and 90 percent of the last cue time. Append one character to every fifth normalized word starting at the first. Both the exact phrase pass and the updated matcher recovered 14/14 references. In a separate stress test, discard words shorter than four characters and append one character to alternating remaining words. The exact phrase pass returned no correct matches. Approximate verification recovered 9/14, leaving five unresolved. Both tests yielded zero wrong suggestions and zero suggestions after removing each true episode in turn. These are synthetic perturbations of reference text.

A third private season had 23 unique videos and 23 subtitles of unknown origin. The original speech pass agreed with 22 filename labels, with one abstention. The retry at 17, 37, 57, 77 and 97 percent recovered the missing candidate. The updated neutral-name run agreed with all 23 provisional labels. These results include one short video and are excluded from verified accuracy estimates. Independent calibration remains pending.

A second library contained additional yearless entries with identical subtitle hashes. Eight false ties appeared for this season. Retrieval suppresses the yearless copy only when exactly one series year is represented for that digest and the normalized show, episode numbers and title agree. Both sources remain in storage. Different years or conflicting episode numbers remain separate.

Windows passed 34 local tests and all four simulated desktop scales. WSL passed 33 tests with the desktop skipped.
