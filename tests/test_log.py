"""The action log retains discarded lines as well as the final strokes."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image, ImageChops

SCRIPTS = Path(__file__).resolve().parents[1] / ".agents/skills/manga-pen/scripts"
sys.path.insert(0, str(SCRIPTS))
from pen_log import PenLog, read_log, replay


class ActionLog(unittest.TestCase):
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
        for name in ("pounce", "palm", "fist", "writing", "sprint", "spike"):
            with self.subTest(example=name):
                folder = examples / name
                self.assertEqual(read_log(folder / "actions.jsonl"),
                                 json.loads((folder / "score.json").read_text(encoding="utf-8")))
