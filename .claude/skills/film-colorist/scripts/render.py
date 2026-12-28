"""Grade a whole video, shot by shot, and export the finished file. No editing app needed.

    python render.py plan video.mp4 --look film-print --out grade.json
    python render.py sheet grade.json --out sheet.png
    python render.py export grade.json --out graded.mp4

plan    finds the cuts and writes one entry per shot. Edit that file to grade each shot.
sheet   shows every shot before and after, numbered, with windows outlined. Look at it, adjust, repeat.
export  renders the video with its sound. .mp4 is H.264 for sharing, .mov is a ProRes 422 HQ master.

grade.json:
    "input"   how the video was recorded (lut.py --list)
    "look"    a look name or null; "recipe" adjusts it for the whole video
    "shots"   [{"start": 0, "end": 96, "recipe": {...}, "windows": [...]}]  frame numbers, end not included
    a window  {"box": [x, y, w, h], "soft": 0.5, "invert": false, "recipe": {"exposure": 0.3}}
              an oval, as fractions of the frame. invert treats everything outside it.
    "finish"  {"denoise": 0-10, "halation": 0-1, "grain": 0-10}
exposure, temp and tint add up from video to shot to window. Every other key replaces the one above.
"""
import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import color
from lut import LOOKS, render, write_cube
from scopes import detect_input, load_frame, probe, to_rgb

FINISH = {"denoise": 0, "halation": 0, "grain": 0}


def combine(*recipes):
    out = {}
    for recipe in recipes:
        for key, value in (recipe or {}).items():
            out[key] = out.get(key, 0) + value if key in ("exposure", "temp", "tint") else value
    return out


def find_cuts(frames, min_length=8):
    """First frame of every shot, from small grey frames. Compares each jump with its neighbours."""
    f = frames.reshape(len(frames), -1).astype(float)
    contrast = np.maximum((f[1:].std(1) + f[:-1].std(1)) / 2, 2)
    jump = np.abs(np.diff(f, axis=0)).mean(1) / contrast  # log footage is flat, so judge against its own contrast
    cuts = [0]
    for i, j in enumerate(jump):
        near = np.delete(jump[max(0, i - 6):i + 7], min(i, 6))
        if j > 0.35 and j > 3 * (np.median(near) if len(near) else 0) and i + 1 - cuts[-1] >= min_length:
            cuts.append(i + 1)
    return cuts


def plan(video, source, look):
    info = probe(video)
    run = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-map", "0:v:0", "-fps_mode", "passthrough", "-vf",
                          "scale=64:36:flags=area", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
    frames = np.frombuffer(run.stdout, "u1").reshape(-1, 36, 64)
    if not len(frames):
        raise SystemExit(f"could not decode {video}\n{run.stderr.decode(errors='replace').strip()}")
    cuts = [*find_cuts(frames), len(frames)]
    return {"video": str(Path(video).resolve()), "input": source or detect_input(info), "look": look, "recipe": {},
            "shots": [{"start": a, "end": b, "recipe": {}, "windows": []} for a, b in zip(cuts, cuts[1:])],
            "finish": dict(FINISH)}


def load(path):
    g = json.loads(Path(path).read_text(encoding="utf-8"))
    try:
        if g["input"] not in color.INPUTS:
            raise ValueError(f"unknown input {g['input']!r}")
        if g.get("look") and g["look"] not in LOOKS:
            raise ValueError(f"unknown look {g['look']!r}; choose from {list(LOOKS)}")
        g["finish"] = {**FINISH, **g.get("finish", {})}
        if set(g["finish"]) != set(FINISH):
            raise ValueError(f"finish takes only {list(FINISH)}")
        end = 0
        for i, shot in enumerate(g["shots"], 1):
            if shot["start"] != end or shot["end"] <= shot["start"]:
                raise ValueError(f"shot {i} must start at frame {end} and end after it starts")
            end = shot["end"]
            shot["full"] = combine(LOOKS.get(g.get("look")), g.get("recipe"), shot.get("recipe"))
            color.check_recipe(shot["full"])
            shot.setdefault("windows", [])
            for w in shot["windows"]:
                if len(w["box"]) != 4 or min(w["box"][2:]) <= 0:
                    raise ValueError(f"shot {i}: a window box is [x, y, width, height]")
                w["full"] = combine(shot["full"], w["recipe"])
                color.check_recipe(w["full"])
    except KeyError as e:
        raise SystemExit(f"{path}: missing {e}")
    except ValueError as e:
        raise SystemExit(f"{path}: {e}")
    probe(g["video"])
    return g


def window_mask(window, width, height):
    x, y, w, h = window["box"]
    px, py = (np.arange(width) + 0.5) / width, (np.arange(height) + 0.5) / height
    r = np.hypot((px[None] - x - w / 2) / (w / 2), (py[:, None] - y - h / 2) / (h / 2))
    soft = max(window.get("soft", 0.5), 0.01)
    t = np.clip((1 + soft - r) / (2 * soft), 0, 1)
    m = t * t * (3 - 2 * t)
    return 1 - m if window.get("invert") else m


def grade_frame(frame, source, shot):
    out = render(frame, source, shot["full"])
    for w in shot["windows"]:
        m = window_mask(w, frame.shape[1], frame.shape[0])[..., None]
        out = out * (1 - m) + render(frame, source, w["full"]) * m
    return out


def frame_images(video, numbers, info, width):
    """Exact frames by number, in one pass."""
    pick = "+".join(f"eq(n,{n})" for n in numbers)
    with tempfile.TemporaryDirectory() as d:
        run = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-map", "0:v:0", "-fps_mode", "passthrough", "-vf",
                              f"select='{pick}',scale='min({width},iw)':-1:flags=area{to_rgb(info)}", "-pix_fmt", "rgb48be",
                              f"{d}/%05d.png"], capture_output=True, text=True)
        files = sorted(Path(d).glob("*.png"))
        if len(files) != len(numbers):
            raise SystemExit(f"could not read every shot; do the frame numbers fit this video?\n{run.stderr.strip()}")
        return [load_frame(f) for f in files]


def sheet(g, out, only=None):
    shots = [(i, s) for i, s in enumerate(g["shots"], 1) if not only or i in only]
    if not shots:
        raise SystemExit("no such shot")
    wide = 640 if len(shots) <= 6 else 320
    frames = frame_images(g["video"], [(s["start"] + s["end"]) // 2 for _, s in shots], probe(g["video"]), wide)
    h, w = frames[0].shape[:2]
    columns = max(1, 1280 // (2 * w))
    rows = -(-len(shots) // columns)
    page = Image.new("RGB", (columns * (2 * w + 8), rows * (h + 22)), (24, 24, 24))
    d = ImageDraw.Draw(page)
    for k, ((i, shot), frame) in enumerate(zip(shots, frames)):
        x, y = (k % columns) * (2 * w + 8), k // columns * (h + 22)
        pair = np.concatenate([render(frame, g["input"], {}), grade_frame(frame, g["input"], shot)], 1)
        tile = Image.fromarray((np.clip(pair, 0, 1) * 255 + 0.5).astype("uint8"))
        left = tile.crop((0, 0, w, h))
        for win in shot["windows"]:
            bx, by, bw, bh = win["box"]
            ImageDraw.Draw(left).ellipse([bx * w, by * h, (bx + bw) * w, (by + bh) * h], outline=(255, 210, 90))
        tile.paste(left, (0, 0))
        page.paste(tile, (x, y + 20))
        d.text((x + 4, y + 4), f"shot {i}   frames {shot['start']}-{shot['end'] - 1}   ungraded | graded", fill="white")
    page.save(out)


def filter_graph(g, info, folder, width, height):
    """Write the LUTs, masks and grain plate, and return the FFmpeg graph with its extra image inputs."""
    images, chains = [], []

    def image(name, array):
        Image.fromarray((np.clip(array, 0, 1) * 65535 + 0.5).astype("uint16")).save(folder / name)
        images.append(name)
        return len(images)  # input 0 is the video

    denoise = g["finish"]["denoise"]
    head = f"hqdn3d={denoise * 0.4}:{denoise * 0.6}:{denoise * 0.6}:{denoise * 0.9}," if denoise else ""
    windows = [(s, w) for s in g["shots"] for w in s["windows"]]
    taps = "".join(f"[s{k}]" for k in range(len(windows)))
    chains.append(f"[0:v:0]{head}scale=iw:ih:flags=accurate_rnd+full_chroma_int{to_rgb(info)},format=gbrp16le"
                  + (f",split={len(windows) + 1}[b]{taps}" if windows else "[b]"))

    cubes, steps = {}, []

    def cube(recipe):
        key = json.dumps(recipe, sort_keys=True)
        if key not in cubes:
            cubes[key] = f"{len(cubes)}.cube"
            write_cube(folder / cubes[key], g["input"], recipe, "display")
        return cubes[key]

    # Shots with the same grade share one filter
    spans = {}
    for s in g["shots"]:
        spans.setdefault(cube(s["full"]), []).append(f"between(n,{s['start']},{s['end'] - 1})")
    for name, ranges in spans.items():
        when = f":enable='{'+'.join(ranges)}'" if len(spans) > 1 else ""
        steps.append(f"lut3d={name}:interp=tetrahedral{when}")
    chains.append(f"[b]{','.join(steps)}[v]")
    for k, (s, w) in enumerate(windows):
        when = f"enable='between(n,{s['start']},{s['end'] - 1})'"
        m = image(f"mask{k}.png", window_mask(w, width, height))
        chains.append(f"[s{k}]lut3d={cube(w['full'])}:interp=tetrahedral:{when}[w{k}]")
        chains.append(f"[{m}:v]format=gray16le,format=gbrp16le[m{k}]")
        chains.append(f"[v][w{k}][m{k}]maskedmerge={when}[v]")

    if g["finish"]["halation"]:
        a = g["finish"]["halation"]
        chains.append("[v]split[v][h]")
        chains.append(f"[h]lutrgb=r='clip((val/maxval-0.75)*4,0,1)*maxval':g='clip((val/maxval-0.75)*4,0,1)*maxval'"
                      f":b='clip((val/maxval-0.75)*4,0,1)*maxval',gblur=sigma={height / 90:.2f},"
                      f"colorchannelmixer=rr={a * 0.5}:gg={a * 0.14}:bb={a * 0.04}[h]")
        chains.append("[v][h]blend=all_mode=screen[v]")
    if g["finish"]["grain"]:
        # One plate, moved to a new place every frame
        plate = np.random.default_rng(7).normal(0, 1, (height + 256, width + 256))
        if height >= 1080:  # keep grain the same size relative to the picture
            step = height // 540
            kernel = np.ones(step) / step
            for axis in (0, 1):
                plate = np.apply_along_axis(np.convolve, axis, plate, kernel, "same")
            plate /= plate.std()
        m = image("grain.png", 0.5 + plate * g["finish"]["grain"] * 0.004)
        chains.append(f"[{m}:v]crop={width}:{height}:x='mod(n*89,256)':y='mod(n*151,256)',format=gray16le,format=gbrp16le[g]")
        chains.append("[v][g]blend=all_mode=grainmerge:shortest=1[v]")

    # Each step reads and writes [v]; FFmpeg needs a fresh name every time
    count = 0
    for i, chain in enumerate(chains):
        reads = chain.startswith("[v]")
        body = chain.replace("[v]", f"[v{count}]", 1) if reads else chain
        if "[v]" in body:
            count += 1
            body = body.replace("[v]", f"[v{count}]", 1)
        chains[i] = body
    return ";\n".join(chains), images, f"v{count}"


def export(g, out, frames=None, size=None):
    video, out = g["video"], Path(out).resolve()
    if out == Path(video).resolve():
        raise SystemExit("the output would overwrite the original video; choose another name")
    if out.suffix.lower() not in (".mp4", ".mov"):
        raise SystemExit("--out must end in .mp4 (H.264, for sharing) or .mov (ProRes master)")
    info = probe(video)
    height, width = load_frame(video, 100000).shape[:2]
    shrink = min(1, size / min(width, height)) if size else 1
    width, height = (round(v * shrink) // 2 * 2 for v in (width, height))  # encoders need even sizes
    if out.suffix.lower() == ".mov":
        codec, fmt = ["-c:v", "prores_ks", "-profile:v", "3", "-vendor", "apl0", "-c:a", "pcm_s24le"], "yuv422p10le"
    else:
        codec, fmt = ["-c:v", "libx264", "-crf", "16", "-preset", "medium", "-c:a", "aac", "-b:a", "320k",
                      "-movflags", "+faststart"], "yuv420p"
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)
        graph, images, last = filter_graph(g, info, folder, width, height)
        fit = f"scale={width}:{height}:flags=lanczos" if shrink < 1 else f"crop={width}:{height}:0:0"
        graph = graph.replace("[0:v:0]", "[0:v:0]" + (fit + to_rgb(info) + "," if shrink < 1 else ""), 1)
        if shrink == 1:
            graph = graph.replace("format=gbrp16le", fit + ",format=gbrp16le", 1)
        graph += (f";\n[{last}]scale=iw:ih:flags=accurate_rnd+full_chroma_int:out_color_matrix=bt709:out_range=tv,"
                  f"format={fmt},setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv[out]")
        (folder / "graph.txt").write_text(graph, encoding="utf-8")
        # Masks hold on their one frame by themselves. Only the grain plate has to keep running
        inputs = [x for name in images
                  for x in (*(("-loop", "1", "-framerate", "60") if name == "grain.png" else ()), "-i", name)]
        done = folder / f"out{out.suffix.lower()}"
        run = subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", video, *inputs, "-/filter_complex", "graph.txt", "-map", "[out]",
             "-map", "0:a?", "-map_metadata", "0", "-fps_mode", "passthrough", *(["-frames:v", str(frames), "-shortest"] if frames else []), *codec,
             "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", str(done)],
            cwd=folder, capture_output=True, text=True)
        if run.returncode or not done.is_file():
            raise SystemExit(f"FFmpeg failed:\n{run.stderr.strip()[-2000:]}")
        shutil.move(done, out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("video")
    p.add_argument("--input", choices=color.INPUTS, help="default: HLG if tagged as HLG, otherwise Rec.709")
    p.add_argument("--look", choices=LOOKS)
    p.add_argument("--out", default="grade.json")
    p = sub.add_parser("sheet")
    p.add_argument("grade")
    p.add_argument("--shots", help="only these, such as 3,4,9")
    p.add_argument("--out", default="sheet.png")
    p = sub.add_parser("export")
    p.add_argument("grade")
    p.add_argument("--out", required=True)
    p.add_argument("--frames", type=int, help="only the first N frames, for a quick check")
    p.add_argument("--size", type=int, help="shorter side in pixels, such as 1080; never enlarges")
    p.add_argument("--force", action="store_true", help="replace an existing output file")
    a = ap.parse_args()
    if a.cmd != "sheet" and Path(a.out).exists() and not getattr(a, "force", False):
        raise SystemExit(f"{a.out} already exists; choose another name" + (" or pass --force" if a.cmd == "export" else ""))
    if a.cmd == "plan":
        g = plan(a.video, a.input, a.look)
        Path(a.out).write_text(json.dumps(g, indent=2), encoding="utf-8")
        print(f"{len(g['shots'])} shot(s), input {g['input']}, wrote {a.out}")
    elif a.cmd == "sheet":
        sheet(load(a.grade), a.out, {int(n) for n in a.shots.split(",")} if a.shots else None)
        print("wrote", a.out)
    else:
        export(load(a.grade), a.out, a.frames, a.size)
        print("wrote", a.out)
