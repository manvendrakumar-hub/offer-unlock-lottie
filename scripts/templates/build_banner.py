#!/usr/bin/env python3
"""WIP banner with a live countdown timer — outputs a Lottie AND a GIF.

- Background : the Figma "⚠️ WIP" banner (1080x811), the baked-in static timer
  erased and replaced with a live one at its exact spot (358,312, 160x52).
- Timer      : matches Figma node 15:241 — 160x52, 8px colons, #CC4B3A,
  Plus Jakarta Sans ExtraBold numbers / Bold labels, vertical-roll odometer.
- Countdown  : 02:59:59 -> 02:57:00 (hours fixed 02, mins 59->57, secs cycle),
  then loop-restart. Real-time (1 second per tick).

Two artifacts from one pipeline:
  lottie/banner-timer.json  — crisp master (banner embedded + animated timer)
  gif/banner-timer.gif      — drop into Figma (animates in Present mode)
The GIF only changes the small timer region per frame, so optimize=True keeps it
to delta rectangles over a single static background frame.
"""

import base64
import json
import struct
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT_FILE = ROOT / "source" / "fonts" / "PlusJakartaSans-VariableFont_wght.ttf"
WIP_PNG = ROOT / "source" / "figma" / "wip.png"
GEN = ROOT / "source" / "generated"
OUT = ROOT / "lottie"
GIF_DIR = ROOT / "gif"
PREVIEW = ROOT / "preview"
for d in (GEN, OUT, GIF_DIR, PREVIEW):
    d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Geometry (1x = banner-native pixels). Timer rendered at SS for crisp glyphs.
# ---------------------------------------------------------------------------
RED = (204, 75, 58, 255)            # #CC4B3A
CARD_BG = (255, 240, 238, 255)      # #FFF0EE — flat card colour behind timer
SS = 3                               # supersample factor for the timer art

TX, TY = 358, 312                    # timer top-left in the banner
CELL_W, COLON_W = 48, 8
NUM_H, LBL_H = 36, 16
TIMER_W, TIMER_H = CELL_W * 3 + COLON_W * 2, NUM_H + LBL_H   # 160 x 52
NUM_FONT_PX, LBL_FONT_PX = 28, 12

COL_LX = {                           # column x within the timer box (local)
    "hours": 0,
    "mins": CELL_W + COLON_W,
    "secs": 2 * (CELL_W + COLON_W),
}
COLON_LCX = [CELL_W + COLON_W / 2, 2 * CELL_W + COLON_W + COLON_W / 2]
LABELS = {"hours": "hours", "mins": "mins", "secs": "secs"}

# ---------------------------------------------------------------------------
# Countdown  02:59:59 -> 02:57:00
# ---------------------------------------------------------------------------
START = 2 * 3600 + 59 * 60 + 59       # 10799
END = 2 * 3600 + 57 * 60 + 0          # 10620
N_TICKS = START - END                 # 179 transitions; 180 states

FPS = 60
TICK_FRAMES = 60                      # 1 real second per tick
ROLL_FRAMES = 11                      # lottie roll length
TOTAL_FRAMES = (N_TICKS + 1) * TICK_FRAMES   # loop length

# GIF timing — more roll frames = smoother motion (still real-time 1s/tick).
GIF_ROLL_FRAMES = 10
GIF_ROLL_MS = 30
GIF_HOLD_MS = 1000 - GIF_ROLL_FRAMES * GIF_ROLL_MS   # -> real-time second


def ease(ix, iy, ox, oy, d=1):
    return {"i": {"x": [ix] * d, "y": [iy] * d}, "o": {"x": [ox] * d, "y": [oy] * d}}
ROLL_EASE = ease(0.30, 1.0, 0.28, 0.0, d=2)
def ease_out_cubic(u):
    return 1 - (1 - u) ** 3


# ---------------------------------------------------------------------------
# Fonts (pin weight axis — variable font defaults to Regular)
# ---------------------------------------------------------------------------
def _font(px, name, wt):
    f = ImageFont.truetype(str(FONT_FILE), px)
    try: f.set_variation_by_name(name)
    except Exception:
        try: f.set_variation_by_axes([wt])
        except Exception: pass
    return f
def num_font(): return _font(NUM_FONT_PX * SS, "ExtraBold", 800)
def label_font(): return _font(LBL_FONT_PX * SS, "Bold", 700)


# ---------------------------------------------------------------------------
# Per-tick displayed values + wheel cells
# ---------------------------------------------------------------------------
def tick_values():
    H, M, S = [], [], []
    for t in range(N_TICKS + 1):
        r = START - t
        H.append(r // 3600); M.append((r % 3600) // 60); S.append(r % 60)
    return {"hours": H, "mins": M, "secs": S}

def wheel_cells(values):
    """Strip cell values (one cycle; duplicated start at end if it wraps)."""
    start = values[0]; strip = [start]
    for t in range(1, N_TICKS + 1):
        if values[t] != values[t - 1]:
            strip.append(values[t])
            if values[t] == start:
                return strip, len(strip) - 1   # cyclic; L = reset cell
    return strip, None                          # monotonic / static


# ---------------------------------------------------------------------------
# Art
# ---------------------------------------------------------------------------
def render_strip_img(cells):
    img = Image.new("RGBA", (CELL_W * SS, len(cells) * NUM_H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img); f = num_font()
    for i, v in enumerate(cells):
        d.text((CELL_W * SS / 2, (i + 0.5) * NUM_H * SS), f"{v:02d}", font=f, fill=RED, anchor="mm")
    return img

def render_chrome_img():
    img = Image.new("RGBA", (TIMER_W * SS, TIMER_H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img); nf, lf = num_font(), label_font()
    num_cy = NUM_H / 2
    lbl_cy = NUM_H + LBL_H / 2
    for cx in COLON_LCX:
        d.text((cx * SS, (num_cy - 1) * SS), ":", font=nf, fill=RED, anchor="mm")
    for key, lx in COL_LX.items():
        d.text(((lx + CELL_W / 2) * SS, lbl_cy * SS), LABELS[key], font=lf, fill=RED, anchor="mm")
    return img

def banner_erased():
    im = Image.open(WIP_PNG).convert("RGBA")
    ImageDraw.Draw(im).rectangle([TX, TY, TX + TIMER_W, TY + TIMER_H], fill=CARD_BG)
    return im


# ---------------------------------------------------------------------------
# PNG helpers / Lottie
# ---------------------------------------------------------------------------
def save_png(img, name):
    p = GEN / name; img.save(p); return p
def png_size(p):
    with open(p, "rb") as f:
        f.read(8); f.read(4); assert f.read(4) == b"IHDR"; return struct.unpack(">II", f.read(8))
def data_uri(p):
    return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode()
def asset(aid, p):
    w, h = png_size(p); return {"id": aid, "w": w, "h": h, "u": "", "p": data_uri(p), "e": 1}

def img_layer(ind, ref, x, y, scale=100.0, tt=None):
    l = {"ddd": 0, "ind": ind, "ty": 2, "nm": ref, "refId": ref, "sr": 1,
         "ks": {"o": {"a": 0, "k": 100}, "r": {"a": 0, "k": 0},
                "p": {"a": 0, "k": [x, y, 0]}, "a": {"a": 0, "k": [0, 0, 0]},
                "s": {"a": 0, "k": [scale, scale, 100]}},
         "ao": 0, "ip": 0, "op": TOTAL_FRAMES, "st": 0, "bm": 0}
    if tt: l["tt"] = tt
    return l

def matte_layer(ind, x0):
    cx, cy = x0 + CELL_W / 2, TY + NUM_H / 2
    return {"ddd": 0, "ind": ind, "ty": 4, "nm": f"matte_{ind}", "sr": 1, "td": 1,
            "ks": {"o": {"a": 0, "k": 100}, "r": {"a": 0, "k": 0}, "p": {"a": 0, "k": [0, 0, 0]},
                   "a": {"a": 0, "k": [0, 0, 0]}, "s": {"a": 0, "k": [100, 100, 100]}},
            "ao": 0, "shapes": [{"ty": "gr", "it": [
                {"ty": "rc", "d": 1, "s": {"a": 0, "k": [CELL_W, NUM_H]}, "p": {"a": 0, "k": [cx, cy]}, "r": {"a": 0, "k": 0}},
                {"ty": "fl", "c": {"a": 0, "k": [1, 1, 1, 1]}, "o": {"a": 0, "k": 100}},
                {"ty": "tr", "p": {"a": 0, "k": [0, 0]}, "a": {"a": 0, "k": [0, 0]}, "s": {"a": 0, "k": [100, 100]}, "r": {"a": 0, "k": 0}, "o": {"a": 0, "k": 100}}]}],
            "ip": 0, "op": TOTAL_FRAMES, "st": 0, "bm": 0}

def wheel_position(x0, values, L):
    def y(c): return TY - c * NUM_H
    changes = [t for t in range(1, N_TICKS + 1) if values[t] != values[t - 1]]
    if not changes:                                   # static column (hours=02)
        return {"a": 0, "k": [x0, y(0), 0]}
    keys = [{**ROLL_EASE, "t": 0, "s": [x0, y(0), 0]}]
    cur = 0
    for t in changes:
        F = t * TICK_FRAMES
        keys.append({**ROLL_EASE, "t": F, "s": [x0, y(cur), 0]})
        tgt = cur + 1
        keys.append({**ROLL_EASE, "t": F + ROLL_FRAMES, "s": [x0, y(tgt), 0]})
        if L is not None and tgt == L:
            keys.append({"t": F + ROLL_FRAMES + 1, "s": [x0, y(0), 0], "h": 1}); cur = 0
        else:
            cur = tgt
    return {"a": 1, "k": keys}


def build_lottie(vals):
    bn = banner_erased()
    W, H = bn.size
    assets = [asset("banner", save_png(bn, "banner.png")),
              asset("chrome", save_png(render_chrome_img(), "t_chrome.png"))]
    layers = []
    ind = 1
    for key in ("hours", "mins", "secs"):
        cells, L = wheel_cells(vals[key])
        assets.append(asset(key, save_png(render_strip_img(cells), f"t_strip_{key}.png")))
        layers.append(matte_layer(ind, TX + COL_LX[key]))
        strip = img_layer(ind + 1, key, TX + COL_LX[key], 0, scale=100.0 / SS, tt=1)
        strip["ks"]["p"] = wheel_position(TX + COL_LX[key], vals[key], L)
        layers.append(strip)
        ind += 2
    layers.append(img_layer(ind, "chrome", TX, TY, scale=100.0 / SS))
    layers.append(img_layer(ind + 1, "banner", 0, 0))
    return {"v": "5.7.14", "fr": FPS, "ip": 0, "op": TOTAL_FRAMES, "w": W, "h": H,
            "nm": "banner-timer", "ddd": 0, "assets": assets, "layers": layers, "markers": [],
            "meta": {"g": "banner-timer-builder", "d": "WIP banner + live 02:59:59->02:57:00 timer, loop"}}


# ---------------------------------------------------------------------------
# GIF — render real-time frames (only the timer region animates)
# ---------------------------------------------------------------------------
def render_timer_overlay(strips, chrome, pos):
    """Return a 1x RGBA overlay of the timer box for fractional cell positions."""
    big = Image.new("RGBA", (TIMER_W * SS, TIMER_H * SS), (0, 0, 0, 0))
    for key, lx in COL_LX.items():
        strip = strips[key]
        top = int(round(pos[key] * NUM_H * SS))
        win = strip.crop((0, top, CELL_W * SS, top + NUM_H * SS))
        big.alpha_composite(win, (int(lx * SS), 0))
    big.alpha_composite(chrome, (0, 0))
    return big.resize((TIMER_W, TIMER_H), Image.LANCZOS)

def build_gif(vals):
    base = banner_erased().convert("RGB")
    strips = {k: render_strip_img(wheel_cells(vals[k])[0]) for k in vals}
    Ls = {k: wheel_cells(vals[k])[1] for k in vals}
    chrome = render_chrome_img()

    def compose(pos):
        frame = base.copy()
        ov = render_timer_overlay(strips, chrome, pos)
        frame.paste(ov, (TX, TY), ov)
        return frame

    cur = {k: 0 for k in vals}
    frames, durs = [], []
    frames.append(compose(cur)); durs.append(GIF_HOLD_MS)        # state 0
    for i in range(1, N_TICKS + 1):
        tgt = {}
        for k in vals:
            tgt[k] = cur[k] + 1 if vals[k][i] != vals[k][i - 1] else cur[k]
        for f in range(1, GIF_ROLL_FRAMES + 1):
            e = ease_out_cubic(f / GIF_ROLL_FRAMES)
            pos = {k: cur[k] + (tgt[k] - cur[k]) * e for k in vals}
            frames.append(compose(pos)); durs.append(GIF_ROLL_MS)
        for k in vals:
            cur[k] = tgt[k]
            if Ls[k] is not None and cur[k] == Ls[k]:
                cur[k] = 0
        frames.append(compose(cur)); durs.append(GIF_HOLD_MS)

    # One shared 256-colour palette. Dither only the first frame (the photo);
    # the timer-delta frames are flat colour, so dithering them just shimmers.
    pal = frames[0].quantize(colors=256, method=Image.MEDIANCUT)
    pframes = [frames[0].quantize(palette=pal, dither=Image.FLOYDSTEINBERG)]
    pframes += [f.quantize(palette=pal, dither=Image.NONE) for f in frames[1:]]
    out = GIF_DIR / "banner-timer.gif"
    pframes[0].save(out, save_all=True, append_images=pframes[1:], loop=0,
                    duration=durs, disposal=1, optimize=True)
    return out, len(frames), sum(durs)


# ---------------------------------------------------------------------------
# Preview HTML (Lottie + GIF side by side)
# ---------------------------------------------------------------------------
def write_preview(lottie, gif_rel):
    html = PREVIEW_TEMPLATE.replace("__DATA__", json.dumps(lottie, separators=(",", ":"))).replace("__GIF__", gif_rel)
    (PREVIEW / "preview-banner.html").write_text(html)

PREVIEW_TEMPLATE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>WIP Banner — Timer Preview</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/bodymovin/5.12.2/lottie.min.js"></script>
<style>:root{--red:#CC4B3A}*{box-sizing:border-box}body{margin:0;min-height:100vh;background:#1e1e1e;color:#ddd;
 font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;display:flex;flex-direction:column;
 align-items:center;gap:18px;padding:28px}h1{font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:#777;margin:0}
 .tabs{display:flex;gap:6px;background:#2a2a2a;padding:6px;border-radius:999px}
 .tab{border:none;background:transparent;color:#aaa;font-weight:700;font-size:13px;padding:9px 20px;border-radius:999px;cursor:pointer}
 .tab.active{background:var(--red);color:#fff}.card{background:#222;border-radius:16px;padding:18px;box-shadow:0 16px 50px rgba(0,0,0,.4)}
 #lottie,#gifimg{width:720px;max-width:88vw;display:block;border-radius:10px}.pane{display:none}.pane.on{display:block}
 .row{display:flex;gap:14px;align-items:center;flex-wrap:wrap;justify-content:center}
 button.c{border:none;background:var(--red);color:#fff;font-weight:700;font-size:13px;padding:9px 16px;border-radius:999px;cursor:pointer}
 .meta{font-size:12px;color:#777;text-align:center;max-width:760px}</style></head><body>
 <h1>WIP Banner · Live Countdown 02:59:59 → 02:57:00</h1>
 <div class="tabs"><button class="tab active" data-p="l">Lottie (crisp master)</button><button class="tab" data-p="g">GIF (for Figma)</button></div>
 <div class="card"><div id="paneL" class="pane on"><div id="lottie"></div></div>
   <div id="paneG" class="pane"><img id="gifimg" src="__GIF__" alt="timer gif"></div></div>
 <div class="row"><button class="c" id="replay">⟲ Restart</button><span class="meta" id="note">Real-time · loops back to 02:59:59</span></div>
 <div class="meta">Lottie = drop into web/app (crisp, tiny). GIF = drag into Figma (animates in Present mode). Same timer, same loop.</div>
<script>const D=__DATA__;let anim=lottie.loadAnimation({container:document.getElementById('lottie'),renderer:'svg',loop:true,autoplay:true,animationData:D});
 document.querySelectorAll('.tab').forEach(t=>t.onclick=()=>{document.querySelectorAll('.tab').forEach(x=>x.classList.remove('active'));t.classList.add('active');
  document.getElementById('paneL').classList.toggle('on',t.dataset.p==='l');document.getElementById('paneG').classList.toggle('on',t.dataset.p==='g');});
 document.getElementById('replay').onclick=()=>{anim.goToAndPlay(0,true);document.getElementById('gifimg').src=D&&'__GIF__'+'?'+Date.now();};
</script></body></html>"""


def main():
    vals = tick_values()
    lottie = build_lottie(vals)
    p = OUT / "banner-timer.json"
    p.write_text(json.dumps(lottie, separators=(",", ":")))
    print(f"Wrote {p.relative_to(ROOT)}  ({p.stat().st_size // 1024} KB)  [Lottie]")
    gif, nf, total_ms = build_gif(vals)
    print(f"Wrote {gif.relative_to(ROOT)}  ({gif.stat().st_size // 1024} KB)  "
          f"[GIF: {nf} frames, {total_ms/1000:.0f}s loop]")
    write_preview(lottie, "../gif/banner-timer.gif")
    print("  preview: preview/preview-banner.html")


if __name__ == "__main__":
    main()
