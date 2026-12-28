"""Build local development packages with Ubuntu's Python and FFmpeg as dependencies."""

import shutil
import subprocess
import tarfile
import tempfile
import tomllib
import zipapp
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    name = "episodesleuth2"
    out = ROOT / ".private" / "linux"
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        src = work / "src"
        (src / name).mkdir(parents=True)
        for path in (ROOT / name).glob("*.py"):
            shutil.copyfile(path, src / name / path.name)
        package = work / "pkg"
        binary = package / "usr" / "bin" / name
        binary.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "tools" / "cli_entry.py", src / "__main__.py")
        zipapp.create_archive(src, binary, interpreter="/usr/bin/env python3", compressed=True)
        binary.chmod(0o755)
        docs = package / "usr" / "share" / "doc" / name
        docs.mkdir(parents=True)
        for filename in ("README.md", "LIMITATIONS.md", "NOTICE", "docs/preview.md"):
            shutil.copyfile(ROOT / filename, docs / Path(filename).name)
        with tarfile.open(out / f"{name}-{version}.tar.gz", "w:gz") as archive:
            archive.add(binary, arcname=f"{name}/{name}")
            archive.add(docs, arcname=f"{name}/docs")
        control = package / "DEBIAN" / "control"
        control.parent.mkdir()
        control.write_text(
            f"""Package: {name}
Version: {version.replace(".dev", "~dev")}
Section: video
Priority: optional
Architecture: all
Maintainer: EpisodeSleuth 2 maintainers <bartonjd@users.noreply.github.com>
Depends: python3 (>= 3.12), ffmpeg
Suggests: python3-pyside6.qtwidgets
Description: Local episode identification development CLI
 Uses a local timed subtitle library. Desktop requires PySide6.
""",
            encoding="ascii",
        )
        deb = out / f"{name}-{version}_all.deb"
        subprocess.run(["dpkg-deb", "--root-owner-group", "--build", package, deb], check=True)
        check = work / "unpacked"
        subprocess.run(["dpkg-deb", "-x", deb, check], check=True)
        for executable in (binary, check / "usr" / "bin" / name):
            run = subprocess.run(
                [executable, "--config-dir", work / "test", "settings"],
                check=True,
                capture_output=True,
                cwd=work,
            )
            if b'"depth": 1' not in run.stdout:
                raise RuntimeError("Failed to launch packaged CLI")
        print("Ubuntu CLI and extracted deb passed startup tests")


if __name__ == "__main__":
    main()
