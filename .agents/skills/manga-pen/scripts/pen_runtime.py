"""Platform dependencies for the native brush engine and replay captions."""
import ctypes
import os
import platform
import sys
from functools import lru_cache
from pathlib import Path

from PIL import ImageFont


def library_candidates():
    if sys.platform == "win32":
        roots = []
        if os.getenv("LOCALAPPDATA"):
            roots.append(Path(os.environ["LOCALAPPDATA"]) / "Programs")
        if os.getenv("ProgramFiles"):
            roots.append(Path(os.environ["ProgramFiles"]))
        for root in roots:
            yield from sorted(root.glob("krita*/bin/libmypaint.dll"), reverse=True)
    elif sys.platform == "darwin":
        prefixes = ["/opt/homebrew", "/usr/local"]
        if platform.machine() == "x86_64":
            prefixes.reverse()
        if os.getenv("HOMEBREW_PREFIX"):
            prefixes.insert(0, os.environ["HOMEBREW_PREFIX"])
        dirs = []
        for prefix in dict.fromkeys(prefixes):
            dirs.extend((Path(prefix) / "opt/libmypaint/lib", Path(prefix) / "lib"))
        for apps in (Path("/Applications"), Path.home() / "Applications"):
            for app in ("Krita.app", "krita.app"):
                dirs.append(apps / app / "Contents/Frameworks")
        for directory in dirs:
            for name in ("libmypaint.dylib", "libmypaint.0.dylib"):
                yield directory / name


def load_mypaint():
    # Explicit settings are authoritative. Keep MANGA_PEN_DLL for existing projects.
    override = os.getenv("MANGA_PEN_LIB") or os.getenv("MANGA_PEN_DLL")
    paths = [Path(override).expanduser().absolute()] if override else library_candidates()
    errors = []
    for path in paths:
        if not path.is_file():
            if override:
                raise FileNotFoundError(f"MyPaint library does not exist: {path}")
            continue
        try:
            if sys.platform == "win32":
                with os.add_dll_directory(str(path.parent)):
                    return path, ctypes.CDLL(str(path))
            return path, ctypes.CDLL(str(path))
        except OSError as exc:
            errors.append(f"{path}: {exc}")
    hint = {
        "win32": "Install Krita or set MANGA_PEN_DLL to the full path of libmypaint.dll.",
        "darwin": "Run 'brew install libmypaint' or set MANGA_PEN_LIB to the full path of libmypaint.dylib.",
    }.get(sys.platform, "Set MANGA_PEN_LIB to the full path of the native library.")
    if errors:
        raise OSError(f"Cannot load libmypaint. Check dependencies and Python architecture "
                      f"({platform.machine()}). {hint}\n" + "\n".join(errors))
    raise FileNotFoundError(hint)


def _pingfang_paths():
    yield Path("/System/Library/Fonts/PingFang.ttc")
    # Newer macOS releases may keep system fonts in mobile asset directories.
    yield from Path("/System/Library/AssetsV2").glob(
        "com_apple_MobileAsset_Font*/*/AssetData/PingFang.ttc")


def _mac_fonts(bold):
    system = Path("/System/Library/Fonts")
    # The order of faces in the PingFang collection varies across macOS releases.
    for pingfang in _pingfang_paths():
        if not pingfang.is_file():
            continue
        preferred = ("semibold", "medium") if bold else ("regular", "normal")
        fallback = None
        for index in range(64):
            try:
                family, style = ImageFont.truetype(str(pingfang), 12, index=index).getname()
            except OSError:
                break
            if family.lower().replace(" ", "").startswith("pingfangsc"):
                if style.lower() in preferred:
                    yield str(pingfang), index
                    return
                if fallback is None:
                    fallback = index
        if fallback is not None:
            yield str(pingfang), fallback
    weights = ("Medium", "Light") if bold else ("Light", "Medium")
    for weight in weights:
        yield str(system / f"STHeiti {weight}.ttc"), 0
    yield str(system / "Supplemental/Hiragino Sans GB.ttc"), 0
    yield "/Library/Fonts/Arial Unicode.ttf", 0


@lru_cache(maxsize=2)
def _font_face(bold):
    custom = (os.getenv("MANGA_PEN_FONT_BOLD") if bold else None) or os.getenv("MANGA_PEN_FONT")
    if custom:
        candidates = [(str(Path(custom).expanduser()), 0)]
    elif sys.platform == "darwin":
        candidates = _mac_fonts(bold)
    else:
        candidates = [("msyhbd.ttc" if bold else "msyh.ttc", 0)]
    for name, index in candidates:
        try:
            ImageFont.truetype(name, 12, index=index)
            return name, index
        except OSError:
            continue
    raise OSError(f"Cannot load replay font {custom or '(system default)'}. "
                  "Set MANGA_PEN_FONT and optionally MANGA_PEN_FONT_BOLD to Chinese font files.")


@lru_cache(maxsize=32)
def replay_font(size, bold=False):
    name, index = _font_face(bold)
    return ImageFont.truetype(name, size, index=index)
