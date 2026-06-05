#!/usr/bin/env python3
"""v1 update: iPad-native 810x1080 canvas, discrete Figma sizes (63/84/100),
narrow upward burst (no L/R split)."""

import base64
import json
import math
import random
import struct
from pathlib import Path

# Paths are relative to the repo root so the script runs anywhere after `git clone`.
REPO_ROOT = Path(__file__).resolve().parents[1]
EMOJI_DIR = REPO_ROOT / "source" / "emojis"
LABEL_DIR = REPO_ROOT / "source" / "labels"
OUT_DIR = REPO_ROOT / "lottie"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Filename map: source emoji stem -> output Lottie filename.
# Override here if you want different output names.
OUT_NAMES = {
    "image_3010": "cute.json",
    "image_3011": "love-this.json",
    "image_3012": "looking-nice.json",
    "image_3013": "smooth.json",
    "image_3014": "main-character-energy.json",
    "image_3015": "obsessed.json",
    "image_3016": "total-slayy.json",
    "image_3019": "omg-cute.json",
    "image_3020": "mmm-not-bad.json",
}

# emoji-stem → label text (from Figma "Emojis +tags" frame)
LABELS = {
    "image_3010": "Cute!",
    "image_3011": "Love this!",
    "image_3012": "Looking nice!",
    "image_3013": "Smooth!",
    "image_3014": "Main character energy",
    "image_3015": "Obsessed",
    "image_3016": "Total slayy",
    "image_3019": "OMG cute",
    "image_3020": "Mmm, not bad",
}

# Build labels only for these stems on this run (testing).
# Set to None to build labels for all stems.
LABEL_TEST_STEMS = None

# Label animation parameters — pace matched to the emoji burst.
# Emojis travel ~1020px (origin → top) over ~88% of their life ≈ 290 px/s.
# Label rises ~640px (off-canvas bottom → 50% center), so 640/290 ≈ 2.2s rise.
LABEL_RISE_END_FRAC = 0.50    # Y end position as fraction of canvas height (50%)
LABEL_RISE_DURATION_S = 2.20  # matched to emoji travel pace
LABEL_SPAWN_DELAY_S = 0.05    # spawn alongside first emojis
LABEL_FADE_OUT_DURATION_S = 0.5
LABEL_PNG_RENDER_SCALE = 2    # PNGs rendered at 2x; layer scaled to 50% in Lottie

# iPad render viewport — Lottie renders 1:1 inside this region.
CANVAS_W = 810
CANVAS_H = 1080
FPS = 60
DURATION_S = 4.5
TOTAL_FRAMES = int(FPS * DURATION_S)  # 270

# Discrete Figma size tiers (final/peak target). Bumped quantity so the wider
# spawn band reads as "filled" along the bottom.
SIZE_DISTRIBUTION = [
    (63,  20),   # small — back layer
    (84,  16),   # mid — main body
    (100, 12),   # large — foreground heroes
]
PARTICLES = sum(c for _, c in SIZE_DISTRIBUTION)  # 48

# Single origin point — all particles emerge from here (just above bottom edge,
# matching the position of the camera button in the reference video).
ORIGIN_X = CANVAS_W / 2
ORIGIN_Y = CANVAS_H - 60

# End-position distribution. Each particle travels in a straight line from the
# origin to a random end-point in this rectangle. Matches the radial-firework
# spread seen in the video reference.
END_X_MIN_FRAC = 0.02
END_X_MAX_FRAC = 0.98
END_Y_MIN_FRAC = -0.04   # slight overshoot above canvas top
END_Y_MAX_FRAC = 0.55    # mid-screen — particles stop around the face

# Bias for end Y: most particles travel high (so the upper canvas fills up),
# fewer stop in the middle. Smaller exponent → biased toward upper end.
END_Y_BIAS = 0.55

# Size growth over lifetime
START_FRAC = 0.42
PEAK_FRAC  = 1.22


def ease(ix, iy, ox, oy, dims=1):
    return {
        "i": {"x": [ix] * dims, "y": [iy] * dims},
        "o": {"x": [ox] * dims, "y": [oy] * dims},
    }
EASE_OUT = ease(0.25, 1.0, 0.16, 0.0)
EASE_IN  = ease(0.84, 1.0, 0.42, 0.0)
EASE_IO  = ease(0.42, 1.0, 0.58, 0.0)
EASE_OUT_2D = ease(0.25, 1.0, 0.16, 0.0, dims=2)
EASE_IO_2D  = ease(0.42, 1.0, 0.58, 0.0, dims=2)


def png_size(path: Path):
    with open(path, "rb") as f:
        sig = f.read(8)
        assert sig.startswith(b"\x89PNG")
        f.read(4); assert f.read(4) == b"IHDR"
        return struct.unpack(">II", f.read(8))


def png_data_uri(path: Path) -> str:
    return f"data:image/png;base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


def make_particle_layer(idx: int, target_visible: int, img_w: int, img_h: int, rng: random.Random):
    # Staggered spawn so emojis keep emerging from the origin while earlier ones
    # are already mid-flight (matches t=3.0→3.3 in the reference where new ones
    # appear while others have already spread).
    spawn_frame = int(rng.uniform(0, FPS * 0.45))
    life_frames = TOTAL_FRAMES - spawn_frame
    travel_end = spawn_frame + int(life_frames * 0.88)
    fade_start = spawn_frame + int(life_frames * 0.74)
    end_frame = TOTAL_FRAMES

    # Tier-final target scale (Figma px → %) and growth bracket
    target_scale = target_visible / img_w * 100.0
    start_scale  = target_scale * START_FRAC
    peak_scale   = target_scale * PEAK_FRAC

    # Pick a random end-point distributed across the upper canvas. The
    # straight-line origin→end path is what produces the radial-firework spread.
    end_x = CANVAS_W * (END_X_MIN_FRAC + rng.random() * (END_X_MAX_FRAC - END_X_MIN_FRAC))
    # Bias end_y upward — most particles reach the top half of the canvas.
    y_t = rng.random() ** END_Y_BIAS  # values in [0,1], biased toward 1
    end_y = CANVAS_H * (END_Y_MAX_FRAC - y_t * (END_Y_MAX_FRAC - END_Y_MIN_FRAC))

    # Straight-line trajectory: only two position keyframes (spawn + end).
    # ease-out spatial tangent on spawn = explosive start that decelerates.
    pos_keys = [
        {**EASE_OUT_2D, "t": spawn_frame, "s": [ORIGIN_X, ORIGIN_Y, 0]},
        {                "t": travel_end,  "s": [end_x, end_y, 0]},
    ]

    # Scale: invisible → start_scale (small, at bottom) → target → peak (large, near top).
    pop_t   = spawn_frame + int(FPS * 0.13)
    grow_t  = spawn_frame + int(life_frames * 0.50)
    peak_t  = spawn_frame + int(life_frames * 0.82)
    scale_keys = [
        {**EASE_OUT_2D, "t": spawn_frame, "s": [0, 0, 100]},
        {**EASE_IO_2D,  "t": pop_t,       "s": [start_scale, start_scale, 100]},
        {**EASE_IO_2D,  "t": grow_t,      "s": [target_scale, target_scale, 100]},
        {**EASE_IO_2D,  "t": peak_t,      "s": [peak_scale, peak_scale, 100]},
        {                "t": end_frame,   "s": [peak_scale, peak_scale, 100]},
    ]

    fade_in_t = spawn_frame + int(FPS * 0.10)
    opacity_keys = [
        {**EASE_OUT, "t": spawn_frame, "s": [0]},
        {**EASE_IO,  "t": fade_in_t,   "s": [100]},
        {**EASE_IO,  "t": fade_start,  "s": [100]},
        {            "t": end_frame,   "s": [0]},
    ]

    # Rotation: lean in the direction the particle is heading horizontally.
    rot_sign = 1 if end_x >= ORIGIN_X else -1
    rot_amp = rng.uniform(3, 10)
    mid_rot_t = spawn_frame + int(life_frames * 0.50)
    rot_keys = [
        {**EASE_IO, "t": spawn_frame, "s": [-rot_amp * rot_sign * 0.5]},
        {**EASE_IO, "t": mid_rot_t,   "s": [rot_amp * rot_sign * 0.4]},
        {            "t": end_frame,   "s": [rot_amp * rot_sign * 0.7]},
    ]

    return {
        "ddd": 0,
        "ind": idx + 1,
        "ty": 2,
        "nm": f"p{idx}_{target_visible}",
        "refId": "img_0",
        "sr": 1,
        "ks": {
            "o": {"a": 1, "k": opacity_keys},
            "r": {"a": 1, "k": rot_keys},
            "p": {"a": 1, "k": pos_keys},
            "a": {"a": 0, "k": [img_w / 2, img_h / 2, 0]},
            "s": {"a": 1, "k": scale_keys},
        },
        "ao": 0,
        "ip": spawn_frame,
        "op": end_frame,
        "st": 0,
        "bm": 0,
    }


def make_label_layer(label_png: Path, layer_index: int):
    """Top layer: white text rises from below canvas to y=50%, holds, fades out."""
    img_w, img_h = png_size(label_png)
    # PNG was rendered at 2x scale → display at 50%
    layer_scale = 100.0 / LABEL_PNG_RENDER_SCALE  # 50

    spawn_frame = int(LABEL_SPAWN_DELAY_S * FPS)
    rise_end_frame = spawn_frame + int(LABEL_RISE_DURATION_S * FPS)
    fade_out_start = TOTAL_FRAMES - int(LABEL_FADE_OUT_DURATION_S * FPS)
    end_frame = TOTAL_FRAMES

    # Y position in canvas coords. Layer anchor is the asset's center, so the
    # "displayed" Y is the layer's y value.
    start_y = CANVAS_H + (img_h * layer_scale / 100) / 2 + 20  # fully off-screen
    end_y = CANVAS_H * LABEL_RISE_END_FRAC                      # 50% of canvas

    pos_keys = [
        {**EASE_OUT_2D, "t": spawn_frame, "s": [CANVAS_W / 2, start_y, 0]},
        {                "t": rise_end_frame, "s": [CANVAS_W / 2, end_y, 0]},
    ]
    # Fade-in matches the rise duration's leading quarter — feels of a piece
    # with the gradual emoji travel.
    fade_in_end = spawn_frame + int(LABEL_RISE_DURATION_S * 0.25 * FPS)
    opacity_keys = [
        {**EASE_OUT, "t": spawn_frame, "s": [0]},
        {**EASE_IO,  "t": fade_in_end, "s": [100]},
        {**EASE_IO,  "t": fade_out_start, "s": [100]},
        {            "t": end_frame, "s": [0]},
    ]
    scale_keys = [{"t": spawn_frame, "s": [layer_scale, layer_scale, 100]}]

    return {
        "ddd": 0,
        "ind": layer_index,
        "ty": 2,
        "nm": "label",
        "refId": "label_img",
        "sr": 1,
        "ks": {
            "o": {"a": 1, "k": opacity_keys},
            "r": {"a": 0, "k": 0},
            "p": {"a": 1, "k": pos_keys},
            "a": {"a": 0, "k": [img_w / 2, img_h / 2, 0]},
            "s": {"a": 0, "k": [layer_scale, layer_scale, 100]},
        },
        "ao": 0,
        "ip": spawn_frame,
        "op": end_frame,
        "st": 0,
        "bm": 0,
    }


def build_burst(png_path: Path, seed: int, label_png=None):
    img_w, img_h = png_size(png_path)
    rng = random.Random(seed)

    # Build particle list according to discrete size tiers, then shuffle so layer
    # order (= z-order) mixes sizes — large doesn't always render on top.
    sizes = []
    for size, count in SIZE_DISTRIBUTION:
        sizes.extend([size] * count)
    rng.shuffle(sizes)

    layers = [
        make_particle_layer(i, sizes[i], img_w, img_h, rng)
        for i in range(PARTICLES)
    ]
    assets = [
        {"id": "img_0", "w": img_w, "h": img_h, "u": "", "p": png_data_uri(png_path), "e": 1}
    ]

    if label_png is not None and label_png.exists():
        lw, lh = png_size(label_png)
        assets.append({
            "id": "label_img", "w": lw, "h": lh, "u": "",
            "p": png_data_uri(label_png), "e": 1,
        })
        # Label sits on top of all particle layers — Lottie renders ind=1 on top,
        # so we need to insert at the front and renumber.
        label_layer = make_label_layer(label_png, layer_index=0)
        # Renumber existing particle layers from 1..N, then label at front (ind=0)
        for i, l in enumerate(layers, start=1):
            l["ind"] = i
        label_layer["ind"] = 0
        layers = [label_layer] + layers

    return {
        "v": "5.7.14",
        "fr": FPS,
        "ip": 0,
        "op": TOTAL_FRAMES,
        "w": CANVAS_W,
        "h": CANVAS_H,
        "nm": f"{png_path.stem}_burst_v1",
        "ddd": 0,
        "assets": assets,
        "layers": layers,
        "markers": [],
        "meta": {
            "g": "emoji-burst-builder",
            "v": "v1",
            "d": "iPad 810x1080, discrete sizes 63/84/100, upward burst, label",
        },
    }


def main():
    pngs = sorted(EMOJI_DIR.glob("*.png"))

    manifest = []
    for i, png in enumerate(pngs):
        stem_key = png.stem.replace(" ", "_")
        # Attach a label only for the stems we're testing
        label_png = None
        if LABEL_TEST_STEMS is None or png.stem in LABEL_TEST_STEMS:
            candidate = LABEL_DIR / f"{stem_key}_label.png"
            if candidate.exists():
                label_png = candidate

        lottie = build_burst(png, seed=42 + i, label_png=label_png)
        out_name = OUT_NAMES.get(stem_key, stem_key + ".json")
        out_path = OUT_DIR / out_name
        out_path.write_text(json.dumps(lottie, separators=(",", ":")))
        manifest.append({
            "emoji": png.name,
            "lottie": out_name,
            "canvas": [CANVAS_W, CANVAS_H],
            "particles": PARTICLES,
            "duration_s": DURATION_S,
            "label": LABELS.get(stem_key) if label_png else None,
            "size_distribution": [{"size_px": s, "count": c} for s, c in SIZE_DISTRIBUTION],
        })
        tag = " +label" if label_png else ""
        rel = out_path.relative_to(REPO_ROOT)
        print(f"Wrote {rel}  ({out_path.stat().st_size // 1024} KB){tag}")

    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"\nv1 — labels on: {sorted(LABEL_TEST_STEMS) if LABEL_TEST_STEMS else 'all'}")


if __name__ == "__main__":
    main()
