# Read-only baseline audit

The control uses tag v1.21.0b, commit 82571c523c5420e1c39de4101acbcbfa6346f06f. The existing local developer checkout was older. A separate sparse checkout supplied the exact control. Upstream issue search returned no issue records. Source history, test failures, the layout report and companion research supplied the defect evidence.

| Area | Baseline observation | v2 implication |
|---|---|---|
| Input | engine/matcher.py transcribes five fractional windows before scoring, opens FFmpeg per window and writes temporary WAV. | Measure content acquisition separately. Try embedded text before audio and pipe short PCM spans. |
| Matching | engine/scoring.py boosts show and episode-title matches and can relax Review thresholds. engine/matcher.py exempts a winner at raw confidence 0.90 or above from its near-tie check. | Blind neutral media filenames. Keep filename comparison downstream and enforce margin regardless of score. |
| Library | fingerprint_core.py indexes derived features in SQLite. The media row contains source and title metadata. Raw timed cues are unavailable for reconstructing a new lexical index in general. | Define canonical ID plus source variants. Rebuild from a verified source or report missing cues. |
| UI | gui/widgets.py documents stepper buttons and right margins taking the spin box text area's width at elevated DPI. A stale splitter height could squeeze controls. The upstream layout report exercised offscreen windows. | Use stock flexible controls, reflow and persist validated geometry. Test actual native layouts too. |
| Operations | The changelog describes optional preview and path-based undo with empty-folder pruning. | Confirm all operations, record file identity and ownership, and revalidate each reversal. |
| Packaging | Upstream build, MSIX and user-path fixes establish side-by-side identity and settings regressions to test. | Give v2 fresh executable, package, settings and database identities. |

Isolated upstream suite on Windows/Python 3.13.14: **158 passed, 2 skipped, 2 failed**. A test assumed a Linux /proc path could never be created; the three empty test directories on Windows were removed. A parallel-ingestion test produced zero fingerprints in spawned workers after WinError 6 while sequential ingestion produced 1,920. The measured control used one worker and successfully indexed 190 episodes. These results describe this run only.

[Tagged upstream source](https://github.com/bartonjd/episode-sleuth/tree/82571c523c5420e1c39de4101acbcbfa6346f06f)
