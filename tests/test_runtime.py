"""Platform discovery tests. No native library required."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".agents/skills/manga-pen/scripts"))
import pen_runtime as runtime


@patch.object(sys, "platform", "darwin")
@patch.dict(os.environ, HOMEBREW_PREFIX="", MANGA_PEN_LIB="", MANGA_PEN_DLL="",
            MANGA_PEN_FONT="", MANGA_PEN_FONT_BOLD="")
class MacDiscovery(unittest.TestCase):
    def setUp(self):
        runtime._font_face.cache_clear()
        self.addCleanup(runtime._font_face.cache_clear)

    def test_native_homebrew_prefix_first(self):
        for arch, prefix in (("arm64", "/opt/homebrew"), ("x86_64", "/usr/local")):
            with self.subTest(arch=arch), patch.object(runtime.platform, "machine", return_value=arch):
                first = next(runtime.library_candidates())
                self.assertEqual(first, Path(prefix) / "opt/libmypaint/lib/libmypaint.dylib")

    def test_versioned_library_and_failed_first_attempt(self):
        with tempfile.TemporaryDirectory() as folder:
            os.environ["HOMEBREW_PREFIX"] = folder
            root = Path(folder) / "opt/libmypaint/lib"
            root.mkdir(parents=True)
            (root / "libmypaint.dylib").touch()
            second = root / "libmypaint.0.dylib"
            second.touch()
            with patch.object(runtime.ctypes, "CDLL", side_effect=[OSError("wrong arch"), 123]):
                self.assertEqual(runtime.load_mypaint(), (second, 123))

    def test_explicit_path_and_architecture_diagnostic(self):
        os.environ["MANGA_PEN_DLL"] = "missing"
        os.environ["MANGA_PEN_LIB"] = str(Path(__file__).resolve())
        with patch.object(runtime.ctypes, "CDLL", side_effect=OSError("incompatible architecture")):
            with self.assertRaisesRegex(OSError, "incompatible architecture"):
                runtime.load_mypaint()
        del os.environ["MANGA_PEN_LIB"]
        with self.assertRaisesRegex(FileNotFoundError, "missing"):
            runtime.load_mypaint()

    def test_missing_install(self):
        with patch.object(runtime, "library_candidates", return_value=[]):
            with self.assertRaisesRegex(FileNotFoundError, "brew install libmypaint"):
                runtime.load_mypaint()

    def test_pingfang_collection(self):
        def face(name, size, index):
            faces = [("PingFang TC", "Regular"), ("PingFang SC", "Semibold"),
                     ("PingFang SC", "Regular")]
            if index >= len(faces):
                raise OSError("invalid face")
            return Mock(getname=lambda: faces[index])

        with patch.object(runtime, "_pingfang_paths", return_value=[Path(__file__)]), \
                patch.object(runtime.ImageFont, "truetype", side_effect=face):
            self.assertEqual(runtime._font_face(False)[1], 2)
            self.assertEqual(runtime._font_face(True)[1], 1)

    def test_fallback_and_custom_fonts(self):
        with patch.object(runtime, "_pingfang_paths", return_value=[]), \
                patch.object(runtime.ImageFont, "truetype"):
            self.assertIn("STHeiti", runtime._font_face(False)[0])
            os.environ["MANGA_PEN_FONT"] = "my-font.otf"
            self.assertEqual(runtime._font_face(True), ("my-font.otf", 0))
            runtime._font_face.cache_clear()
            os.environ["MANGA_PEN_FONT_BOLD"] = "my-bold.otf"
            self.assertEqual(runtime._font_face(True), ("my-bold.otf", 0))
