"""Rebuild both the stroke replays and the checkpoint reviews in the README."""
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / ".agents/skills/manga-pen/scripts"))
from render import compile_score, run_layer
from pen_history import review


def replay(folder):
    score = json.loads((folder / "score.json").read_text(encoding="utf-8"))
    (w, h, scale), layers = compile_score(score)
    dims = (w, h, scale)
    size = (w * scale, h * scale)
    display = (984, 396)
    paper = Image.new("RGB", size, "white")
    ink = paper.copy()
    frames, delays = [], []

    # One shared palette keeps the paper and thin lines stable across frames.
    palette = Image.new("P", (1, 1))
    colors = [(round(i * 255 / 191),) * 3 for i in range(192)]
    colors += [tuple(round(255 - v * i / 64) for v in (172, 132, 113))
               for i in range(1, 65)]
    palette.putpalette([v for color in colors for v in color])

    def record(canvas, ms=50):
        small = canvas.resize(display, Image.Resampling.LANCZOS)
        frames.append(small.quantize(palette=palette, dither=Image.Dither.NONE))
        delays.append(ms)

    # Use the renderer's native event timeline inside each layer. Compress dense
    # hatching and large ink fills more than short contour or pencil passes.
    for pencil, budget in ((True, 55), (False, 190)):
        group = [(layer, strokes) for layer, strokes in layers
                 if (layer["pen"] == "P") == pencil]
        weights = [math.sqrt(sum(ev[1:, 5].sum() + .055 for ev, _ in strokes))
                   for _, strokes in group]
        for (layer, strokes), weight in zip(group, weights):
            if layer["visible"] == pencil:
                raise ValueError("Expected hidden construction lines and visible ink")
            ticks = max(3, round(budget * weight / sum(weights)))

            def emit(mask, head, progress):
                frame = paper.copy()
                frame.paste(layer["color"], (0, 0, *size), mask)
                record(frame)

            mask = run_layer(dims, layer, strokes, ticks, emit)
            paper.paste(layer["color"], (0, 0, *size), mask)
            if not pencil:
                ink.paste(layer["color"], (0, 0, *size), mask)
        if pencil:
            delays[-1] += 450
            for i in range(1, 7):
                draft = Image.blend(paper, ink, i * .11)
                record(draft)
            paper = draft

    with Image.open(folder / "drawing.png") as original:
        if ImageChops.difference(ink, original.convert("RGB")).getbbox():
            raise ValueError(f"{folder.name}: replay differs from drawing.png")
    for i in range(1, 6):
        record(Image.blend(paper, ink, i / 6))
    record(ink, 2600)
    target = folder / "process.gif"
    frames[0].save(target, save_all=True, append_images=frames[1:], loop=0,
                   duration=delays, disposal=1, palette=palette.getpalette(), optimize=True)
    with Image.open(target) as gif:
        gif.seek(gif.n_frames - 1)
        if ImageChops.difference(gif.convert("RGB"), frames[-1].convert("RGB")).getbbox():
            raise ValueError(f"{target}: incorrect final frame")
        print(f"{target}: {gif.n_frames} frames, {sum(delays)/1000:.2f}s, "
              f"{target.stat().st_size / 1024:.0f} KiB")


if __name__ == "__main__":
    for example in ("gaze", "wire"):
        folder = HERE / example
        replay(folder)
        review(folder / "history", folder / "changes.gif", folder / "drawing.png")
