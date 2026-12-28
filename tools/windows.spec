# -*- mode: python ; coding: utf-8 -*-
"""Build both local launchers against one frozen dependency directory."""

from pathlib import Path
import shutil

root = Path(SPECPATH).parent
binaries = []
for name in ("ffmpeg", "ffprobe"):
    binary = shutil.which(name)
    if binary is None:
        raise RuntimeError(f"Missing {name} on PATH")
    binaries.append((binary, "media-tools"))
analysis = Analysis(
    [str(root / "tools" / "desktop_entry.py")],
    pathex=[str(root)],
    binaries=binaries,
    datas=[],
    hiddenimports=["episodesleuth2.cli"],
    excludes=["numpy", "scipy", "matplotlib", "torch", "pytest", "IPython"],
)
pyz = PYZ(analysis.pure)
gui = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="EpisodeSleuth2",
    console=False,
    upx=False,
)
cli_scripts = [
    *analysis.scripts[:-1],
    ("cli_entry", str(root / "tools" / "cli_entry.py"), "PYSOURCE"),
]
cli = EXE(
    pyz, cli_scripts, [], exclude_binaries=True, name="episodesleuth2-cli", console=True, upx=False
)
dist = COLLECT(gui, cli, analysis.binaries, analysis.datas, upx=False, name="EpisodeSleuth2")
