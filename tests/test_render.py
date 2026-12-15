"""End-to-end checks against the installed native engine, fonts and encoder."""
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

import imageio_ffmpeg
from PIL import Image, ImageChops

SKILL = Path(__file__).resolve().parents[1] / ".agents/skills/manga-pen"
sys.path.insert(0, str(SKILL / "scripts"))


class NativeRender(unittest.TestCase):
    def test_brushes(self):
        import pen_core as pc
        import fineliner
        for pen in (*pc.PENS, "even", "soft", "accent"):
            with self.subTest(pen=pen):
                pg = pc.Page(125, 85, 1, pen if pen in pc.PENS else "G")
                try:
                    if pen not in pc.PENS:
                        fineliner.select(pg, pen)
                    events = pc.make_events([[8, 12], [112, 74]], 5, "arc", None, 0, 1, 11)
                    pg.segment(events, 5, True)
                    self.assertLess(pg.image().min(), 255)
                finally:
                    pg.close()

    def test_documented_score_and_replay(self):
        doc = (SKILL / "references/engine.md").read_text(encoding="utf-8")
        score = json.loads(doc.split("~~~json", 1)[1].split("~~~", 1)[0])
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, out = root / "笔画.json", root / "out"
            source.write_text(json.dumps(score, ensure_ascii=False), encoding="utf-8")
            subprocess.run([sys.executable, "-B", str(SKILL / "scripts/render.py"),
                            str(source), str(out), "--events", "--video"], cwd=root,
                           check=True, timeout=180)
            with Image.open(out / "drawing.png") as png, ZipFile(out / "drawing.ora") as ora:
                self.assertEqual(png.size, tuple(v * score["scale"] for v in score["size"]))
                self.assertLess(png.convert("L").getextrema()[0], 255)
                merged = Image.open(io.BytesIO(ora.read("mergedimage.png")))
                self.assertIsNone(ImageChops.difference(png, merged).getbbox())
            events = json.loads((out / "events.json").read_text(encoding="utf-8"))
            self.assertEqual(len(events), len(score["layers"]))
            frames = imageio_ffmpeg.read_frames(str(out / "replay.mp4"))
            try:
                meta = next(frames)
                self.assertEqual(meta["size"], (1920, 1080))
                self.assertEqual(meta["fps"], 30)
                self.assertEqual(sum(1 for _ in frames), 396)
            finally:
                frames.close()
