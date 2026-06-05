#!/usr/bin/env python3
"""
Bake the approved tuning (offer-unlock-config.json) into a shippable Lottie.

Starting from the clean master (lottie/offer-unlock.json) this:
  - scales the rays layer opacity to the approved % (config.lottie.raysOpacityPct)
  - adds the "Lottie BG" solid (#0EAE8A) behind everything, at the approved %,
    reusing the existing content fade window so it fades out WITH the animation
  - leaves the lock + text fade (frames 150->180) untouched

Loop is a player setting, not stored in the JSON — embed with loop disabled
(e.g. lottie-web `loop:false`, lottie-react `loop={false}`) so it plays once
and ends on the faded-out frame.

Input : lottie/offer-unlock.json  +  offer-unlock-config.json
Output: lottie/offer-unlock-final.json
"""
import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "lottie" / "offer-unlock.json"
CFG = ROOT / "offer-unlock-config.json"
OUT = ROOT / "lottie" / "offer-unlock-final.json"


def hex_to_rgb01(hx):
    hx = hx.lstrip("#")
    return [int(hx[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def scale_opacity(o, factor):
    """Scale a transform-opacity property (static or keyframed) in place."""
    if o.get("a") == 0:
        k = o["k"]
        o["k"] = (k[0] if isinstance(k, list) else k) * factor
    else:
        for kf in o["k"]:
            if isinstance(kf.get("s"), list):
                kf["s"] = [v * factor for v in kf["s"]]
            if isinstance(kf.get("e"), list):
                kf["e"] = [v * factor for v in kf["e"]]
    return o


def detect_fade_window(data):
    """Return (start, end) frames of the content fade-out (e.g. 150 -> 180)."""
    starts, ends = [], []
    for l in data["layers"]:
        o = l.get("ks", {}).get("o", {})
        if o.get("a") == 1 and len(o["k"]) >= 2:
            ts = [kf.get("t") for kf in o["k"]]
            # last keyframe that is the fade-out (value reaches 0)
            if o["k"][-1].get("s", [None])[0] == 0:
                starts.append(ts[-2])
                ends.append(ts[-1])
    if starts:
        return min(starts), max(ends)
    return data.get("op", 180) - 30, data.get("op", 180)


def main() -> None:
    data = json.loads(SRC.read_text())
    cfg = json.loads(CFG.read_text()) if CFG.exists() else {}

    w, h, op = data["w"], data["h"], data.get("op", 180)
    rays_pct = cfg.get("lottie", {}).get("raysOpacityPct", 100)
    bgc = cfg.get("lottieBg", {})
    bg_show = bgc.get("show", True)
    bg_pct = bgc.get("opacityPct", 20)
    bg_hex = bgc.get("color", "#0EAE8A")

    # Largest top-level precomp = the rays burst.
    precomps = [l for l in data["layers"] if l.get("ty") == 0 and l.get("w")]
    rays = max(precomps, key=lambda l: l["w"] * l["h"])

    # Template fade envelope (taken BEFORE scaling) -> reused for the BG layer
    # so its timing/easing matches the content exactly.
    fade_template = copy.deepcopy(rays["ks"]["o"])
    fade_start, fade_end = detect_fade_window(data)

    # 1) Bake rays opacity.
    scale_opacity(rays["ks"]["o"], rays_pct / 100)

    # 2) Append the BG solid behind everything (last in array = backmost).
    if bg_show:
        bg_o = scale_opacity(copy.deepcopy(fade_template), bg_pct / 100)
        max_ind = max((l.get("ind", 0) for l in data["layers"]), default=0)
        bg_layer = {
            "ddd": 0, "ind": max_ind + 1, "ty": 1, "nm": "Lottie BG",
            "sr": 1,
            "ks": {
                "o": bg_o,
                "r": {"a": 0, "k": 0},
                "p": {"a": 0, "k": [0, 0, 0]},
                "a": {"a": 0, "k": [0, 0, 0]},
                "s": {"a": 0, "k": [100, 100, 100]},
            },
            "sw": w, "sh": h, "sc": "#" + bg_hex.lstrip("#").lower(),
            "ip": 0, "op": op, "st": 0, "bm": 0,
        }
        data["layers"].append(bg_layer)

    OUT.write_text(json.dumps(data, separators=(",", ":")))

    print(f"Wrote {OUT.relative_to(ROOT)}  ({OUT.stat().st_size/1024:.0f} KB)")
    print(f"Rays opacity baked to {rays_pct}%")
    if bg_show:
        print(f"BG solid {bg_hex} @ {bg_pct}% added behind, fading {fade_start}->{fade_end}")
    print(f"Content fade-out: frames {fade_start}->{fade_end}  ·  embed with loop disabled")


if __name__ == "__main__":
    main()
