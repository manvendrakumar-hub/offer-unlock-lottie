# CLAUDE.md — Instructions for Claude Code

This repo is a **starter kit for hand-built Lottie animations using free tooling only** — no
LottieFiles/Bodymovin/After Effects required. It ships one fully-worked example (the
emoji-burst) and a build pipeline that can be adapted to any keyframe-driven Lottie.

When a user opens this repo with Claude Code, your job is to help them either:

1. **Use the example as-is** — drop the JSONs in `lottie/` into their app.
2. **Customise the example** — swap emoji PNGs, change labels, retune the burst.
3. **Make a brand-new animation** from scratch following the same pattern.

---

## How the pipeline works (so you can extend it)

The Lottie spec is plain JSON. A "burst" Lottie here is just:

- A canvas of size `w × h` running at `fr` fps for `op` frames
- An `assets` array of base64-encoded PNGs (`data:image/png;base64,...`)
- A `layers` array — one per visual element. Each layer is an **image layer (`ty: 2`)** that
  references an asset by `refId`, plus animated transform properties:
  - `o` (opacity)
  - `p` (position, with optional spatial Bezier tangents `to`/`ti`)
  - `s` (scale)
  - `r` (rotation)
  - `a` (anchor point — usually the asset center)

A keyframe is `{"t": frame, "s": [value], "i": ..., "o": ...}` where `i`/`o` are temporal
Bezier handles for easing. Two presets used throughout this repo:

| Preset    | Use case                          | `i.x` / `i.y` | `o.x` / `o.y` |
|-----------|-----------------------------------|---------------|---------------|
| ease-out  | "explosive" pop, decelerates      | `0.25 / 1.0`  | `0.16 / 0.0`  |
| ease-in   | exits at speed, accelerates       | `0.84 / 1.0`  | `0.42 / 0.0`  |
| ease-in-out | smooth mid-motion               | `0.42 / 1.0`  | `0.58 / 0.0`  |

2D position keyframes use the same numbers in arrays of length 2.

See `scripts/build_lotties.py` for a reference implementation — it's well-commented.

---

## Helping users build new animations

When a user says *"I want to make a [thing] animation"*, walk them through these 4 questions:

1. **Canvas + duration** — what screen is this rendering on? (Pick `w × h` accordingly.)
   Picture frame rate: 30 or 60 fps. Duration in seconds.

2. **Assets** — what raster/vector elements move? Each becomes an entry in `assets[]`.
   PNGs work universally; SVGs need to be converted to Lottie shape layers (more complex).

3. **Trajectory per asset** — start position, end position, any midpoints. Linear,
   curved (Bezier tangents), or multi-segment. Sketch the path on paper first.

4. **Lifecycle envelope** — when does the asset appear, scale up, hold, fade out?
   Almost every animated asset has these 4 phases.

Once those are answered, the build script is mostly a loop:
- generate a layer for each asset
- emit position/scale/opacity/rotation keyframes for each phase
- dump to JSON

**Templates available in this repo:**

- **Particle burst** (origin → radial spread → fade): `scripts/build_lotties.py`. Adjust
  `PARTICLES`, `SIZE_DISTRIBUTION`, `END_X/Y_FRAC`, `START_FRAC`/`PEAK_FRAC`.
- **Rising label** (off-screen bottom → 50% screen → hold → fade): same script,
  `make_label_layer()` function.
- More templates can be added under `scripts/` as the repo grows.

---

## Free tools used here (don't suggest paid alternatives unless asked)

| Need              | Free tool                                  |
|-------------------|--------------------------------------------|
| Lottie player     | `lottie-web` (CDN: cdnjs.cloudflare.com)   |
| Image rendering   | Pillow (`pip install Pillow`)              |
| Font              | Google Fonts (Plus Jakarta Sans here)      |
| Preview hosting   | `python3 -m http.server` or `file://` page |
| CDN for production| Whatever the user's app already uses       |

No LottieFiles account. No After Effects. No Bodymovin plugin. Everything is keyframes
written by code.

---

## Things to watch for

- **File size**: each particle layer adds ~2 KB of keyframes. Embedded PNG assets
  dominate file size — keep source PNGs reasonably sized (≤400×400 for emoji-style work).
- **Layer count vs perf**: SVG renderer slows down past ~50 layers on mid-tier mobile.
  If a user reports stutter, suggest fewer particles, the Canvas renderer, or native
  `lottie-ios` / `lottie-react-native`.
- **Reduce Motion**: iOS accessibility setting. If the target is accessibility-critical,
  provide a static fallback (no particles, just label).
- **CORS**: when serving Lottie JSONs from a CDN, make sure `Access-Control-Allow-Origin`
  is set so the player can fetch them.

---

## Repo conventions

- Build scripts live in `scripts/`. Use `Path(__file__).resolve().parents[1]` to find the
  repo root — never hardcode absolute paths.
- Source artwork goes under `source/`. Generated artwork (label PNGs etc) goes under
  `source/<type>/` and is regenerated from scripts — don't commit anything not in `source/`
  or `lottie/`.
- Final ready-to-use Lottie JSONs go in `lottie/` with kebab-case filenames that match
  the user-facing label (`cute.json`, `love-this.json`).
- Preview HTML files go in `preview/`. Prefer the portable single-file version when sharing.
