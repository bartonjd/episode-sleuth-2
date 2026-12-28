"""Versioned per-user state. Resolve overrides when opening a session."""

import json
import os
import re
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

DEFAULT_EXTENSIONS = ("mp4", "mkv", "avi", "mov", "m4v")
LANGUAGES = ("auto", "en", "es", "fr", "de", "generic")


def state_path(override: Path | None = None) -> Path:
    path = override or os.environ.get("EPISODESLEUTH2_CONFIG_DIR")
    if path:
        root = Path(path)
    elif os.name == "nt":
        root = Path(os.environ.get("APPDATA") or Path.home() / "AppData/Roaming") / "EpisodeSleuth2"
    else:
        root = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "episodesleuth2"
    root = root.expanduser().resolve()
    legacy = os.environ.get("EPISODESLEUTH_CONFIG_DIR")
    if (
        (legacy and root.is_relative_to(Path(legacy).resolve()))
        or any(part.casefold() in {"episodesleuth", ".episode_sleuth"} for part in root.parts)
        or (root / "gui_config.json").exists()
    ):
        raise ValueError("Select a separate EpisodeSleuth 2 configuration directory.")
    return root


def _integer(value, default, low, high):
    try:
        return max(low, min(high, int(value)))
    except (ValueError, TypeError, OverflowError):
        return default


@dataclass(frozen=True)
class Settings:
    depth: int = 1
    extensions: tuple[str, ...] = DEFAULT_EXTENSIONS
    language: str = "auto"
    workers: int = 0
    theme: str = "auto"
    whisper_exe: str = ""
    whisper_model: str = ""
    backend: str = "auto"
    ocr_exe: str = ""
    ocr_data: str = ""
    active_library: str = ""

    @classmethod
    def parse(cls, data: dict) -> "Settings":
        extensions = data.get("extensions", DEFAULT_EXTENSIONS)
        if isinstance(extensions, str):
            extensions = re.split(r"[,\s]+", extensions)
        if not isinstance(extensions, (list, tuple)):
            extensions = DEFAULT_EXTENSIONS
        cleaned = [x.strip().lower().lstrip(".") for x in extensions if isinstance(x, str)]
        valid = tuple(dict.fromkeys(x for x in cleaned if re.fullmatch("[a-z0-9]{1,12}", x)))

        def option(key, choices):
            value = data.get(key)
            return value if value in choices else choices[0]

        paths = {
            k: data[k]
            for k in ("whisper_exe", "whisper_model", "ocr_exe", "ocr_data", "active_library")
            if isinstance(data.get(k), str)
        }
        return cls(
            depth=_integer(data.get("depth"), 1, -1, 100),
            extensions=valid or DEFAULT_EXTENSIONS,
            workers=_integer(data.get("workers"), 0, 0, 32),
            language=option("language", LANGUAGES),
            backend=option("backend", ("auto", "cpu", "vulkan0", "vulkan1")),
            theme=option("theme", ("auto", "light", "dark")),
            **paths,
        )


def library_path(root: Path, settings: Settings) -> Path:
    if settings.active_library:
        path = Path(settings.active_library)
        if not path.is_absolute() or not path.is_file():
            raise ValueError("Saved library unavailable. Select another with --library PATH.")
        return path
    return root / "library.sqlite3"


def load(root: Path) -> tuple[Settings, str]:
    try:
        data = json.loads((root / "settings.json").read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("version") != 1:
            raise ValueError("Unsupported settings format")
        return Settings.parse(data), ""
    except FileNotFoundError:
        return Settings(), ""
    except (ValueError, OSError) as exc:
        return Settings(), f"Using default settings. {exc}"


def save(root: Path, settings: Settings) -> None:
    root.mkdir(parents=True, exist_ok=True)
    temp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=root, delete=False)
    try:
        with temp:
            json.dump({"version": 1, **asdict(settings)}, temp, indent=2)
            temp.flush()
            os.fsync(temp.fileno())
        os.replace(temp.name, root / "settings.json")
    finally:
        Path(temp.name).unlink(missing_ok=True)
