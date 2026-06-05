#!/usr/bin/env python3
"""Render label PNGs to match Figma spec:
- Plus Jakarta Sans ExtraBold (variable font, weight axis = 800)
- 45 px font, 60 px line height
- White text
- Drop shadow: 0px 3px 3px rgba(0,0,0,0.25), applied twice (Figma stacks two)
Rendered at 2x for retina; Lottie layer will scale to 50%.
"""
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
FONT_PATH = str(REPO_ROOT / "source" / "fonts" / "PlusJakartaSans-ExtraBold.ttf")
OUT_DIR = REPO_ROOT / "source" / "labels"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# 2x rendering. Figma spec is 45px font; we render at 90px and embed at half scale.
SCALE = 2
FONT_SIZE = 45 * SCALE          # 90
LINE_HEIGHT = 60 * SCALE        # 120 (extra padding for the shadow)
SHADOW_OFFSET_Y = 3 * SCALE     # 6
SHADOW_BLUR = 3 * SCALE         # 6
SHADOW_OPACITY = 0.25
SHADOW_LAYERS = 2               # Figma applies the same shadow twice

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


def render_label(text: str, out_path: Path):
    font = ImageFont.truetype(FONT_PATH, FONT_SIZE)
    # Variable font: pin weight to 800 (ExtraBold)
    try:
        font.set_variation_by_axes([800])
    except Exception:
        pass

    # Measure text
    tmp_img = Image.new("RGBA", (10, 10))
    tmp_draw = ImageDraw.Draw(tmp_img)
    bbox = tmp_draw.textbbox((0, 0), text, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]

    # Canvas size with padding for shadow blur
    pad = SHADOW_BLUR * 4
    canvas_w = text_w + pad * 2
    canvas_h = LINE_HEIGHT + pad * 2

    img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))

    # Center text inside canvas (account for bbox y offset)
    text_x = pad - bbox[0]
    text_y = pad + (LINE_HEIGHT - text_h) // 2 - bbox[1]

    # Build shadow on its own RGBA layer, blur, composite. Stack twice per Figma.
    for _ in range(SHADOW_LAYERS):
        shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(shadow)
        sdraw.text((text_x, text_y + SHADOW_OFFSET_Y), text, font=font,
                   fill=(0, 0, 0, int(255 * SHADOW_OPACITY)))
        shadow = shadow.filter(ImageFilter.GaussianBlur(radius=SHADOW_BLUR))
        img = Image.alpha_composite(img, shadow)

    # Foreground text in white on top
    draw = ImageDraw.Draw(img)
    draw.text((text_x, text_y), text, font=font, fill=(255, 255, 255, 255))

    img.save(out_path, "PNG")
    return canvas_w, canvas_h


def main():
    for stem, text in LABELS.items():
        out = OUT_DIR / f"{stem}_label.png"
        w, h = render_label(text, out)
        print(f"{out.name}: {w}x{h}  ({text!r})")


if __name__ == "__main__":
    main()
