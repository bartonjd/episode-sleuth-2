# EpisodeSleuth 2

Local-first television episode identification for Windows and Ubuntu. The first production implementation includes a local SQLite library, a shared desktop and CLI engine, timed dialogue matching, and a manually confirmed organizer. Automatic decisions remain disabled pending independent calibration. The project is in development.

## Try the preview

Use Python 3.12 or 3.13 with FFmpeg and FFprobe on PATH. The desktop requires PySide6.

```text
python -m pip install ".[desktop]"
python -m episodesleuth2
```

Add trusted reference subtitles in Library, then select a video or folder in Identify. Inspect the evidence before choosing any file operation. Use disposable test copies.

See [desktop and CLI instructions](docs/preview.md), [measurements](benchmarks/production.md), [limitations](LIMITATIONS.md), [the accepted architecture](adr/0001-methodology.md), [milestones](CHECKLIST.md) and [research experiments](docs/experiments.md).

