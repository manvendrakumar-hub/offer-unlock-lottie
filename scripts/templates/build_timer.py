#!/usr/bin/env python3
"""Hand-built countdown-timer Lottie + GIF — no After Effects, no LottieFiles.

Builds an HH:MM:SS countdown with a vertical "odometer" roll (each digit column
holds, then rolls — old number slides up & out of a fixed window while the next
slides in from below). Outputs three things from one source of truth:

    lottie/timer-countdown.json   crisp, tiny vector master  (web / app / RN)
    gif/timer-countdown.gif       drop-in animated image      (Figma, email, decks)
    preview/preview-timer.html    interactive side-by-side preview

Everything is plain Python + Pillow. The Lottie is hand-written JSON keyframes;
the GIF is composited frame-by-frame (only the timer region changes, so it stays
small). Tweak the CONFIG block below to make it yours.

------------------------------------------------------------------------------
HOW THE ODOMETER STAYS SMALL OVER LONG RANGES
Each column is a short "wheel" strip (e.g. seconds = 59,58,…,0 + a duplicated
first value). The strip scrolls one cell per tick; when it wraps it is reset to
the top — and because the reset lands on an identical value, you can't see it.
So only the *keyframes* grow with the run length, never the artwork.
------------------------------------------------------------------------------
"""

import base64
import json
import struct
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# ============================ CONFIG — EDIT ME ===============================
START = "02:59:59"      # countdown start  HH:MM:SS
END   = "02:57:00"      # countdown end    HH:MM:SS  (loops back to START)

RED       = (204, 75, 58, 255)    # #CC4B3A — digit / label colour
CARD_BG   = (255, 255, 255, 255)  # card behind the timer
PAGE_BG   = (236, 231, 227, 255)  # area around the card

FONT_FILE = Path(__file__).resolve().parents[1] / "fonts" / "PlusJakartaSans-VariableFont_wght.ttf"
NUM_WEIGHT, NUM_INSTANCE = 800, "ExtraBold"   # numbers
LBL_WEIGHT, LBL_INSTANCE = 700, "Bold"        # hours/mins/secs labels

FPS = 60                 # Lottie frame rate
TICK_FRAMES = 60         # frames per second of countdown (60 = real-time at 1x)
ROLL_FRAMES = 11         # Lottie roll length (frames)
GIF_ROLL_FRAMES = 10     # GIF roll subdivisions (more = smoother)
GIF_ROLL_MS = 30         # ms per GIF roll frame  (10*30 = 300ms roll …)
# … hold fills the rest of each real second:  GIF_HOLD_MS = 1000 - 10*30 = 700ms
# =============================================================================

ROOT = Path(__file__).resolve().parents[1]
GEN, OUT, GIF_DIR, PREVIEW = (ROOT / "build_cache", ROOT / "lottie",
                              ROOT / "gif", ROOT / "preview")
for d in (GEN, OUT, GIF_DIR, PREVIEW):
    d.mkdir(parents=True, exist_ok=True)

# ---- Timer geometry (1x base px). Art is supersampled by SS for crisp glyphs.
SS = 3
CELL_W, COLON_W, NUM_H, LBL_H = 48, 8, 36, 16
NUM_FONT_PX, LBL_FONT_PX = 28, 12
TIMER_W, TIMER_H = CELL_W * 3 + COLON_W * 2, NUM_H + LBL_H     # 160 x 52
COL_LX = {"hours": 0, "mins": CELL_W + COLON_W, "secs": 2 * (CELL_W + COLON_W)}
COLON_LCX = [CELL_W + COLON_W / 2, 2 * CELL_W + COLON_W + COLON_W / 2]
LABELS = {"hours": "hours", "mins": "mins", "secs": "secs"}

# ---- Card / canvas: timer centred on a clean card with padding.
PAD = 28
TX, TY = PAD + 16, PAD + 16
CANVAS_W, CANVAS_H = TIMER_W + 2 * (PAD + 16), TIMER_H + 2 * (PAD + 16)

GIF_HOLD_MS = 1000 - GIF_ROLL_FRAMES * GIF_ROLL_MS


def hms_to_sec(s):
    h, m, sec = (int(x) for x in s.split(":"))
    return h * 3600 + m * 60 + sec

START_S, END_S = hms_to_sec(START), hms_to_sec(END)
N_TICKS = START_S - END_S
TOTAL_FRAMES = (N_TICKS + 1) * TICK_FRAMES


def ease(ix, iy, ox, oy, d=1):
    return {"i": {"x": [ix] * d, "y": [iy] * d}, "o": {"x": [ox] * d, "y": [oy] * d}}
ROLL_EASE = ease(0.30, 1.0, 0.28, 0.0, d=2)
def ease_out_cubic(u): return 1 - (1 - u) ** 3


def _font(px, name, wt):
    f = ImageFont.truetype(str(FONT_FILE), px)
    try: f.set_variation_by_name(name)
    except Exception:
        try: f.set_variation_by_axes([wt])
        except Exception: pass
    return f
def num_font(): return _font(NUM_FONT_PX * SS, NUM_INSTANCE, NUM_WEIGHT)
def label_font(): return _font(LBL_FONT_PX * SS, LBL_INSTANCE, LBL_WEIGHT)


def tick_values():
    H, M, S = [], [], []
    for t in range(N_TICKS + 1):
        r = START_S - t
        H.append(r // 3600); M.append((r % 3600) // 60); S.append(r % 60)
    return {"hours": H, "mins": M, "secs": S}

def wheel_cells(values):
    start = values[0]; strip = [start]
    for t in range(1, N_TICKS + 1):
        if values[t] != values[t - 1]:
            strip.append(values[t])
            if values[t] == start:
                return strip, len(strip) - 1
    return strip, None


# --------------------------------- art --------------------------------------
def render_strip_img(cells):
    img = Image.new("RGBA", (CELL_W * SS, len(cells) * NUM_H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img); f = num_font()
    for i, v in enumerate(cells):
        d.text((CELL_W * SS / 2, (i + .5) * NUM_H * SS), f"{v:02d}", font=f, fill=RED, anchor="mm")
    return img

def render_chrome_img():
    img = Image.new("RGBA", (TIMER_W * SS, TIMER_H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img); nf, lf = num_font(), label_font()
    for cx in COLON_LCX:
        d.text((cx * SS, (NUM_H / 2 - 1) * SS), ":", font=nf, fill=RED, anchor="mm")
    for k, lx in COL_LX.items():
        d.text(((lx + CELL_W / 2) * SS, (NUM_H + LBL_H / 2) * SS), LABELS[k], font=lf, fill=RED, anchor="mm")
    return img

def render_card():
    img = Image.new("RGBA", (CANVAS_W, CANVAS_H), PAGE_BG)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([PAD, PAD, CANVAS_W - PAD, CANVAS_H - PAD], radius=18, fill=CARD_BG)
    return img


# ------------------------------- lottie -------------------------------------
def save_png(img, name): p = GEN / name; img.save(p); return p
def png_size(p):
    with open(p, "rb") as f:
        f.read(8); f.read(4); assert f.read(4) == b"IHDR"; return struct.unpack(">II", f.read(8))
def data_uri(p): return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode()
def asset(aid, p):
    w, h = png_size(p); return {"id": aid, "w": w, "h": h, "u": "", "p": data_uri(p), "e": 1}

def img_layer(ind, ref, x, y, scale=100.0, tt=None):
    l = {"ddd": 0, "ind": ind, "ty": 2, "nm": ref, "refId": ref, "sr": 1,
         "ks": {"o": {"a": 0, "k": 100}, "r": {"a": 0, "k": 0}, "p": {"a": 0, "k": [x, y, 0]},
                "a": {"a": 0, "k": [0, 0, 0]}, "s": {"a": 0, "k": [scale, scale, 100]}},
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
    if not changes:
        return {"a": 0, "k": [x0, y(0), 0]}
    keys = [{**ROLL_EASE, "t": 0, "s": [x0, y(0), 0]}]; cur = 0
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
    assets = [asset("card", save_png(render_card(), "card.png")),
              asset("chrome", save_png(render_chrome_img(), "chrome.png"))]
    layers = []; ind = 1
    for k in ("hours", "mins", "secs"):
        cells, L = wheel_cells(vals[k])
        assets.append(asset(k, save_png(render_strip_img(cells), f"strip_{k}.png")))
        layers.append(matte_layer(ind, TX + COL_LX[k]))
        s = img_layer(ind + 1, k, TX + COL_LX[k], 0, scale=100.0 / SS, tt=1)
        s["ks"]["p"] = wheel_position(TX + COL_LX[k], vals[k], L)
        layers.append(s); ind += 2
    layers.append(img_layer(ind, "chrome", TX, TY, scale=100.0 / SS))
    layers.append(img_layer(ind + 1, "card", 0, 0))
    return {"v": "5.7.14", "fr": FPS, "ip": 0, "op": TOTAL_FRAMES, "w": CANVAS_W, "h": CANVAS_H,
            "nm": "timer-countdown", "ddd": 0, "assets": assets, "layers": layers, "markers": [],
            "meta": {"g": "countdown-timer-builder", "d": f"{START}->{END} vertical-roll odometer, loop"}}


# --------------------------------- gif --------------------------------------
def render_overlay(strips, chrome, pos):
    big = Image.new("RGBA", (TIMER_W * SS, TIMER_H * SS), (0, 0, 0, 0))
    for k, lx in COL_LX.items():
        top = int(round(pos[k] * NUM_H * SS))
        big.alpha_composite(strips[k].crop((0, top, CELL_W * SS, top + NUM_H * SS)), (int(lx * SS), 0))
    big.alpha_composite(chrome, (0, 0))
    return big.resize((TIMER_W, TIMER_H), Image.LANCZOS)

def build_gif(vals):
    base = render_card().convert("RGB")
    strips = {k: render_strip_img(wheel_cells(vals[k])[0]) for k in vals}
    Ls = {k: wheel_cells(vals[k])[1] for k in vals}
    chrome = render_chrome_img()
    def compose(pos):
        fr = base.copy(); ov = render_overlay(strips, chrome, pos); fr.paste(ov, (TX, TY), ov); return fr
    cur = {k: 0 for k in vals}; frames, durs = [compose(cur)], [GIF_HOLD_MS]
    for i in range(1, N_TICKS + 1):
        tgt = {k: cur[k] + 1 if vals[k][i] != vals[k][i - 1] else cur[k] for k in vals}
        for f in range(1, GIF_ROLL_FRAMES + 1):
            e = ease_out_cubic(f / GIF_ROLL_FRAMES)
            frames.append(compose({k: cur[k] + (tgt[k] - cur[k]) * e for k in vals})); durs.append(GIF_ROLL_MS)
        for k in vals:
            cur[k] = tgt[k]
            if Ls[k] is not None and cur[k] == Ls[k]: cur[k] = 0
        frames.append(compose(cur)); durs.append(GIF_HOLD_MS)
    pal = frames[0].quantize(colors=256, method=Image.MEDIANCUT)
    pframes = [frames[0].quantize(palette=pal, dither=Image.FLOYDSTEINBERG)]
    pframes += [f.quantize(palette=pal, dither=Image.NONE) for f in frames[1:]]
    out = GIF_DIR / "timer-countdown.gif"
    pframes[0].save(out, save_all=True, append_images=pframes[1:], loop=0, duration=durs, disposal=1, optimize=True)
    return out, len(frames), sum(durs)


# ------------------------------- preview ------------------------------------
def write_preview(lottie, gif_rel):
    (PREVIEW / "preview-timer.html").write_text(
        PREVIEW_TEMPLATE.replace("__DATA__", json.dumps(lottie, separators=(",", ":")))
                        .replace("__GIF__", gif_rel).replace("__RANGE__", f"{START} → {END}"))

PREVIEW_TEMPLATE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Countdown Timer — Preview</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/bodymovin/5.12.2/lottie.min.js"></script>
<style>:root{--red:#CC4B3A}*{box-sizing:border-box}body{margin:0;min-height:100vh;background:#1e1e1e;color:#ddd;
 font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;display:flex;flex-direction:column;align-items:center;gap:18px;padding:30px}
 h1{font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:#777;margin:0}
 .tabs{display:flex;gap:6px;background:#2a2a2a;padding:6px;border-radius:999px}
 .tab{border:none;background:transparent;color:#aaa;font-weight:700;font-size:13px;padding:9px 20px;border-radius:999px;cursor:pointer}
 .tab.active{background:var(--red);color:#fff}.card{background:#222;border-radius:16px;padding:22px;box-shadow:0 16px 50px rgba(0,0,0,.4)}
 #lottie,#gifimg{width:420px;max-width:88vw;display:block;border-radius:10px}.pane{display:none}.pane.on{display:block}
 button.c{border:none;background:var(--red);color:#fff;font-weight:700;font-size:13px;padding:9px 16px;border-radius:999px;cursor:pointer}
 .meta{font-size:12px;color:#777;text-align:center;max-width:560px}</style></head><body>
 <h1>Countdown Timer · __RANGE__</h1>
 <div class="tabs"><button class="tab active" data-p="l">Lottie (vector)</button><button class="tab" data-p="g">GIF</button></div>
 <div class="card"><div id="paneL" class="pane on"><div id="lottie"></div></div><div id="paneG" class="pane"><img id="gifimg" src="__GIF__"></div></div>
 <button class="c" id="replay">⟲ Restart</button>
 <div class="meta">Lottie = crisp vector for web/app. GIF = drop into Figma/decks/email. Same odometer, same loop.</div>
<script>const D=__DATA__;let anim=lottie.loadAnimation({container:lottie_el(),renderer:'svg',loop:true,autoplay:true,animationData:D});
 function lottie_el(){return document.getElementById('lottie');}
 document.querySelectorAll('.tab').forEach(t=>t.onclick=()=>{document.querySelectorAll('.tab').forEach(x=>x.classList.remove('active'));t.classList.add('active');
  document.getElementById('paneL').classList.toggle('on',t.dataset.p==='l');document.getElementById('paneG').classList.toggle('on',t.dataset.p==='g');});
 document.getElementById('replay').onclick=()=>{anim.goToAndPlay(0,true);gifimg.src='__GIF__'+'?'+Date.now();};</script></body></html>"""


def main():
    vals = tick_values()
    lottie = build_lottie(vals)
    p = OUT / "timer-countdown.json"; p.write_text(json.dumps(lottie, separators=(",", ":")))
    print(f"Lottie → {p.relative_to(ROOT)}  ({p.stat().st_size // 1024} KB)  {CANVAS_W}x{CANVAS_H} @ {FPS}fps")
    gif, nf, ms = build_gif(vals)
    print(f"GIF    → {gif.relative_to(ROOT)}  ({gif.stat().st_size // 1024} KB)  {nf} frames, {ms/1000:.0f}s loop")
    write_preview(lottie, "../gif/timer-countdown.gif")
    print(f"HTML   → preview/preview-timer.html")
    print(f"Range  : {START} → {END}  ({N_TICKS} ticks), vertical-roll, loops")


if __name__ == "__main__":
    main()
