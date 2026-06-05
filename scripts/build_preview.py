#!/usr/bin/env python3
"""
Build a single-file, portable HTML preview/tuner for the Offer Unlock Lottie.

It embeds:
  - the Lottie JSON (watermark.json) inline   -> no fetch / no CORS
  - the WIP background PNG as a base64 data URI -> portable

Two tabs:
  - "WIP + Lottie"  : Lottie composited over the WIP offer-modal screen (the Final Output look)
  - "Only Lottie"   : Lottie alone on a neutral checkerboard

Sliders: renderer, speed, frame scrub, loop, Lottie scale/x/y/opacity, WIP blur.

Output: preview/preview-offer-unlock.html

Repo convention: run from anywhere; paths resolve from the repo root.
"""
import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Use the de-watermarked, pruned file (produced by remove_watermark.py).
# Falls back to the raw export if the clean one isn't built yet.
LOTTIE_PATH = ROOT / "lottie" / "offer-unlock.json"
if not LOTTIE_PATH.exists():
    LOTTIE_PATH = ROOT / "watermark.json"
WIP_PATH = ROOT / "source" / "figma" / "wip-background.png"
CONFIG_PATH = ROOT / "offer-unlock-config.json"
OUT_PATH = ROOT / "preview" / "preview-offer-unlock.html"


def load_defaults():
    """Open the preview pre-set to the last saved config (if present)."""
    cfg = json.loads(CONFIG_PATH.read_text()) if CONFIG_PATH.exists() else {}
    lot = cfg.get("lottie", {})
    bg = cfg.get("lottieBg", {})
    tab = "only" if str(cfg.get("tab", "")).lower().startswith("only") else "wip"
    return {
        "speed": cfg.get("speed", 1),
        "loop": bool(cfg.get("loop", False)),  # loop OFF by default now
        "scale": lot.get("scalePct", 100),
        "offx": lot.get("offsetX", 0),
        "offy": lot.get("offsetY", 0),
        "rays": lot.get("raysOpacityPct", 100),
        "bgShow": bool(bg.get("show", True)),
        "bgOpac": bg.get("opacityPct", 20),
        "blur": cfg.get("wipBlurPx", 0),
        "tab": tab,
    }


def detect_fade_window(data):
    """Frames over which content opacity fades to 0 (e.g. 150 -> 180)."""
    starts, ends = [], []
    for l in data["layers"]:
        o = l.get("ks", {}).get("o", {})
        if o.get("a") == 1 and len(o.get("k", [])) >= 2 and o["k"][-1].get("s", [None])[0] == 0:
            starts.append(o["k"][-2].get("t"))
            ends.append(o["k"][-1].get("t"))
    if starts:
        return min(starts), max(ends)
    return data.get("op", 180) - 30, data.get("op", 180)


def main() -> None:
    data = json.loads(LOTTIE_PATH.read_text())

    # The only "Jitter" trace in this file is a metadata generator tag
    # (meta.g = "https://jitter.video"). It is NOT a rendered watermark — just
    # attribution metadata. Strip it so the embedded copy is pristine.
    removed_meta = None
    if isinstance(data.get("meta"), dict) and "g" in data["meta"]:
        removed_meta = data["meta"].pop("g")
        if not data["meta"]:
            data.pop("meta")

    w = data.get("w", 1080)
    h = data.get("h", 810)
    fr = data.get("fr", 60)
    op = data.get("op", 180)
    ip = data.get("ip", 0)

    # The rays burst is the largest precomp layer on the top level (1512x1889).
    # We expose its refId so the preview can dim ONLY the rays, leaving the
    # lock + "Lens Benefits Unlocked" text (a separate layer) untouched.
    precomps = [l for l in data["layers"] if l.get("ty") == 0 and l.get("w")]
    rays_layer = max(precomps, key=lambda l: l["w"] * l["h"])
    rays_refid = rays_layer.get("refId")

    defaults = load_defaults()
    fade_start, fade_end = detect_fade_window(data)

    lottie_json = json.dumps(data, separators=(",", ":"))

    wip_b64 = base64.b64encode(WIP_PATH.read_bytes()).decode("ascii")
    wip_uri = f"data:image/png;base64,{wip_b64}"

    html = HTML_TEMPLATE.format(
        w=w, h=h, fr=fr, op=op, ip=ip,
        dur=f"{(op - ip) / fr:.2f}",
        rays_refid=rays_refid,
        fade_start=fade_start, fade_end=fade_end,
        defaults_json=json.dumps(defaults),
        loop_checked="checked" if defaults["loop"] else "",
        wip_on_class="on" if defaults["tab"] == "wip" else "",
        only_on_class="on" if defaults["tab"] == "only" else "",
        show_wip_class="showWip" if defaults["tab"] == "wip" else "checker",
        lottie_json=lottie_json,
        wip_uri=wip_uri,
    )
    OUT_PATH.write_text(html)

    size_kb = OUT_PATH.stat().st_size / 1024
    print(f"Wrote {OUT_PATH.relative_to(ROOT)}  ({size_kb:.0f} KB)")
    print(f"Lottie: {w}x{h}  {fr}fps  frames {ip}-{op}  ({(op - ip) / fr:.2f}s)")
    print(f"Defaults: loop={defaults['loop']} rays={defaults['rays']}% "
          f"bg={defaults['bgOpac']}% blur={defaults['blur']}px tab={defaults['tab']}")
    print(f"BG fades with content: frames {fade_start}->{fade_end}")
    if removed_meta:
        print(f"Stripped meta.g = {removed_meta!r} (generator tag, not a visible watermark)")


HTML_TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Offer Unlock — Lottie Preview &amp; Tuner</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<script src="https://cdnjs.cloudflare.com/ajax/libs/bodymovin/5.12.2/lottie.min.js"></script>
<style>
  :root {{
    --bg:#15151b; --panel:#1d1d27; --line:#2c2c38; --muted:#9aa0ad;
    --text:#cfd2dc; --accent:#0eae8a; --accent2:#2f6df0;
  }}
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  body {{ background:var(--bg); color:var(--text); min-height:100vh;
         font:13px/1.5 'Plus Jakarta Sans',-apple-system,system-ui,sans-serif; padding:18px 22px; }}
  h1 {{ font-size:16px; font-weight:700; margin-bottom:2px; }}
  .sub {{ color:var(--muted); font-size:12px; margin-bottom:16px; }}
  .sub b {{ color:var(--accent); font-weight:700; }}

  #tabs {{ display:flex; gap:8px; margin-bottom:16px; }}
  #tabs button {{ background:var(--panel); color:var(--muted); border:1px solid var(--line);
                 border-radius:9px; padding:9px 18px; cursor:pointer; font:700 13px/1 inherit; }}
  #tabs button.on {{ background:var(--accent); border-color:var(--accent); color:#06251d; }}

  .layout {{ display:flex; gap:22px; align-items:flex-start; flex-wrap:wrap; }}

  .stageWrap {{ display:flex; flex-direction:column; gap:10px; }}
  .viewport {{ position:relative; border-radius:14px; overflow:hidden;
              box-shadow:0 18px 60px rgba(0,0,0,.55); background:#0c0c10; }}
  /* checkerboard for the "only lottie" tab */
  .viewport.checker {{
    background-image:
      linear-gradient(45deg,#23232c 25%,transparent 25%),
      linear-gradient(-45deg,#23232c 25%,transparent 25%),
      linear-gradient(45deg,transparent 75%,#23232c 75%),
      linear-gradient(-45deg,transparent 75%,#23232c 75%);
    background-size:28px 28px;
    background-position:0 0,0 14px,14px -14px,-14px 0;
  }}
  #wipImg {{ position:absolute; inset:0; width:100%; height:100%; object-fit:cover;
            display:none; transition:filter .12s linear; }}
  .viewport.showWip #wipImg {{ display:block; }}
  /* Lottie BG layer: solid #0EAE8A behind the animation, above the WIP screen */
  #lottieBg {{ position:absolute; inset:0; background:#0eae8a; opacity:.2; pointer-events:none; }}
  #lottieBox {{ position:absolute; inset:0; transform-origin:center center; }}
  .meta {{ color:var(--muted); font-size:11px; display:flex; gap:14px; }}

  .panel {{ background:var(--panel); border:1px solid var(--line); border-radius:14px;
           padding:16px 18px; width:320px; }}
  .panel h2 {{ font-size:11px; letter-spacing:.08em; text-transform:uppercase;
              color:var(--muted); margin:14px 0 8px; font-weight:700; }}
  .panel h2:first-child {{ margin-top:0; }}
  .row {{ margin-bottom:12px; }}
  .row label {{ display:flex; justify-content:space-between; font-size:12px; margin-bottom:5px; }}
  .row label .val {{ color:var(--accent); font-variant-numeric:tabular-nums; }}
  input[type=range] {{ width:100%; accent-color:var(--accent); }}
  .btns {{ display:flex; gap:8px; flex-wrap:wrap; }}
  .btns button {{ flex:1; background:#262631; color:var(--text); border:1px solid var(--line);
                 border-radius:8px; padding:9px; cursor:pointer; font:600 12px/1 inherit; min-width:70px; }}
  .btns button:hover {{ border-color:var(--accent); }}
  .togrow {{ display:flex; gap:14px; align-items:center; font-size:12px; }}
  .togrow label {{ display:flex; gap:6px; align-items:center; cursor:pointer; }}
  .seg {{ display:flex; border:1px solid var(--line); border-radius:8px; overflow:hidden; }}
  .seg button {{ flex:1; background:#262631; color:var(--muted); border:0; padding:8px;
               cursor:pointer; font:600 12px/1 inherit; }}
  .seg button.on {{ background:var(--accent2); color:#fff; }}
  .hint {{ color:var(--muted); font-size:11px; margin-top:4px; }}
</style>
</head>
<body>
  <h1>Offer Unlock — Lottie Preview &amp; Tuner</h1>
  <div class="sub">Canvas <b>{w}×{h}</b> · <b>{fr} fps</b> · frames {ip}–{op} (<b>{dur}s</b>) ·
    text <b>Plus Jakarta Sans ExtraBold 64px #0EAE8A</b></div>
  <!-- dur={dur} -->

  <div id="tabs">
    <button data-tab="wip" class="{wip_on_class}">WIP + Lottie</button>
    <button data-tab="only" class="{only_on_class}">Only Lottie</button>
  </div>

  <div class="layout">
    <div class="stageWrap">
      <div class="viewport {show_wip_class}" id="viewport">
        <img id="wipImg" src="{wip_uri}" alt="WIP screen">
        <div id="lottieBg"></div>
        <div id="lottieBox"></div>
      </div>
      <div class="meta">
        <span id="frameRead">frame 0 / {op}</span>
        <span id="timeRead">0.00s</span>
        <span id="tabRead">WIP + Lottie</span>
      </div>
    </div>

    <div class="panel">
      <h2>Playback</h2>
      <div class="row btns">
        <button id="playBtn">⏸ Pause</button>
        <button id="restartBtn">⟲ Restart</button>
      </div>
      <div class="row">
        <label>Speed <span class="val" id="speedVal">1.00×</span></label>
        <input type="range" id="speed" min="0.1" max="3" step="0.05" value="1">
      </div>
      <div class="row">
        <label>Scrub frame <span class="val" id="frameVal">0</span></label>
        <input type="range" id="frame" min="{ip}" max="{op}" step="1" value="{ip}">
      </div>
      <div class="row togrow">
        <label><input type="checkbox" id="loop" {loop_checked}> Loop</label>
      </div>

      <h2>Renderer</h2>
      <div class="row seg" id="renderer">
        <button data-r="svg" class="on">SVG</button>
        <button data-r="canvas">Canvas</button>
      </div>

      <h2>Lottie placement</h2>
      <div class="row">
        <label>Scale <span class="val" id="scaleVal">100%</span></label>
        <input type="range" id="scale" min="50" max="150" step="1" value="100">
      </div>
      <div class="row">
        <label>Offset X <span class="val" id="offxVal">0px</span></label>
        <input type="range" id="offx" min="-300" max="300" step="1" value="0">
      </div>
      <div class="row">
        <label>Offset Y <span class="val" id="offyVal">0px</span></label>
        <input type="range" id="offy" min="-300" max="300" step="1" value="0">
      </div>
      <div class="row">
        <label>Rays opacity <span class="val" id="opacVal">100%</span></label>
        <input type="range" id="opac" min="0" max="100" step="1" value="100">
      </div>
      <div class="hint">Dims only the sunburst rays — the lock &amp; text stay at full opacity.</div>

      <h2>WIP backdrop <span style="font-weight:400;text-transform:none">(WIP tab only)</span></h2>
      <div class="row">
        <label>Blur <span class="val" id="blurVal">0px</span></label>
        <input type="range" id="blur" min="0" max="12" step="0.5" value="0">
      </div>
      <div class="hint">The rays live inside the Lottie; this blur mimics the
        backdrop-blur from the Final Output frame.</div>

      <h2>Lottie BG layer <span style="font-weight:400;text-transform:none">(#0EAE8A, behind animation)</span></h2>
      <div class="row togrow">
        <label><input type="checkbox" id="bgOn" checked> Show BG</label>
        <span style="display:inline-block;width:14px;height:14px;border-radius:3px;background:#0eae8a;border:1px solid var(--line)"></span>
        <span style="color:var(--muted)">#0EAE8A</span>
      </div>
      <div class="row">
        <label>BG opacity <span class="val" id="bgOpacVal">20%</span></label>
        <input type="range" id="bgOpac" min="0" max="100" step="1" value="20">
      </div>

      <h2>Config</h2>
      <div class="row btns">
        <button id="saveBtn">💾 Save config</button>
        <button id="copyBtn">⧉ Copy</button>
        <button id="resetBtn">Reset all</button>
      </div>
      <div class="row">
        <textarea id="cfgOut" readonly rows="9"
          style="width:100%;background:#11111a;color:#9fe9d6;border:1px solid var(--line);
                 border-radius:8px;padding:8px;font:11px/1.45 ui-monospace,Menlo,monospace;resize:vertical;"
          placeholder="Adjust the sliders, then Save config…"></textarea>
        <div class="hint">Save downloads <b>offer-unlock-config.json</b> to your Downloads folder
          (paste it back to me, or I can read it from there).</div>
      </div>
    </div>
  </div>

<script>
const ANIM_DATA = {lottie_json};
const STAGE_W = {w}, STAGE_H = {h}, FR = {fr}, OP = {op}, IP = {ip};
const RAYS_REFID = "{rays_refid}";
const FADE_START = {fade_start}, FADE_END = {fade_end};
const DEFAULTS = {defaults_json};

// Fade multiplier for the BG layer so it fades out together with the content.
function endFade(f) {{
  if (f <= FADE_START) return 1;
  if (f >= FADE_END) return 0;
  return (FADE_END - f) / (FADE_END - FADE_START);
}}

// Capture the rays layer's original opacity keyframes once, so the slider
// scales them proportionally (preserving the fade-out envelope).
const raysLayer = ANIM_DATA.layers.find(l => String(l.refId) === RAYS_REFID);
const raysOrigO = raysLayer ? JSON.parse(JSON.stringify(raysLayer.ks.o)) : null;

function setRaysOpacity(factor) {{
  if (!raysLayer || !raysOrigO) return;
  const o = JSON.parse(JSON.stringify(raysOrigO));
  if (o.a === 0) {{
    o.k = (typeof o.k === 'number' ? o.k : o.k[0]) * factor;
  }} else {{
    o.k.forEach(kf => {{
      if (Array.isArray(kf.s)) kf.s = kf.s.map(v => v * factor);
      if (Array.isArray(kf.e)) kf.e = kf.e.map(v => v * factor);
    }});
  }}
  raysLayer.ks.o = o;
}}

// fit the stage into a comfortable viewport width
const box = document.getElementById('lottieBox');
const viewport = document.getElementById('viewport');
const fit = Math.min(720 / STAGE_W, (window.innerHeight - 160) / STAGE_H, 1);
const dispW = Math.round(STAGE_W * fit), dispH = Math.round(STAGE_H * fit);
viewport.style.width = dispW + 'px';
viewport.style.height = dispH + 'px';

let anim = null, rendererType = 'svg';
function buildAnim() {{
  if (anim) anim.destroy();
  box.innerHTML = '';
  anim = lottie.loadAnimation({{
    container: box,
    renderer: rendererType,
    loop: document.getElementById('loop').checked,
    autoplay: true,
    animationData: JSON.parse(JSON.stringify(ANIM_DATA)),
    rendererSettings: {{ preserveAspectRatio: 'xMidYMid meet' }},
  }});
  anim.setSpeed(parseFloat(speed.value));
  anim.addEventListener('enterFrame', onFrame);
  anim.addEventListener('complete', () => setPlayLabel(false));
  refreshBg(IP);
  setPlayLabel(true);
}}
function onFrame() {{
  const f = Math.round(anim.currentFrame + IP);
  frameRead.textContent = 'frame ' + f + ' / ' + OP;
  timeRead.textContent = (f / FR).toFixed(2) + 's';
  if (document.activeElement !== frame) frame.value = f;
  refreshBg(f);
}}
function curFrame() {{ return anim ? Math.round(anim.currentFrame + IP) : IP; }}

// ---- controls ----
const $ = id => document.getElementById(id);
const speed=$('speed'), frame=$('frame'), loop=$('loop'),
      scale=$('scale'), offx=$('offx'), offy=$('offy'), opac=$('opac'), blur=$('blur'),
      bgOn=$('bgOn'), bgOpac=$('bgOpac');

function applyTransform() {{
  box.style.transform = `translate(${{offx.value}}px, ${{offy.value}}px) scale(${{scale.value/100}})`;
  $('scaleVal').textContent = scale.value + '%';
  $('offxVal').textContent = offx.value + 'px';
  $('offyVal').textContent = offy.value + 'px';
}}
function applyBlur() {{
  $('wipImg').style.filter = `blur(${{blur.value}}px)`;
  $('blurVal').textContent = blur.value + 'px';
}}
function refreshBg(f) {{
  const base = bgOn.checked ? bgOpac.value / 100 : 0;
  $('lottieBg').style.opacity = base * endFade(f);
}}
function applyBg() {{
  $('bgOpacVal').textContent = bgOpac.value + '%';
  refreshBg(curFrame());
}}
[scale,offx,offy].forEach(s => s.addEventListener('input', applyTransform));
blur.addEventListener('input', applyBlur);
bgOn.addEventListener('change', applyBg);
bgOpac.addEventListener('input', applyBg);

// Rays opacity — modifies the animation data and rebuilds, preserving playback.
// Debounced so dragging the slider stays smooth.
let raysTimer = null;
opac.addEventListener('input', () => {{
  $('opacVal').textContent = opac.value + '%';
  clearTimeout(raysTimer);
  raysTimer = setTimeout(() => {{ setRaysOpacity(opac.value / 100); rebuildPreserving(); }}, 60);
}});

function rebuildPreserving() {{
  const cf = anim ? anim.currentFrame : 0;
  const wasPlaying = playing;
  buildAnim();
  anim.goToAndStop(cf, true);
  if (wasPlaying) {{ anim.play(); setPlayLabel(true); }} else {{ setPlayLabel(false); }}
}}

speed.addEventListener('input', () => {{
  $('speedVal').textContent = parseFloat(speed.value).toFixed(2) + '×';
  if (anim) anim.setSpeed(parseFloat(speed.value));
}});
frame.addEventListener('input', () => {{
  $('frameVal').textContent = frame.value;
  if (anim) {{ anim.goToAndStop(frame.value - IP, true); setPlayLabel(false); }}
}});
loop.addEventListener('change', () => {{ if (anim) anim.loop = loop.checked; }});

let playing = true;
function setPlayLabel(p) {{ playing = p; $('playBtn').textContent = p ? '⏸ Pause' : '▶ Play'; }}
$('playBtn').addEventListener('click', () => {{
  if (!anim) return;
  if (playing) {{ anim.pause(); setPlayLabel(false); }}
  else {{ anim.play(); setPlayLabel(true); }}
}});
$('restartBtn').addEventListener('click', () => {{ if (anim) {{ anim.goToAndPlay(0, true); setPlayLabel(true); }} }});

// renderer toggle
document.querySelectorAll('#renderer button').forEach(b => b.addEventListener('click', () => {{
  document.querySelectorAll('#renderer button').forEach(x => x.classList.remove('on'));
  b.classList.add('on'); rendererType = b.dataset.r; buildAnim();
}}));

// tabs
function setTab(t) {{
  document.querySelectorAll('#tabs button').forEach(x => x.classList.toggle('on', x.dataset.tab === t));
  const wip = t === 'wip';
  viewport.classList.toggle('showWip', wip);
  viewport.classList.toggle('checker', !wip);
  $('tabRead').textContent = wip ? 'WIP + Lottie' : 'Only Lottie';
}}
document.querySelectorAll('#tabs button').forEach(b =>
  b.addEventListener('click', () => setTab(b.dataset.tab)));

// Apply the saved-config defaults to every control + the animation data.
function applyDefaults() {{
  speed.value = DEFAULTS.speed; frame.value = IP;
  scale.value = DEFAULTS.scale; offx.value = DEFAULTS.offx; offy.value = DEFAULTS.offy;
  opac.value = DEFAULTS.rays; blur.value = DEFAULTS.blur;
  bgOn.checked = DEFAULTS.bgShow; bgOpac.value = DEFAULTS.bgOpac;
  loop.checked = DEFAULTS.loop;
  $('speedVal').textContent = parseFloat(DEFAULTS.speed).toFixed(2) + '×';
  $('frameVal').textContent = IP;
  $('opacVal').textContent = DEFAULTS.rays + '%';
  applyTransform(); applyBlur(); applyBg();
  setTab(DEFAULTS.tab);
  setRaysOpacity(DEFAULTS.rays / 100);
}}

$('resetBtn').addEventListener('click', () => {{
  applyDefaults();
  buildAnim();
  if (anim) anim.setSpeed(parseFloat(speed.value));
  $('cfgOut').value = '';
}});

// ---- Save / copy config ----
function currentConfig() {{
  const activeTab = document.querySelector('#tabs button.on').dataset.tab;
  return {{
    tab: activeTab === 'wip' ? 'WIP + Lottie' : 'Only Lottie',
    renderer: rendererType,
    speed: parseFloat(speed.value),
    loop: loop.checked,
    frame: parseInt(frame.value, 10),
    lottie: {{
      scalePct: parseInt(scale.value, 10),
      offsetX: parseInt(offx.value, 10),
      offsetY: parseInt(offy.value, 10),
      raysOpacityPct: parseInt(opac.value, 10),
    }},
    lottieBg: {{
      show: bgOn.checked,
      color: '#0EAE8A',
      opacityPct: parseInt(bgOpac.value, 10),
    }},
    wipBlurPx: parseFloat(blur.value),
    savedAt: new Date().toISOString(),
  }};
}}
$('saveBtn').addEventListener('click', () => {{
  const cfg = JSON.stringify(currentConfig(), null, 2);
  $('cfgOut').value = cfg;
  const blob = new Blob([cfg], {{ type: 'application/json' }});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'offer-unlock-config.json';
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}});
$('copyBtn').addEventListener('click', async () => {{
  const cfg = JSON.stringify(currentConfig(), null, 2);
  $('cfgOut').value = cfg;
  try {{ await navigator.clipboard.writeText(cfg); $('copyBtn').textContent = '✓ Copied'; }}
  catch (e) {{ $('cfgOut').select(); $('copyBtn').textContent = 'Select+⌘C'; }}
  setTimeout(() => $('copyBtn').textContent = '⧉ Copy', 1400);
}});

applyDefaults();
buildAnim();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    main()
