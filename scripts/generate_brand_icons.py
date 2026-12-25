#!/usr/bin/env python3
"""Generate the Home Assistant brand icons for sonoff_power_refresh.

Draws at 1024x1024 and downscales with LANCZOS so the 256px and 512px
variants share the same crisp design. Deterministic and idempotent.
"""

from pathlib import Path

from PIL import Image, ImageDraw

BRAND_DIR = Path(__file__).resolve().parent.parent / "custom_components" / "sonoff_power_refresh" / "brand"

# (bg, cloud, arrow) colours for light and dark mode.
THEMES = {
    "light": ((59, 92, 246, 255), (255, 255, 255, 255), (59, 92, 246, 255)),
    "dark": ((16, 30, 58, 255), (255, 255, 255, 255), (125, 170, 255, 255)),
}


def _arrowhead(draw, cx, cy, radius, angle_deg, color, size):
    """Draw a triangular arrowhead pointing tangentially at angle_deg."""
    import math

    tip_angle = math.radians(angle_deg)
    # Tangent direction for clockwise motion at this point on the circle.
    dx = math.cos(tip_angle)
    dy = math.sin(tip_angle)
    tx, ty = -dy, dx  # clockwise tangent
    tip = (cx + radius * dx, cy + radius * dy)
    back = (tip[0] - size * tx, tip[1] - size * ty)
    perp = (-ty, tx)
    p1 = (back[0] + size * 0.55 * perp[0], back[1] + size * 0.55 * perp[1])
    p2 = (back[0] - size * 0.55 * perp[0], back[1] - size * 0.55 * perp[1])
    draw.polygon([tip, p1, p2], fill=color)


def draw_icon(theme):
    bg, cloud, arrow = THEMES[theme]
    size = 1024
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Rounded-square tile with corner radius ~22% of the tile.
    d.rounded_rectangle((0, 0, size, size), radius=int(size * 0.22), fill=bg)

    # Cloud: union of three overlapping circles plus a base ellipse.
    d.ellipse((int(size * 0.16), int(size * 0.42), int(size * 0.52), int(size * 0.78)), fill=cloud)
    d.ellipse((int(size * 0.34), int(size * 0.28), int(size * 0.72), int(size * 0.62)), fill=cloud)
    d.ellipse((int(size * 0.58), int(size * 0.40), int(size * 0.84), int(size * 0.70)), fill=cloud)
    d.rectangle((int(size * 0.16), int(size * 0.55), int(size * 0.84), int(size * 0.78)), fill=cloud)

    # Refresh arrows: two arcs of a circle centred in the cloud.
    cx, cy = int(size * 0.50), int(size * 0.52)
    radius = int(size * 0.20)
    width = int(size * 0.045)
    # Upper arc, from ~200° to ~20° (clockwise), with arrowhead at the end.
    d.arc((cx - radius, cy - radius, cx + radius, cy + radius),
           start=200, end=20, fill=arrow, width=width)
    _arrowhead(d, cx, cy, radius, 20, arrow, int(size * 0.09))
    # Lower arc, from ~340° to ~160° (clockwise), with arrowhead at the end.
    d.arc((cx - radius, cy - radius, cx + radius, cy + radius),
           start=340, end=160, fill=arrow, width=width)
    _arrowhead(d, cx, cy, radius, 160, arrow, int(size * 0.09))
    return img


def main():
    BRAND_DIR.mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        master = draw_icon(theme)
        stem = "" if theme == "light" else "dark_"
        master.resize((512, 512), Image.LANCZOS).save(BRAND_DIR / f"{stem}icon@2x.png")
        master.resize((256, 256), Image.LANCZOS).save(BRAND_DIR / f"{stem}icon.png")
        print(f"{theme}: {stem}icon.png (256x256), {stem}icon@2x.png (512x512)")


if __name__ == "__main__":
    main()