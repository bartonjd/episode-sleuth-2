# Reproduce the research

Use a separate checkout and Python 3.12+ for research. Simple CI checks need Python and Ruff. Native experiments additionally use existing local FFmpeg/FFprobe, PySide6, Pillow, Vosk and/or Whisper runtimes and local models. The upstream control requires its own dependencies. No research command downloads television content. Private outputs contain paths, identities or dialogue. Keep them in the ignored scratch directory.

In PowerShell set SEASON, REFS, V1_PYTHON, VOSK_MODEL, WHISPER_PYTHON, WHISPER_MODEL, CT2_EXE, CT2_MODEL and RESEARCH_INPUTS environment variables to your own authorized locations. V1_PYTHON must have the upstream dependencies. WHISPER_MODEL points at a local checkpoint. Run from the repository root and use fresh output paths for each trial.

~~~powershell
New-Item -ItemType Directory -Force .private | Out-Null
python tools/build_benchmark_manifest.py "$env:SEASON" .private/season.json --collection season
python tools/build_benchmark_manifest.py "$env:REFS" .private/library.json --collection library
python "$env:RESEARCH_INPUTS/episode_sleuth_matcher_experiment.py" --episodes 1000 --seed 42 > .private/synthetic.json
git clone --depth=1 --filter=blob:none --no-checkout --branch v1.21.0b https://github.com/bartonjd/episode-sleuth.git .private/v1
git -C .private/v1 sparse-checkout set --no-cone '/*.py' '/*.toml' '/*.md' '/*.txt' '/engine/' '/cli/' '/gui/' '/tests/*.py'
git -C .private/v1 checkout --detach HEAD
& $env:V1_PYTHON -B -m benchmarks.v1_control --checkout .private/v1 --output .private/control --season "$env:SEASON" --references "$env:REFS" --model "$env:VOSK_MODEL" --manifest .private/season.json
python -m benchmarks.acquire embedded .private/control/queries .private/embedded.json
& $env:V1_PYTHON -B -m benchmarks.acquire vosk .private/control/queries .private/vosk.json --model "$env:VOSK_MODEL"
& $env:WHISPER_PYTHON -B -m benchmarks.acquire whisper .private/control/queries .private/whisper.json --model "$env:WHISPER_MODEL" --device cpu
python -m benchmarks.evaluate --collection .private/season.json "$env:SEASON" --collection .private/library.json "$env:REFS" --acquisition .private/embedded.json --acquisition .private/vosk.json --acquisition .private/whisper.json --output .private/comparison.json
python -m benchmarks.live_text --collection .private/season.json "$env:SEASON" --collection .private/library.json "$env:REFS" --queries .private/control/queries
python -m benchmarks.ct2_batch "$env:CT2_EXE" "$env:CT2_MODEL" .private/control/queries .private/gpu-trial
~~~

Use a separate truth document for the verified development experiment. The top-level field `verification` must be `owner-confirmed`. Only set it after checking the owner's confirmation for the exact file hashes. Never convert a provisional manifest by relabeling it. The experiment rejects provisional row provenance and duplicate digests. For each query, measure top choice, wrong choice and unresolved results with the answer present. Then remove the episode, its variants and identical reference bytes filed elsewhere, and count suggestions with the answer absent. Use the optional `--speech` argument for saved speech regions from the same neutral IDs.

Treat season audits as recovery exercises. The reference catalog defines proposed labels. Current filenames, sibling subtitles, prior matcher output and agreement between copies cannot validate identities. Keep all versions of each episode together when splitting development and future held-out sets.

The manifest records episode lists, title/year, source/variant, language if known from the stream, duration, size, SHA-256, relative path, file ID and filename provenance. IDs stay stable when a collection moves with its relative layout. Preserve a separate owner-reviewed truth file keyed by file ID and hash. Regenerating a manifest must never promote provisional labels. Inspect flagged missing pairs, overlapping claims, ambiguous names and probe failures. The evaluator requires resolved structural flags and checks source digests. Separate same-reference, embedded track, OCR and speech conditions. Only aggregate results belong in public reports.

For future calibration, group by canonical show/episode and unite variants before assigning development/calibration/test folds. Reserve whole shows where feasible. Lock eligibility and a manifest digest before tuning. Missing hypotheses count as wrong on top-1. Independently count unknown false acceptance, clean Review and composite Review recall. Repeat cold/warm and record p50/p95, queue and initialization time, process-tree peak RSS, VRAM and bytes read. The current harness is development-only.

## Model-equivalent CPU and GPU comparison

Use the existing Whisper tiny checkpoint and the [upstream v1.8.3 conversion script](https://github.com/ggml-org/whisper.cpp/blob/v1.8.3/models/convert-pt-to-ggml.py). The second converter argument points to the directory containing the installed whisper/assets folder. This reuses the model locally. CT2 staging produces the required 65 WAV windows even if the provider subsequently exits abnormally. Select device IDs from the installed whisper.cpp log.

~~~powershell
New-Item -ItemType Directory -Force .private/converted | Out-Null
& $env:WHISPER_PYTHON -B "$env:CONVERTER" "$env:WHISPER_MODEL" "$env:WHISPER_PACKAGE_PARENT" .private/converted
foreach ($dev in 'cpu','0','1') {
    & $env:WHISPER_PYTHON -B -m benchmarks.vulkan_batch "$env:VULKAN_EXE" .private/converted/ggml-model.bin .private/gpu-trial .private/season.json ".private/cpp-$dev" --device $dev --measure-rss
    if ($LASTEXITCODE) {exit $LASTEXITCODE}
}
python -m benchmarks.score_control .private/control/control.db .private/control/results.json .private/owner-confirmed-truth.json
~~~

Use the evaluator with the resulting acquisition.json files. The private truth file has a files array of owner-reviewed file_id, sha256 and label records. The optional RSS sampler uses psutil at 100 ms intervals.

## Native UI and bitmap checks

~~~powershell
& $env:V1_PYTHON -B -m benchmarks.ui_qt .private/qt-native.json
powershell.exe -NoProfile -STA -File benchmarks/ui_wpf.ps1 -OutputFile .private/wpf.json
$env:QT_QPA_PLATFORM='offscreen'
foreach ($factor in '1','1.25','1.5','2') {
    $env:QT_SCALE_FACTOR=$factor
    & $env:V1_PYTHON -B -m benchmarks.ui_qt ".private/qt-offscreen-$factor.json" --font "$env:TEST_FONT"
}
Remove-Item Env:QT_QPA_PLATFORM,Env:QT_SCALE_FACTOR
python -m benchmarks.bitmap_ocr "$env:TEST_FONT" "$env:TESSERACT" "$env:TESSDATA" .private/generated-bitmap
ruff check benchmarks tools tests
python -m unittest discover -s tests -v
~~~

Use an installed TrueType font, Tesseract executable and local English tessdata. Keep generated subtitle packets private. The Windows prototypes close themselves. For real mixed-DPI acceptance repeat the native test on each display, move the window, change scaling, resize, inspect numeric text/focus, switch themes and run a screen reader while processing. A synthetic cancel transition does not test background inference cancellation.

## Repeating on another machine

From a local checkout on the secondary Windows PC, run the following inventory, then the manifest, live-caption, GPU and UI commands above using paths local to that machine. Retain exact model hashes, host/provider versions and a private report. For Ubuntu, run the Python commands using local mount paths. Windows management and SSH were unavailable in this session.

~~~powershell
Get-CimInstance Win32_ComputerSystem | Select-Object Model,TotalPhysicalMemory
Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version
Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion
Get-PSDrive -PSProvider FileSystem | Select-Object Name,Free
python --version
ffmpeg -version
~~~

Before repeating the upstream pytest suite on Windows, isolate user state and mount a disposable filesystem or VM for its Linux-specific absolute /proc test. Use the exact fixtures from the same revision and temporary scratch storage. The v1 CLI benchmark itself does not run that test.
