#!/usr/bin/env python3
"""Magic Mirror — screen-shimmer + CTA zoom Lottie (OVERLAY only).

The deliverable is a transparent 810x1080 Lottie that contains ONLY the two
moving pieces, meant to be laid on top of the static Figma "Main Frame":

  layer order (top -> bottom)
    1. CTA      "TAP TO / FIND YOUR PERFECT FRAME" (Figma node 1:49) — a smooth
                zoom in / zoom out (no bounce), about its own centre. Its baked
                text-shadow rides inside the PNG.
    2. Shimmer  the "Nearest store shimmer" (node 1:43): a white, 50px-blur bar
                tilted 17.79deg that sweeps left -> right at constant speed.

The Main Frame (photo + frosted glass + logo + static "Magic Mirror" + footer)
is NOT baked in — it is the static reference the overlay sits on.

All motion values come from the team-approved tuner config:
    zoom 100 -> 110 % over 1.3 s   ·   shimmer sweep every 3 s @ 0.8 opacity

Outputs:
  lottie/magic-mirror-shimmer.json   — the overlay animation (deliverable)
  preview/lottie-data.js             — same data for the tuner's "Lottie" tab
  preview/preview-shimmer.html       — overlay shown over the Main Frame
"""

import base64
import io
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "source" / "figma"
GEN = ROOT / "source" / "generated"
OUT = ROOT / "lottie"
PREVIEW = ROOT / "preview"
for d in (GEN, OUT, PREVIEW):
    d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Canvas + final tuner config  (sizes/positions are the Figma originals — locked)
# ---------------------------------------------------------------------------
W, H = 810, 1080
FPS = 30

# CTA placement (Figma node 1:49 "Component 75"); centre = (405, 824) = posX/posY
CTA_X, CTA_Y = 193, 680
CTA_W, CTA_H = 424, 288

ZOOM_MIN, ZOOM_MAX = 100, 110       # zoom % rest -> peak
ZOOM_SECONDS = 1.3                  # one full in+out cycle

# Shimmer bar (Figma node 1:43 -> inner "Glow")
BAR_W = 25.957                      # white bar width, px
BAR_H = 1200                        # bar height, px (taller than screen)
BAR_BLUR = 50                       # gaussian blur radius, px
BAR_ANGLE = 17.79                  # clockwise tilt, deg
SHIMMER_OPACITY = 80                # layer opacity, %  (0.8)
SHIMMER_SECONDS = 3.0               # one sweep + rest cycle
SWEEP_FRAMES = 34                   # frames spent crossing (rest is off-screen)
SWEEP_START_X = -280                # bar-centre x off the left edge
SWEEP_END_X = 1090                 # bar-centre x off the right edge

# Derived timeline — loop = lcm so BOTH cycles return to start seamlessly.
ZOOM_FRAMES = round(ZOOM_SECONDS * FPS)        # 39
SHIM_FRAMES = round(SHIMMER_SECONDS * FPS)     # 90
LOOP = math.lcm(ZOOM_FRAMES, SHIM_FRAMES)      # 1170 (39 s)


# ---------------------------------------------------------------------------
# Easing helpers (temporal bezier handles, Lottie style)
# ---------------------------------------------------------------------------
def ease(ix, iy, ox, oy, d=1):
    return {"i": {"x": [ix] * d, "y": [iy] * d}, "o": {"x": [ox] * d, "y": [oy] * d}}

# Per-segment control points are (out of kf_n) then (in of kf_n+1): with the same
# dict on every kf, o=P1 and i=P2. CSS ease-in-out = cubic-bezier(.42,0,.58,1),
# so o=(.42,0), i=(.58,1)  ->  matches the tuner's `animation: ... ease-in-out`.
EASE_IN_OUT = ease(0.58, 1.0, 0.42, 0.0)        # == CSS ease-in-out
EASE_LINEAR = ease(0.667, 0.667, 0.333, 0.333)  # constant velocity (no stalls)


def b64_png(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


# ---------------------------------------------------------------------------
# Shimmer bar: white rect -> gaussian blur -> rotate (bake the tilt in)
# ---------------------------------------------------------------------------
def build_shimmer_bar() -> Image.Image:
    pad = int(BAR_BLUR * 3)
    bw = int(round(BAR_W)) + pad * 2
    bh = int(BAR_H) + pad * 2
    bar = Image.new("RGBA", (bw, bh), (255, 255, 255, 0))
    ImageDraw.Draw(bar).rectangle(
        [pad, pad, pad + int(round(BAR_W)), pad + int(BAR_H)],
        fill=(255, 255, 255, 255))
    bar = bar.filter(ImageFilter.GaussianBlur(BAR_BLUR))
    bar = bar.rotate(-BAR_ANGLE, expand=True, resample=Image.BICUBIC)  # CSS clockwise
    bar.save(GEN / "shimmer-bar.png")
    return bar


# ---------------------------------------------------------------------------
# Lottie assembly (overlay: CTA + Shimmer only, transparent background)
# ---------------------------------------------------------------------------
def image_asset(asset_id, img):
    return {"id": asset_id, "w": img.width, "h": img.height, "u": "",
            "p": b64_png(img), "e": 1}


def img_layer(ind, name, refId, anchor, position_kf, scale_kf=None, opacity=100):
    ks = {
        "o": {"a": 0, "k": opacity, "ix": 11},
        "r": {"a": 0, "k": 0, "ix": 10},
        "a": {"a": 0, "k": [anchor[0], anchor[1], 0], "ix": 1},
        "p": position_kf,
        "s": scale_kf if scale_kf else {"a": 0, "k": [100, 100, 100], "ix": 6},
    }
    return {"ddd": 0, "ind": ind, "ty": 2, "nm": name, "refId": refId, "sr": 1,
            "ks": ks, "ao": 0, "ip": 0, "op": LOOP, "st": 0, "bm": 0}


def cta_scale_keyframes():
    """Smooth zoom in/out, repeated every ZOOM_FRAMES so it tiles the full loop."""
    s = lambda v: [v, v, 100]
    k = []
    for c in range(LOOP // ZOOM_FRAMES):
        t0 = c * ZOOM_FRAMES
        k.append({**EASE_IN_OUT, "t": t0, "s": s(ZOOM_MIN)})            # rest
        k.append({**EASE_IN_OUT, "t": t0 + ZOOM_FRAMES / 2, "s": s(ZOOM_MAX)})  # peak
    k.append({"t": LOOP, "s": s(ZOOM_MIN)})                            # close loop
    return {"a": 1, "ix": 6, "k": k}


def shimmer_pos_keyframes():
    """One constant-speed sweep per SHIM_FRAMES cycle, then hold off-screen."""
    cy = H / 2
    k = []
    for c in range(LOOP // SHIM_FRAMES):
        t0 = c * SHIM_FRAMES
        k.append({**EASE_LINEAR, "t": t0, "s": [SWEEP_START_X, cy, 0]})  # sweep in
        k.append({"t": t0 + SWEEP_FRAMES, "s": [SWEEP_END_X, cy, 0], "h": 1})  # hold off
    return {"a": 1, "ix": 2, "k": k}


def build_lottie(bar, cta):
    assets = [image_asset("img_bar", bar), image_asset("img_cta", cta)]
    cta_layer = img_layer(
        1, "CTA", "img_cta", [cta.width / 2, cta.height / 2],
        {"a": 0, "k": [CTA_X + CTA_W / 2, CTA_Y + CTA_H / 2, 0], "ix": 2},
        cta_scale_keyframes())
    shimmer_layer = img_layer(
        2, "Shimmer", "img_bar", [bar.width / 2, bar.height / 2],
        shimmer_pos_keyframes(), opacity=SHIMMER_OPACITY)
    return {
        "v": "5.7.4", "fr": FPS, "ip": 0, "op": LOOP, "w": W, "h": H,
        "nm": "Magic Mirror — shimmer + text (overlay)", "ddd": 0,
        "assets": assets, "layers": [cta_layer, shimmer_layer], "markers": [],
    }


# ---------------------------------------------------------------------------
# Self-contained preview: the overlay Lottie shown on top of the Main Frame
# ---------------------------------------------------------------------------
PREVIEW_HTML = """<!doctype html><html><head><meta charset="utf-8">
<title>Magic Mirror — shimmer preview</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/bodymovin/5.12.2/lottie.min.js"></script>
<style>
  body{margin:0;background:#15151b;color:#cfd2dc;font:14px/1.4 -apple-system,system-ui,sans-serif;
       display:flex;flex-direction:column;align-items:center;gap:14px;padding:22px}
  #wrap{width:405px;height:540px;border-radius:14px;overflow:hidden;position:relative;
        box-shadow:0 18px 60px rgba(0,0,0,.55)}
  #wrap img,#stage{position:absolute;inset:0;width:100%;height:100%}
  .row{display:flex;align-items:center;gap:12px}
  input[type=range]{width:420px}
  button{background:#2a2a36;color:#cfd2dc;border:1px solid #3a3a48;border-radius:7px;padding:6px 14px;cursor:pointer}
  button:hover{background:#343444}.t{font-variant-numeric:tabular-nums;opacity:.8}
</style></head><body>
  <div id="wrap"><img src="../source/figma/main-frame.png" alt=""><div id="stage"></div></div>
  <div class="row">
    <button id="play">⏸ Pause</button>
    <input id="scrub" type="range" min="0" max="__LAST__" value="0" step="1">
    <span class="t"><span id="f">0</span>/__LAST__ · <span id="s">0.00</span>s</span>
  </div>
  <script>
    const data = __DATA__;
    const anim = lottie.loadAnimation({container:document.getElementById('stage'),
      renderer:'svg', loop:true, autoplay:true, animationData:data});
    const scrub=document.getElementById('scrub'),fEl=document.getElementById('f'),
          sEl=document.getElementById('s'),play=document.getElementById('play'),FR=__FR__;
    anim.addEventListener('enterFrame',e=>{const f=Math.floor(e.currentTime);
      scrub.value=f;fEl.textContent=f;sEl.textContent=(f/FR).toFixed(2);});
    scrub.addEventListener('input',()=>{anim.goToAndStop(+scrub.value,true);
      fEl.textContent=scrub.value;sEl.textContent=(scrub.value/FR).toFixed(2);});
    play.addEventListener('click',()=>{if(anim.isPaused){anim.play();play.textContent='⏸ Pause';}
      else{anim.pause();play.textContent='▶ Play';}});
  </script>
</body></html>"""


def main():
    print("· rendering shimmer bar …")
    bar = build_shimmer_bar()
    cta = Image.open(FIG / "cta.png").convert("RGBA")
    print("· assembling overlay Lottie …")
    anim = build_lottie(bar, cta)

    out = OUT / "magic-mirror-shimmer.json"
    out.write_text(json.dumps(anim, separators=(",", ":")))

    # sidecar for the tuner's Lottie tab (script-src works on file://; fetch may not)
    (PREVIEW / "lottie-data.js").write_text(
        "window.LOTTIE_DATA = " + json.dumps(anim, separators=(",", ":")) + ";")

    (PREVIEW / "preview-shimmer.html").write_text(
        PREVIEW_HTML.replace("__DATA__", json.dumps(anim))
                    .replace("__LAST__", str(LOOP - 1))
                    .replace("__FR__", str(FPS)))

    kb = out.stat().st_size / 1024
    print(f"✓ {out.relative_to(ROOT)}  ({kb:.0f} KB)  loop={LOOP}f / {LOOP/FPS:.0f}s")
    print(f"✓ {(PREVIEW / 'lottie-data.js').relative_to(ROOT)}")
    print(f"✓ {(PREVIEW / 'preview-shimmer.html').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
