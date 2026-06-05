#!/usr/bin/env python3
"""
Produce a clean Lottie from the Jitter export.

The "jitter.video" badge is baked into the export as a small precomp drawn with
vector shapes (a near-black rounded rect + white letterform paths), so a text
search for "jitter" does NOT find it. We identify it structurally and drop it.

What gets removed:
  - the top-level badge layer (smallest precomp; its precomp contains the
    dark ~#1a1719 rounded-rect fill that is the black pill)
  - the null that existed only to position the badge
  - any assets left unused afterwards
  - the meta.g = "https://jitter.video" generator tag

Input : watermark.json
Output: lottie/offer-unlock.json
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "watermark.json"
OUT = ROOT / "lottie" / "offer-unlock.json"

# The dark pill fill of the Jitter badge (normalized RGBA, ~#1a171c).
DARK_PILL = [0.1, 0.09, 0.11]


def fills_in(shapes):
    """Yield every fill color array found anywhere under a shapes list."""
    for it in shapes or []:
        if it.get("ty") == "fl":
            k = it.get("c", {}).get("k")
            if isinstance(k, list):
                yield k
        if it.get("ty") == "gr" and "it" in it:
            yield from fills_in(it["it"])


def precomp_has_dark_pill(data, ref_id):
    by_id = {str(a["id"]): a for a in data["assets"]}
    seen = set()
    stack = [str(ref_id)]
    while stack:
        rid = stack.pop()
        if rid in seen:
            continue
        seen.add(rid)
        a = by_id.get(rid)
        if not a or "layers" not in a:
            continue
        for l in a["layers"]:
            for c in fills_in(l.get("shapes")):
                if len(c) >= 3 and all(abs(c[i] - DARK_PILL[i]) < 0.04 for i in range(3)):
                    return True
            if l.get("refId") is not None:
                stack.append(str(l["refId"]))
    return False


def used_asset_ids(data):
    by_id = {str(a["id"]): a for a in data["assets"]}
    used = set()
    stack = [str(l["refId"]) for l in data["layers"] if l.get("refId") is not None]
    while stack:
        rid = stack.pop()
        if rid in used:
            continue
        used.add(rid)
        a = by_id.get(rid)
        if a and "layers" in a:
            for l in a["layers"]:
                if l.get("refId") is not None:
                    stack.append(str(l["refId"]))
    return used


def main() -> None:
    data = json.loads(SRC.read_text())
    layers = data["layers"]

    # Candidate badge = smallest top-level precomp whose precomp tree contains
    # the dark pill fill. (In this file: refId 9, 148x41, bottom-right.)
    precomps = [l for l in layers if l.get("ty") == 0 and l.get("w")]
    candidates = [l for l in precomps if precomp_has_dark_pill(data, l["refId"])]
    if not candidates:
        raise SystemExit("No Jitter badge layer found — file may already be clean.")
    badge = min(candidates, key=lambda l: l["w"] * l["h"])
    badge_ind = badge.get("ind")
    badge_pos = badge.get("ks", {}).get("p", {}).get("k")

    # Remove the badge layer.
    layers.remove(badge)

    # Remove the null that was only the badge's positioning parent.
    parent_ind = badge.get("parent")
    removed_null = None
    if parent_ind is not None:
        still_used = any(l.get("parent") == parent_ind for l in layers)
        if not still_used:
            for l in list(layers):
                if (l.get("ind") == parent_ind and l.get("ty") == 3
                        and l.get("refId") is None and not l.get("shapes")):
                    layers.remove(l)
                    removed_null = parent_ind
                    break

    # Prune assets left unused.
    keep = used_asset_ids(data)
    before = len(data["assets"])
    data["assets"] = [a for a in data["assets"] if str(a["id"]) in keep]
    pruned = before - len(data["assets"])

    # Strip the Jitter generator metadata tag.
    removed_meta = None
    if isinstance(data.get("meta"), dict) and "g" in data["meta"]:
        removed_meta = data["meta"].pop("g")
        if not data["meta"]:
            data.pop("meta")

    OUT.write_text(json.dumps(data, separators=(",", ":")))

    print(f"Removed badge layer ind={badge_ind} (refId={badge['refId']}) "
          f"size {badge['w']}x{badge['h']} pos={badge_pos}")
    if removed_null is not None:
        print(f"Removed orphaned positioning null ind={removed_null}")
    print(f"Pruned {pruned} now-unused asset(s); {len(data['assets'])} remain")
    if removed_meta:
        print(f"Stripped meta.g = {removed_meta!r}")
    print(f"Wrote {OUT.relative_to(ROOT)}  ({OUT.stat().st_size/1024:.0f} KB)")


if __name__ == "__main__":
    main()
