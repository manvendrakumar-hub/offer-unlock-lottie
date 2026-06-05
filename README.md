# Offer Unlock — Lottie

A hand-finished Lottie for the "Lens Benefits Unlocked" offer reveal. A padlock
unlocks at center while a sunburst sweeps out and the headline rises in, over a
teal-tinted, blurred app screen — then the whole thing fades out.

- **Canvas:** 1080 × 810
- **Frame rate:** 60 fps
- **Duration:** 180 frames (3.00 s)
- **Headline font:** Plus Jakarta Sans ExtraBold, 64 px, `#0EAE8A`
- **Palette:** content `#0EAE8A` · rays `#C8F8EC` · BG tint `#0EAE8A` @ 20 %

---

## Visual layout

How the composition is stacked (front → back) and how it plays on the timeline.

### Layer stack (z-order)

```
   ┌──────────────────────────────────────────────────────────┐
   │  ▲ FRONT                                                   │
   │                                                            │
   │   ① 🔓 Lock + "Lens Benefits Unlocked"   (precomp · 100%)  │  ← lock icon + headline
   │        Plus Jakarta Sans ExtraBold 64px · #0EAE8A          │
   │                                                            │
   │   ② ✲ Sunburst rays                       (precomp · 32%)  │  ← radial wedges, #C8F8EC
   │                                                            │
   │   ③ ▦ Lottie BG tint                      (solid   · 20%)  │  ← full-canvas #0EAE8A
   │                                                            │
   │  ▼ BACK                                                    │
   └──────────────────────────────────────────────────────────┘
            (in production this sits over the live app screen)
```

Layer order in the JSON `layers[]` array — index `0` renders in front, the last
index renders at the back:

| # | Layer | Type | refId | Opacity | Notes |
|---|-------|------|-------|---------|-------|
| 0 | Lock + headline | precomp | `28` | 100 % | unlock icon + "Lens Benefits Unlocked" |
| 2 | Sunburst rays | precomp | `33` | 32 % | tuned down from 100 % |
| 6 | **Lottie BG** | solid | — | 20 % | `#0EAE8A`, full canvas, added on finalize |

(Indices 1, 3, 4, 5 are null layers used only as transform/animation parents.)

### Timeline

```
frame   0 ───────────────────────────────────────── 150 ──────── 180
time    0.0s                                          2.5s        3.0s
        │                                              │           │
lock +  │■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■│░░░░░░░░░░░│  100% → 0
text    │  unlock • headline rises in                  │  fade out │
        │                                              │           │
rays    │■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■│░░░░░░░░░░░│   32% → 0
        │  sunburst sweep                              │  fade out │
        │                                              │           │
BG tint │■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■│░░░░░░░░░░░│   20% → 0
        │  teal dim over app screen                    │  fade out │
        └──────────────────────────────────────────────┴───────────┘
                                                      everything fades together
```

Plays **once** (no loop) and ends fully faded out, revealing the app beneath.

---

## Files

```
Offer unlock Animation/
├── watermark.json              # raw Jitter export (input; has baked badge + meta tag)
├── offer-unlock-config.json    # approved tuning saved from the preview
├── lottie/
│   ├── offer-unlock.json        # clean master — watermark removed, untuned
│   └── offer-unlock-final.json  # SHIP THIS — rays 32%, BG tint baked, fades out
├── preview/
│   └── preview-offer-unlock.html  # portable preview/tuner (2 tabs + sliders)
├── source/figma/
│   ├── wip-background.png        # the app screen the Lottie plays over
│   └── final-output.png          # target reference
├── scripts/
│   ├── remove_watermark.py       # watermark.json  → lottie/offer-unlock.json
│   ├── finalize_lottie.py        # + config        → lottie/offer-unlock-final.json
│   └── build_preview.py          # builds the preview HTML
└── ref.mov                       # reference screen recording
```

## Use it

```js
// lottie-web
lottie.loadAnimation({
  container: el,
  renderer: 'svg',
  loop: false,                       // play once
  autoplay: true,
  path: 'offer-unlock-final.json',
});
```

```jsx
// lottie-react / lottie-react-native
<Lottie source={require('./offer-unlock-final.json')} loop={false} autoPlay />
```

> Looping is a **player** setting — it is not stored in the Lottie JSON. Embed
> with loop disabled so it plays once and ends on the faded-out frame.

## Rebuild from scratch

```bash
python3 scripts/remove_watermark.py     # clean master
python3 scripts/finalize_lottie.py      # bake approved config → final
python3 scripts/build_preview.py        # regenerate the preview
```

The pipeline is deterministic: `watermark.json` + `offer-unlock-config.json` always
reproduce `offer-unlock-final.json`.
