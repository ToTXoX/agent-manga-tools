"""Append renderable score snapshots and review real changes between renders."""
import argparse
import json
from pathlib import Path
import warnings

from PIL import Image, ImageChops, ImageDraw, ImageOps

from pen_runtime import replay_font


def snapshots(folder):
    paths = sorted(folder.glob("[0-9][0-9][0-9][0-9][0-9][0-9].json"))
    for index, path in enumerate(paths, 1):
        if int(path.stem) != index:
            raise ValueError(f"Missing checkpoint {index:06d} in {folder}")
    return paths


def read(path):
    scene = json.loads(path.read_text(encoding="utf-8-sig"))
    meta = scene.pop("_history")
    return scene, meta


def validate_box(scene, box):
    if box is not None:
        l, t, r, b = box
        w, h = scene["size"]
        if not (0 <= l < r <= w and 0 <= t < b <= h):
            raise ValueError("Focus must be inside the logical canvas: left top right bottom")


def geometry(scene):
    return (*scene["size"], scene.get("scale", 3))


def check_revision(folder, scene, focus):
    validate_box(scene, focus)
    paths = snapshots(folder)
    if paths:
        previous, _ = read(paths[-1])
        if geometry(previous) != geometry(scene):
            raise ValueError("Canvas size or scale changed. Use a separate history.")
        if previous == {k: v for k, v in scene.items() if k != "_history"}:
            return paths[-1], True
    return folder / f"{len(paths) + 1:06d}.json", False


def record(folder, scene, note="", focus=None):
    """Save only after rendering succeeds. Restoring an old score appends a new state."""
    path, duplicate = check_revision(folder, scene, focus)
    if not duplicate:
        data = dict(scene, _history={"note": note, "focus": focus})
        payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        folder.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as out:
            out.write(payload + "\n")
    return path


def render_state(scene):
    from render import compile_score, composite, run_layer
    dims, layers = compile_score(scene)
    masks = [run_layer(dims, layer, streams) for layer, streams in layers]
    return composite(layers, masks, masks[0].size)


WIDTH, HEIGHT = 984, 456
INK, TEAL, RUST = "#192e38", "#007b77", "#c54421"


def header(title, note):
    frame = Image.new("RGB", (WIDTH, HEIGHT), "white")
    draw = ImageDraw.Draw(frame)
    draw.rectangle((0, 0, WIDTH, 55), fill=INK)
    draw.text((20, 27), title, font=replay_font(22, True), anchor="lm", fill="white")
    font = replay_font(20)
    note = " ".join(note.split())[:256]
    while len(note) > 1 and font.getlength(note) > 645:
        note = note[:-2] + "…"
    draw.text((WIDTH - 20, 27), note, font=font, fill="white", anchor="rm")
    return frame


def fit(frame, image, rect):
    x, y, w, h = rect
    tile = ImageOps.contain(image, (w, h), method=Image.Resampling.LANCZOS)
    left, top = x + (w - tile.width) // 2, y + (h - tile.height) // 2
    frame.paste(tile, (left, top))
    return left, top, tile.width / image.width, tile.height / image.height


def comparison_box(before, after, focus, scale):
    delta = ImageChops.difference(before, after)
    if focus is not None:
        box = tuple(v * scale for v in focus)
        return box if delta.crop(box).getbbox() else None
    box = delta.getbbox()
    if not box:
        return None
    l, t, r, b = box
    w, h = before.size
    if (r - l) * (b - t) > w * h * .5:
        return None
    pad = max(8 * scale, round(max(r - l, b - t) * .12))
    return max(0, l - pad), max(0, t - pad), min(w, r + pad), min(h, b + pad)


def comparison(before, after, box, index, note, mark):
    frame = header(f"局部对照    {index-1:02d} → {index:02d}", note)
    draw = ImageDraw.Draw(frame)
    draw.line((492, 74, 492, 436), fill="#d8e1e3", width=2)
    crops = before.crop(box), after.crop(box)
    for i, (label, color) in enumerate([("修改前", RUST), ("修改后", TEAL)]):
        tile = crops[i].copy()
        if mark:
            # Tint just the pixels that lost or gained ink, never simulate an eraser.
            change = ImageChops.subtract(crops[1-i].convert("L"), tile.convert("L"))
            tile.paste(color, (0, 0, *tile.size), change)
            label += "   ·   " + ("橙色标出减去的墨迹" if i == 0 else "青色标出新增的墨迹")
        draw.text((246 + i * 492, 88), label, fill=color,
                  anchor="mm", font=replay_font(21, True))
        fit(frame, tile, (i * 492 + 12, 114, 468, 328))
    return frame


def review(folder, target, expected=None):
    paths = snapshots(folder)
    if len(paths) < 2:
        raise ValueError("Review requires at least two distinct saved revisions")
    if target.suffix.lower() != ".gif":
        raise ValueError("Use a .gif output path")
    frames, delays = [], []

    def add(frame, ms):
        frames.append(frame.quantize(colors=256, method=Image.Quantize.MEDIANCUT))
        delays.append(ms)

    previous = None
    for index, path in enumerate(paths, 1):
        scene, meta = read(path)
        focus, note = meta["focus"], meta["note"]
        validate_box(scene, focus)
        if index == 1:
            dims = geometry(scene)
        elif geometry(scene) != dims:
            raise ValueError(f"Canvas size or scale differs in {path}")
        canvas = render_state(scene)
        if previous is not None:
            box = comparison_box(previous, canvas, focus, dims[2])
            if focus and not box:
                warnings.warn(f"No visible change in selected area of {path}, using auto focus")
                box = comparison_box(previous, canvas, None, dims[2])
            if box:
                guide = header(f"修改位置    {index-1:02d} → {index:02d}", note)
                x, y, sx, sy = fit(guide, previous, (0, 56, WIDTH, HEIGHT - 56))
                l, t, r, b = box
                ImageDraw.Draw(guide).rectangle((x+l*sx, y+t*sy, x+r*sx, y+b*sy),
                                                outline=RUST, width=3)
                add(guide, 1050)
                add(comparison(previous, canvas, box, index, note, True), 2400)
                add(comparison(previous, canvas, box, index, note, False), 2200)
        frame = header(f"画稿    {index:02d} / {len(paths):02d}", note)
        fit(frame, canvas, (0, 56, WIDTH, HEIGHT - 56))
        add(frame, 2400 if index == len(paths) else 1050)
        previous = canvas

    if expected:
        with Image.open(expected) as original:
            if original.size != canvas.size or ImageChops.difference(
                    original.convert("RGB"), canvas).getbbox():
                raise ValueError(f"Last checkpoint differs from {expected}")
    target.parent.mkdir(exist_ok=True, parents=True)
    frames[0].save(target, save_all=True, append_images=frames[1:], loop=0,
                   duration=delays, disposal=1, optimize=False)
    with Image.open(target) as gif:
        for i, frame in enumerate(frames):
            gif.seek(i)
            if ImageChops.difference(gif.convert("RGB"), frame.convert("RGB")).getbbox():
                raise ValueError(f"GIF frame {i} differs after encoding")
    print(f"{target}: {len(paths)} revisions, {len(frames)} frames, {sum(delays)/1000:.2f}s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("history", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--expected", type=Path, help="Check final render against this PNG")
    args = parser.parse_args()
    review(args.history, args.output, args.expected)
