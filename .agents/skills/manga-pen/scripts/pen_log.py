"""Record drawing operations as they happen. Replay on a plain, fixed canvas."""
import argparse
import json
from pathlib import Path
from shutil import copyfile

from PIL import Image, ImageChops, ImageOps

from pen_core import Page, PENS
from render import PENCIL, compile_score, compile_stroke, composite, layer_streams, mask, run_layer


def has_ink(layer):
    return any(not row.get("erased") for row in layer["strokes"])


def apply(scene, action):
    """Validate one operation before appending it. A stroke always has one pen-down."""
    op = action["op"]
    layers = scene["layers"]
    if op == "layer":
        layer = action["layer"]
        if layer["pen"] not in PENS or any(l["name"] == layer["name"] for l in layers):
            raise ValueError("Use a known pen and a new layer name")
        if layers and not has_ink(layers[-1]):
            raise ValueError("Finish the current layer first")
        layers.append(dict(layer, strokes=[]))
    elif op == "stroke":
        strokes = layers[-1]["strokes"]
        row = action["stroke"]
        if "erased" in row:
            raise ValueError("Use erase() to remove a stroke")
        stream = compile_stroke(scene, len(layers)-1, layers[-1], len(strokes), row)
        strokes.append(row)
        return stream
    elif op in ("replace", "erase"):
        j = next((i for i, l in enumerate(layers) if l["name"] == action["name"]), None)
        index = action["index"]
        if j is None or type(index) is not int or not 0 <= index < len(layers[j]["strokes"]):
            raise ValueError("Expected a layer name and a zero-based stroke index")
        rows = layers[j]["strokes"]
        if op == "erase":
            if rows[index].get("erased") or sum(not r.get("erased") for r in rows) <= 1:
                raise ValueError("Erase a live stroke or hide a layer with only one stroke")
            rows[index] = {"erased": True}
        else:
            row = rows[index] | action["stroke"]
            row.pop("erased", None)
            if isinstance(row["d"], str) and "|" in row["d"]:
                raise ValueError("Replace one stroke at a time")
            compile_stroke(scene, j, layers[j], index, row)
            rows[index] = row
        return j
    elif op == "undo":
        if not layers or not has_ink(layers[-1]):
            raise ValueError("No stroke to undo in the current layer")
        rows = layers[-1]["strokes"]
        while rows[-1].get("erased"):
            rows.pop()
        rows.pop()
    elif op == "visible":
        layer = next((l for l in layers if l["name"] == action["name"]), None)
        if layer is None or type(action["value"]) is not bool:
            raise ValueError("Expected a layer name and a boolean")
        layer["visible"] = action["value"]
    elif op == "pause":
        if type(action["ms"]) is not int or not 10 <= action["ms"] <= 60000:
            raise ValueError("Pause must be 10–60000 ms")
    else:
        raise ValueError(f"Unknown action {op}")


def read_log(path, emit=None):
    with Path(path).open(encoding="utf-8-sig") as src:
        start = json.loads(next(src))
        if start.pop("op") != "canvas":
            raise ValueError("Expected a canvas")
        scene = dict(start, layers=[])
        if len(scene["size"]) != 2 or not all(type(n) is int and n > 0
                                               for n in (*scene["size"], scene["scale"])):
            raise ValueError("Invalid canvas dimensions")
        for number, line in enumerate(src, 2):
            try:
                action = json.loads(line)
                stream = apply(scene, action)
            except (ValueError, TypeError, IndexError, KeyError) as exc:
                raise ValueError(f"{path}, line {number}: {exc}") from exc
            if emit:
                emit(scene, action, stream)
    return scene


class PenLog:
    def __init__(self, path, size=None, scale=3, seed=73):
        self.path = Path(path)
        if size is not None:
            self.path.parent.mkdir(exist_ok=True, parents=True)
            with self.path.open("x", encoding="utf-8") as out:
                print(json.dumps(dict(op="canvas", size=size, scale=scale, seed=seed)), file=out)
        self.scene = read_log(path)

    def _add(self, op, **data):
        action = dict(op=op, **data)
        line = json.dumps(action, ensure_ascii=False, separators=(",", ":"))
        apply(self.scene, action)
        with self.path.open("a", encoding="utf-8") as out:
            print(line, file=out)

    def layer(self, name, pen, **settings):
        self._add("layer", layer=dict(name=name, pen=pen, visible=True,
                                      color=PENCIL if pen == "P" else "black") | settings)

    def stroke(self, d, **settings):
        for path in d.split("|") if isinstance(d, str) else [d]:
            self._add("stroke", stroke=dict(d=path, **settings))

    def undo(self):
        self._add("undo")

    def replace(self, name, index, d, **settings):
        self._add("replace", name=name, index=index, stroke=dict(d=d, **settings))

    def erase(self, name, index):
        self._add("erase", name=name, index=index)

    def visible(self, name, value):
        self._add("visible", name=name, value=value)

    def pause(self, ms):
        self._add("pause", ms=ms)

    def drawing(self):
        return draw(self.scene)

    def save_shape(self, directory, *, guides, lines):
        """Save matching line and construction views plus a resumable copy of the log."""
        target = Path(directory)
        if target.exists():
            raise FileExistsError(target)
        guides = {guides} if isinstance(guides, str) else set(guides)
        lines = {lines} if isinstance(lines, str) else set(lines)
        if not guides or not lines or guides & lines:
            raise ValueError("Select separate, nonempty guide and line layers")
        selected = guides | lines
        for layer in self.scene["layers"]:
            if layer["name"] in selected and not has_ink(layer):
                raise ValueError(f"Empty layer: {layer['name']}")
        limit = max(self.scene["size"]) * self.scene["scale"]
        overlay = self.preview(only=selected, limit=limit)
        line = self.preview(only=lines, limit=limit)
        target.mkdir(parents=True)
        copyfile(self.path, target / "actions.jsonl")
        line.save(target / "line.png")
        overlay.save(target / "structure.png")

    def preview(self, *, only=None, hide=(), mirror=False, box=None, limit=800):
        """Inspect a temporary layer selection without writing operations to the log."""
        layers = self.scene["layers"]
        names = {l["name"] for l in layers}
        def selected(value):
            result = {value} if isinstance(value, str) else set(value)
            if result - names:
                raise ValueError(f"Unknown layers: {result - names}")
            return result
        shown = selected(only) if only is not None else {l["name"] for l in layers if l["visible"]}
        shown -= selected(hide)
        if not shown or type(limit) is not int or limit <= 0:
            raise ValueError("Select at least one layer and a positive preview limit")
        # Preserve layer indices, even for hidden guides, to retain original stroke seeds.
        w, h = self.scene["size"]
        z = self.scene["scale"]
        canvas = Image.new("RGB", (w*z, h*z), "white")
        for j, layer in enumerate(layers):
            if layer["name"] in shown:
                streams = layer_streams(self.scene, j, layer)
                alpha = run_layer((w, h, z), layer, streams)
                canvas.paste(layer["color"], (0, 0, *canvas.size), alpha)
        if box is not None:
            x, y, right, bottom = box
            if not (0 <= x < right <= w and 0 <= y < bottom <= h):
                raise ValueError("Use a box within the logical canvas")
            canvas = canvas.crop(tuple(round(v*z) for v in box))
        canvas.thumbnail((limit, limit), Image.Resampling.LANCZOS)
        return ImageOps.mirror(canvas) if mirror else canvas


def draw(scene):
    dims, layers = compile_score(scene)
    masks = [run_layer(dims, layer, streams) for layer, streams in layers]
    return composite(layers, masks, masks[0].size)


def replay(path, target, width=858):
    """Keep one native brush surface live. Undo rebuilds only the active layer."""
    frames, times, masks, streams = [], [], [], []
    page = base = last = None
    palette = Image.new("P", (1, 1))
    colors = [(round(i * 255 / 191),) * 3 for i in range(192)]
    colors += [tuple(round(255 - v*i/64) for v in (172, 132, 113)) for i in range(1, 65)]
    palette.putpalette([v for color in colors for v in color])
    custom = False

    def capture(canvas, ms):
        nonlocal last
        last = canvas
        small = canvas.resize((width, max(1, round(canvas.height*width/canvas.width))),
                              Image.Resampling.LANCZOS)
        frame = small.quantize() if custom else small.quantize(palette=palette, dither=Image.Dither.NONE)
        frames.append(frame)
        times.append(ms)

    def emit(scene, action, stream):
        nonlocal page, base, custom
        layers = scene["layers"]
        dims = (*scene["size"], scene["scale"])
        size = (dims[0]*dims[2], dims[1]*dims[2])
        op = action["op"]
        if not frames:
            capture(Image.new("RGB", size, "white"), 220)
        if op == "pause":
            times[-1] += action["ms"]
            return
        layer = layers[-1]
        if op in ("replace", "erase") and stream != len(layers)-1:
            layer = layers[stream]
            masks[stream] = run_layer(dims, layer, layer_streams(scene, stream, layer))
            base = composite([(l, None) for l in layers[:-1]], masks[:-1], size)
            layer = layers[-1]
        elif op in ("layer", "undo", "replace", "erase"):
            if page is not None:
                page.close()
                page = None
            page = Page(*dims, layer["pen"])
            if op == "layer":
                custom |= layer["color"] not in ("black", "white", PENCIL, "#537b8e")
                streams.clear()
                masks.append(None)
                base = last
                return
            if op == "undo":
                streams.pop()
            else:
                streams[:] = layer_streams(scene, len(layers)-1, layer)
            for events, diameter in streams:
                page.segment(events, diameter, True)
        if op == "visible":
            base = composite([(l, None) for l in layers[:-1]], masks[:-1], size)

        def show(ms):
            masks[-1] = mask(page, layer)
            canvas = base.copy()
            if layer["visible"]:
                canvas.paste(layer["color"], (0, 0, *size), masks[-1])
            capture(canvas, ms)

        if op == "stroke":
            streams.append(stream)
            events, diameter = stream
            ticks = max(1, min(len(events), round(events[1:, 5].sum() / .11)))
            for i in range(ticks):
                start, stop = i*len(events)//ticks, (i+1)*len(events)//ticks
                page.segment(events[start:stop], diameter, i == 0)
                show(40)
        else:
            show(240 if op in ("undo", "replace", "erase") else 160)

    try:
        scene = read_log(path, emit)
    finally:
        if page is not None:
            page.close()
    final = draw(scene)
    if ImageChops.difference(last, final).getbbox():
        raise ValueError("Action replay differs from the rendered score")
    times[-1] += 2400
    frames[0].save(target, format="GIF", save_all=True, append_images=frames[1:],
                   duration=times, disposal=1, loop=0, optimize=False,
                   palette=None if custom else palette.getpalette())
    with Image.open(target) as gif:
        gif.seek(gif.n_frames - 1)
        if ImageChops.difference(gif.convert("RGB"), frames[-1].convert("RGB")).getbbox():
            raise ValueError("GIF final frame mismatch")
        print(f"{target}: {gif.n_frames} frames, {sum(times)/1000:.2f}s")
    return scene, final


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("output", type=Path, help="New or empty output directory")
    args = parser.parse_args()
    out = args.output
    if out.exists() and any(out.iterdir()):
        parser.error("Use a new or empty output directory")
    out.mkdir(exist_ok=True, parents=True)
    score, image = replay(args.log, out / "process.gif")
    image.save(out / "drawing.png", dpi=(300, 300))
    (out / "score.json").write_text(json.dumps(score, ensure_ascii=False, indent=2)+"\n",
                                    encoding="utf-8")
