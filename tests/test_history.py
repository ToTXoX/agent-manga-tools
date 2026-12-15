"""Check real revision capture, restorable scores and visible loss/gain of ink."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image, ImageDraw

SCRIPTS = Path(__file__).resolve().parents[1] / ".agents/skills/manga-pen/scripts"
sys.path.insert(0, str(SCRIPTS))
import pen_history as history


def scene(*ys):
    strokes = [{"d": [[16, y], [110, y]], "w": 5} for y in ys]
    return {"size": [128, 96], "scale": 2,
            "layers": [{"name": "轮廓", "pen": "G", "strokes": strokes}]}


class Checkpoints(unittest.TestCase):
    def test_record_delete_redraw_restore_and_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "修改"
            source = root / "score.json"

            def render(index, data, *args, success=True):
                if isinstance(data, dict):
                    source.write_text(json.dumps(data), encoding="utf-8")
                    data = source
                result = subprocess.run(
                    [sys.executable, "-B", str(SCRIPTS / "render.py"), str(data),
                     str(root / str(index)), "--history", str(folder), *args],
                    capture_output=True, timeout=60)
                self.assertEqual(result.returncode == 0, success, result.stderr)

            render(1, scene(20, 50), "--note", "初稿")
            first = folder / "000001.json"
            saved = first.read_bytes()
            render(2, scene(20, 50))
            render(3, scene(20, 50), "--focus", "0", "0", "129", "60", success=False)
            render(4, scene(-200), success=False)
            self.assertEqual(history.snapshots(folder), [first])
            with self.assertRaisesRegex(ValueError, "two distinct"):
                history.review(folder, root / "one.gif")
            render(5, scene(20), "--note", "删去下方横线", "--focus", "10", "35", "120", "65")
            render(6, scene(20, 70))
            render(7, first, "--note", "恢复初稿")
            paths = history.snapshots(folder)
            self.assertEqual(len(paths), 4)
            self.assertEqual(first.read_bytes(), saved)
            self.assertEqual(history.read(paths[1]), (scene(20), {
                "note": "删去下方横线", "focus": [10, 35, 120, 65]}))
            self.assertEqual(history.read(paths[-1])[0], scene(20, 50))
            output = root / "changes.gif"
            history.review(folder, output, root / "1/drawing.png")
            with Image.open(output) as gif:
                self.assertEqual(gif.n_frames, 13)
                gif.seek(2)
                self.assertGreaterEqual(gif.info["duration"], 2000)
                colors = gif.convert("RGB").getcolors()
                self.assertTrue(any(r > 150 and g < 100 and b < 80 for _, (r, g, b) in colors))
            with self.assertRaisesRegex(ValueError, "differs"):
                history.review(folder, output, root / "5/drawing.png")

    def test_record_incompatible_canvas_and_missing_versions(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            first = history.record(folder, scene(20))
            with self.assertRaisesRegex(ValueError, "scale"):
                history.record(folder, dict(scene(20), scale=3))
            first.rename(folder / "000002.json")
            with self.assertRaisesRegex(ValueError, "Missing checkpoint"):
                history.record(folder, scene(50))

    def test_focus_uses_logical_coordinates_and_local_pixel_changes(self):
        old = Image.new("RGB", (300, 120), "white")
        new = old.copy()
        self.assertIsNone(history.comparison_box(old, new, None, 3))
        ImageDraw.Draw(new).rectangle((50, 60, 70, 80), fill="black")
        self.assertEqual(history.comparison_box(old, new, [10, 15, 30, 30], 3),
                         (30, 45, 90, 90))
        self.assertEqual(history.comparison_box(old, new, None, 3), (26, 36, 95, 105))
        self.assertIsNone(history.comparison_box(old, new, [0, 0, 10, 10], 3))
