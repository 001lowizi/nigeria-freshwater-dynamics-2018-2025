"""Six date-specific views per original Task 37 site, ordered by neutral ID."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from pilot.processing.task39_frame import OUT

SIZE = 180
METRES = 1080
STEP = 185
LABEL = 116
PITCH = 184
NAVY, TEAL = "#132e40", "#006d72"


@lru_cache(maxsize=12)
def _font(size, bold=False):
    for font in (("arialbd.ttf", "DejaVuSans-Bold.ttf") if bold else ("arial.ttf", "DejaVuSans.ttf")):
        try:
            return ImageFont.truetype(font, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def _chip(view, point):
    if view is None:
        chip = Image.new("RGB", (SIZE, SIZE), "#e9eff1")
        draw = ImageDraw.Draw(chip)
        draw.multiline_text((SIZE / 2, SIZE / 2), "No Tier 1 date\npasses at centre", align="center",
                            anchor="mm", font=_font(14), fill="#4a6174", spacing=4)
        return chip
    x, y = ~view.affine * point
    k = METRES / SIZE / view.affine.a
    chip = view.image.transform((SIZE, SIZE), Image.Transform.AFFINE,
                                (k, 0, x - SIZE * k / 2, 0, k, y - SIZE * k / 2),
                                resample=Image.Resampling.NEAREST)
    draw = ImageDraw.Draw(chip)
    mid = SIZE // 2
    for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        segment = (mid + 5 * dx, mid + 5 * dy, mid + 13 * dx, mid + 13 * dy)
        draw.line(segment, fill="#1c2531", width=3)
        draw.line(segment, fill="#ffe744", width=1)
    return chip


def write_panels(sites, views, directory: Path = OUT / "panels") -> None:
    directory.mkdir(parents=True, exist_ok=True)
    originals = sorted((s for s in sites if s["arm"] == "legacy"), key=lambda s: s["t38_review_id"])
    for offset in range(0, len(originals), 10):
        index = offset // 10 + 1
        page = Image.new("RGB", (LABEL + STEP * 6 + 9, 1980), "white")
        text = ImageDraw.Draw(page)
        text.text((12, 10), "OBUBRA   /   2018     •     INDEPENDENT IMAGE REVIEW", fill=TEAL, font=_font(16, True))
        text.text((page.width - 16, 10), f"PLATE   {index:02d}   /   15", anchor="ra", fill=TEAL, font=_font(16, True))
        text.text((12, 36), "North up   ·   1.08 km per view   ·   yellow reticle = original centre   ·   hatching = masked or missing   ·   dates are month-day",
                  font=_font(15), fill=NAVY)
        for j, heading in enumerate(("Mar 20  /  5 m pan", "Mar 20  /  10 m NIR", "Jan 25  /  15 m pan",
                                     "Dry T1  /  30 m", "Wet T1  /  30 m", "Aug  /  25 m L-band")):
            text.text((LABEL + j * STEP + SIZE / 2, 70), heading, anchor="mm", font=_font(15, True), fill=NAVY)
        for i, row in enumerate(originals[offset:offset + 10]):
            y = 86 + i * PITCH
            text.text((11, y + 11), row["t38_review_id"], font=_font(19, True), fill=NAVY)
            text.text((11, y + 38), row["blind_id"], font=_font(14), fill=TEAL)
            items = ["CB5", "CB10", "P0125", row["dry_display"], row["wet_display"], "ALOS"]
            for j, key in enumerate(items):
                chip = _chip(views.get(key), (row["utm32n_e"], row["utm32n_n"]))
                page.paste(chip, (LABEL + j * STEP, y))
            for j, (name, key) in enumerate(zip(("Dry", "Wet", "L"), items[3:])):
                capture = row["palsar_capture_date"] if key == "ALOS" else views[key].capture if key else ""
                text.text((11, y + 73 + 20 * j), f"{name}   {capture[5:] or '—'}", font=_font(14), fill=NAVY)
            text.line((13, y + 152, 63, y + 152), fill=NAVY, width=3)
            text.text((13, y + 157), "300 m", font=_font(12), fill=NAVY)
        text.text((12, 1933), "INPE CBERS-4 (CC BY 4.0; local translation)   ·   USGS Landsat 7/8   ·   PALSAR-2 © JAXA/EORC   ·   UTM 32N   ·   Display only",
                  font=_font(14, True), fill=NAVY)
        text.text((12, 1956), "NIR / red / green   ·   Landsat: SWIR / NIR / red   ·   Radar: HH / HV / difference   ·   Inspect clouds, bars and registration before interpreting.",
                  font=_font(14), fill=TEAL)
        page.save(directory / f"plate_{index:02d}.jpg", quality=91, optimize=True, subsampling=0)
