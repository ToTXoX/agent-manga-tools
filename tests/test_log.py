"""The action log retains discarded lines as well as the final strokes."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image, ImageChops, ImageOps

SCRIPTS = Path(__file__).resolve().parents[1] / ".agents/skills/manga-pen/scripts"
sys.path.insert(0, str(SCRIPTS))
from pen_log import PenLog, read_log, replay


class ActionLog(unittest.TestCase):
    def test_shape_rejects_empty_layer_before_creating_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = PenLog(Path(tmp) / "actions.jsonl", (120, 90))
            book.layer("结构", "P")
            book.stroke("12 40 Q45 8 95 42")
            book.layer("轮廓", "G")
            target = Path(tmp) / "造型"
            with self.assertRaisesRegex(ValueError, "轮廓"):
                book.save_shape(target, guides="结构", lines="轮廓")
            self.assertFalse(target.exists())

    def test_shape_preserves_guides_and_can_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "actions.jsonl"
            book = PenLog(path, (120, 90), scale=2)
            book.layer("颅骨", "P", w=4)
            book.stroke("12 40 Q45 8 95 42")
            book.layer("脸", "G", w=3)
            book.stroke("15 44 Q45 86 81 54")
            book.layer("头发", "G", w=3)
            book.stroke("9 38 Q45 2 102 41")
            overlay = book.drawing()
            book.visible("颅骨", False)
            line = book.drawing()
            before = path.read_bytes()
            target = Path(tmp) / "造型"
            with self.assertRaises(ValueError):
                book.save_shape(target, guides="颅骨", lines=["颅骨", "脸"])
            book.save_shape(target, guides="颅骨", lines=["脸", "头发"])
            for name, expected in (("line", line), ("structure", overlay)):
                with Image.open(target / (name + ".png")) as saved:
                    self.assertEqual(saved.size, (240, 180))
                    self.assertIsNone(ImageChops.difference(saved, expected).getbbox())
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(book.scene, read_log(path))
            book.replace("头发", 0, "9 36 Q45 1 102 40")
            with self.assertRaises(FileExistsError):
                book.save_shape(target, guides="颅骨", lines=["脸", "头发"])
            self.assertEqual((target / "actions.jsonl").read_bytes(), before)
            self.assertEqual(PenLog(target / "actions.jsonl").drawing().tobytes(), line.tobytes())

    def test_resume_undo_redraw_and_hide(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "动作.jsonl"
            book = PenLog(path, (120, 80), scale=2)
            book.layer("草稿", "P", w=4)
            book.stroke("10 15 L110 15|10 40 L110 40")
            book.pause(600)
            before = path.read_bytes()
            book = PenLog(path)
            book.undo()
            book.layer("墨", "G", w=6)
            book.stroke("10 60 L110 60")
            book.visible("草稿", False)
            self.assertTrue(path.read_bytes().startswith(before))
            self.assertEqual([json.loads(line)["op"] for line in
                              path.read_text(encoding="utf-8").splitlines()],
                             ["canvas", "layer", "stroke", "stroke", "pause",
                              "undo", "layer", "stroke", "visible"])
            score, final = replay(path, path.with_suffix(".gif"), width=120)
            self.assertEqual(score, book.scene)
            self.assertEqual(len(score["layers"][0]["strokes"]), 1)
            self.assertIsNone(ImageChops.difference(book.drawing(), final).getbbox())
            with Image.open(path.with_suffix(".gif")) as gif:
                self.assertEqual(gif.size, (120, 80))
                states = []
                for i in range(gif.n_frames):
                    gif.seek(i)
                    # The middle line must appear, vanish, and stay absent.
                    states.append(tuple(gif.convert("L").crop((25, y-5, 95, y+5))
                                        .getextrema()[0] < 235 for y in (15, 40, 60)))
                self.assertEqual(states[0], (False, False, False))
                trial = states.index((True, True, False))
                self.assertIn((True, False, False), states[trial+1:])
                self.assertEqual(states[-1], (False, False, True))

    def test_rejected_operations_are_not_appended(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "actions.jsonl"
            book = PenLog(path, (150, 80))
            book.layer("test", "G")
            start = path.read_bytes()
            with self.assertRaises(FileExistsError):
                PenLog(path, (10, 10))
            with self.assertRaises(ValueError):
                book.undo()
            with self.assertRaises(ValueError):
                book.stroke("bad path")
            with self.assertRaises(ValueError):
                book.visible("unknown", True)
            self.assertEqual(path.read_bytes(), start)

    def test_example_log_rebuilds_score(self):
        examples = Path(__file__).resolve().parents[1] / "examples"
        for name in ("pounce", "palm", "fist", "writing", "sprint", "spike", "pause"):
            with self.subTest(example=name):
                folder = examples / name
                self.assertEqual(read_log(folder / "actions.jsonl"),
                                 json.loads((folder / "score.json").read_text(encoding="utf-8")))

    def test_preview_is_non_destructive(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "actions.jsonl"
            book = PenLog(path, (120, 90), scale=2)
            book.layer("结构", "P", w=4)
            book.stroke("15 18 L95 30")
            draft = book.drawing()
            self.assertEqual(len(set(channel.tobytes() for channel in draft.split())), 1)
            book.layer("轮廓", "G", w=3)
            book.stroke("25 55 Q43 32 97 72")
            book.visible("结构", False)
            raw = path.read_bytes()
            self.assertIsNone(ImageChops.difference(draft, book.preview(only="结构")).getbbox())
            final = book.drawing()
            expected = ImageOps.mirror(final.crop((20, 40, 180, 160)))
            tile = book.preview(box=(10, 20, 90, 80), mirror=True)
            self.assertIsNone(ImageChops.difference(expected, tile).getbbox())
            self.assertEqual(book.preview(hide="结构", limit=80).size, (80, 60))
            for kwargs in (dict(only="不存在"), dict(hide="轮廓"), dict(box=(-1, 0, 25, 30))):
                with self.assertRaises(ValueError):
                    book.preview(**kwargs)
            self.assertEqual(raw, path.read_bytes())
            self.assertEqual(read_log(path), book.scene)

    def test_revise_previous_and_current_layers(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "actions.jsonl"
            book = PenLog(path, (130, 110), scale=2)
            book.layer("形", "G", w=4, rough=5)
            book.stroke("10 10 L120 10|10 30 L120 30|10 50 L120 50")
            before = book.drawing()
            book.layer("线", "M", w=3)
            book.stroke("10 90 L120 90")
            prefix = path.read_bytes()
            book.erase("形", 0)
            book.replace("形", 1, "10 28 L120 23")
            after = book.drawing()
            self.assertIsNone(ImageChops.difference(before, after).crop((0, 80, 260, 120)).getbbox())
            self.assertIsNone(ImageChops.invert(after.crop((0, 0, 260, 35))).getbbox())
            book = PenLog(path)
            book.stroke("10 83 L120 83")
            book.replace("线", 0, "12 88 L110 85")
            book.erase("线", 1)
            book.replace("线", 1, "12 70 L110 70")
            book.stroke("15 95 L100 95")
            book.undo()
            book.replace("形", 0, "16 15 L108 15")
            self.assertTrue(path.read_bytes().startswith(prefix))
            score, image = replay(path, path.with_suffix(".gif"), width=130)
            self.assertEqual(score, book.scene)
            self.assertIsNone(ImageChops.difference(image, book.drawing()).getbbox())
            raw = path.read_bytes()
            with self.assertRaises(ValueError):
                book.erase("形", -1)
            with self.assertRaises(ValueError):
                book.replace("线", 0, "10 55 L120 55|10 40 L120 40")
            self.assertEqual(raw, path.read_bytes())
