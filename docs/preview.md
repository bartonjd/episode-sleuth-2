# EpisodeSleuth 2 development preview

The current build supports local identification and manual review. The grid reports the dialogue match separately from the file decision. The exported status stays Review until calibration is validated. Matched means the leading subtitle passed the current dialogue checks. A raw score describes evidence supporting the timing fit. It has no probability interpretation. Near ties, duplicate suggestions, conflicting tracks and missing evidence need human inspection.

## Desktop

Start with Python 3.12 or 3.13, FFmpeg and FFprobe on PATH. Install the desktop extra in an environment of your choice with `python -m pip install ".[desktop]"` and run `episodesleuth2 gui`. From the repository with PySide6 installed, use `python -m episodesleuth2`. The Windows development directory also supports launching EpisodeSleuth2.exe next to its _internal folder.

1. In Library, add a trusted SRT, WebVTT, ASS or SSA file or folder. An example name is `Grove (2004) - S01E02 - Observatory.en.srt`. Check the show, title and numbering. A show override applies to the whole batch. Reindex existing replaces the contents of a changed source. Rebuild index reads the cues already stored.
2. Use Open or New to switch libraries. This choice is saved to your v2 settings. Edit a row to correct details. Shift/Ctrl selection allows removal of multiple entries. Removing entries clears indexed data only. Keep the original subtitle files.
3. In Identify, select a file or folder. Compare the local query and reference cues in the lower pane. Review the runner-up margin, elapsed time, evidence type and timing offset. Scan the whole folder together to compare recordings. Wait for the coverage check to finish before reviewing part numbers. Filter by result or search for a name. Export writes all results to a new JSON or CSV file. Exports still contain private paths and episode names.
4. To organize one file, select it, check the displayed reference subtitle and proposed name, then choose Use subtitle for a Matched row. Other results require a manual selection. Choose Copy and inspect Preview. Choose No to stop at a dry run. Move and Rename can remove the original after verification. Use disposable test copies for this development build. History supports confirmed undo for completed operations. Check interrupted operations compares paths and hashes and updates journal status only. An inspect state requires manual checks. Keep both files until resolved.

### Reading the coverage results

- **Part 1 of 2** and **Part 2 of 2** cover successive sections of one reference. **Combined** spans the parts. With the same episode selected manually in the desktop, the proposed filename and preview include the part number for each segment.
- **Exact copy** means equal file size and SHA-256. **Same coverage** means similar sections of one subtitle, potentially with different encoding, cuts or quality. Keep both until you compare them.
- **Partial** covers a shorter interval. **Overlap** means the intervals do not form a clear sequence. **Full length** covers most of the subtitle alongside shorter excerpts. **Shared title** needs more evidence.
- The details show estimated start and end on the subtitle timeline, timing checks and available audio comparisons. A subtitle can end before the credits. The export field `duplicate` indicates identical bytes. `exact_peers` lists those files. `relationship`, `part` and `parts` describe coverage separately. CLI organization still uses an explicit library assignment.

The app compares embedded text with matching local subtitle files. For example, `clip.mkv` can use `clip.eng.sdh.srt`, `clip.ass`, `clip.sup` or `clip.idx` with `clip.sub`. Keep VobSub pairs together. Choose either half to test the pair directly. Language filters apply to tagged neighbors. Forced and commentary tracks identified by supported tags are skipped. The evidence panel and exports show each source's leading candidate and region count. A sidecar can be mislabeled, so confirm its relationship to the media.

When the embedded text has no verified lead, the top two candidates are close, or sources conflict, the engine checks available bitmap tracks and can try speech if configured. The ranker never uses the video title or episode number. The library supplies the proposed name and the input supplies the extension. A same-stem subtitle can contribute separate evidence. When an identical subtitle exists with and without a show year, the dated copy supplies the proposal if the show, numbers and title agree and only one year is present. A trailing (1 & 2) marker is optional in this comparison. Both library entries remain available. After an unsuccessful exact phrase pass the engine tries ordered word alignment, allowing missing words and one edit in longer words. A weak or approximate first speech pass on videos of at least 245 seconds can trigger five additional clips. File changes always require confirmation.

Settings offers CPU or Vulkan via a local whisper.cpp executable and model. Auto tries Vulkan device 0 on a real inference and retries on CPU on a process or device verification failure. This does not select the fastest device. Bitmap OCR requires local Tesseract and appropriate language data. These are optional, separately sourced components. No runtime or subtitle downloads are performed.

## Season Audit

Open Season Audit. Select a video tree and a dedicated reference subtitle folder for one show. Choose Run Season Audit and save a new local HTML file. Open report displays it in your browser. The scan builds a temporary index and uses the configured video extensions at every depth, including archives. The active library and source files stay unchanged.

The Videos view compares each video with a reference after matching embedded captions or speech. Speech requires the configured local provider. If results are weak, the audit can sample five additional clips. Review and unidentified rows have no proposed correction. Partial recordings and explicit catalog warnings also suppress proposals. Shared proposed names may collide. No file operations are available in this report.

The Catalog view lists coverage for each subtitle entry. Missing candidate means no usable match in the scanned tree. It cannot establish absence when there are unidentified videos or gaps in the catalog. Full refers to estimated time coverage. Parts complete means separate intervals collectively cover the reference. Select a video count to see the recordings. Use the folder filter to separate archives, and the season filter to follow the catalog numbering. Export filtered CSV saves the visible rows.

After matching, other local SRT files can provide alternate numbering warnings. They cannot assign an episode. The audit recognizes plain-text catalog notes beginning with `[UNCERTAIN]` followed by the exact subtitle filename. Inspect discrepancies before organizing anything. Reports contain private file paths. Keep them local.

## CLI

Use `episodesleuth2-cli.exe` in the Windows preview, `episodesleuth2` from an installed package, or the following from the source root. Replace example paths and IDs with your own. A dedicated config directory isolates experiments. Keep it out of version control.

```text
python -m episodesleuth2 --config-dir .private/demo build REFERENCES
python -m episodesleuth2 --config-dir .private/demo list
python -m episodesleuth2 --config-dir .private/demo audit VIDEOS REFERENCE_FOLDER .private/audit.html
python -m episodesleuth2 --config-dir .private/demo identify QUERIES --depth -1 --format json
python -m episodesleuth2 --config-dir .private/demo identify VIDEO --format csv
python -m episodesleuth2 --config-dir .private/demo edit 1 --duration-s 1320
python -m episodesleuth2 --config-dir .private/demo remove 1 2
python -m episodesleuth2 --config-dir .private/demo organize VIDEO 1 DESTINATION
python -m episodesleuth2 --config-dir .private/demo history
python -m episodesleuth2 --config-dir .private/demo reconcile
python -m episodesleuth2 --config-dir .private/demo undo OPERATION_ID
```

Edit, remove, organize and undo print a preview first. Repeating the same command with `--confirm TOKEN` executes the reviewed action. CLI output is JSON by default. Only explicit `identify --evidence` includes local dialogue samples. Keep this output private. Exit codes include 0 for success, 1 for no matching inputs or empty list, 2 for usage, configuration or total processing failure and 130 for cancellation. Inspect individual rows for mixed failures.

Default state is %APPDATA%/EpisodeSleuth2 on Windows or $XDG_CONFIG_HOME/episodesleuth2 on Linux (default ~/.config/episodesleuth2). Set EPISODESLEUTH2_CONFIG_DIR to override. Command-line --config-dir takes precedence. Use --library PATH before a subcommand to select a specific v2 file. Keep v1 and v2 locations separate. The local library contains raw cues and cached evidence.

To try `import-v1 SNAPSHOT TRUSTED_FOLDER`, use a separate SQLite backup containing committed WAL state and a fresh v2 library. Supply the narrowest trusted folder containing the recorded local sources. Never point this command at the installed v1 database. Review missing IDs and counts. Unavailable raw sources need separate reimport. The command records each snapshot path once and regenerates the v2 index from local subtitles.

## Development checks and packaging

```text
ruff check episodesleuth2 benchmarks tools tests
python -m unittest discover -s tests -v
python -m PyInstaller --distpath .private/windows --workpath .private/pyi tools/windows.spec
python3 tools/build_linux.py
```

The Windows build uses PyInstaller, PySide6 and local FFmpeg tools on PATH. Use a fresh output directory. Run EpisodeSleuth2.exe --smoke-test with QT_QPA_PLATFORM=offscreen to exercise startup against temporary state. On Ubuntu, the packaging script requires dpkg-deb and builds a Python zip application, tar.gz and deb in .private/linux. Extract the tarball and run ./episodesleuth2/episodesleuth2 --help. These packages require Python 3.12+ and system FFmpeg. The desktop additionally requires PySide6 in the active interpreter. No system installation or update is needed for the extracted tests.

Only the local developer builds have been exercised. Do not distribute them. See [limitations](../LIMITATIONS.md) and [development measurements](../benchmarks/production.md).
