"""Cut the NASA Sun and Moon photos out of their black space backgrounds -> transparent PNG discs.

Input : assets/source/sun_nasa_sdo_original.jpg, assets/source/moon_nasa_original.jpg (public domain, NASA)
Output: assets/sun_nasa_sdo.png, assets/moon_nasa.png  (square, disc only, soft anti-aliased edge)
"""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "..", "assets")
SRC = os.path.join(ASSETS, "source")
SS = 4  # supersampling for a smooth circular edge


def cut_disc(src, out, channel_thresh, shrink_px, size=1000):
    im = Image.open(src).convert("RGB")
    a = np.asarray(im).astype(np.int32)
    lum = a.max(axis=2)
    mask = lum > channel_thresh
    ys, xs = np.where(mask)
    # robust bounding box of the bright disc (ignore stray pixels)
    x0, x1 = np.percentile(xs, [0.2, 99.8]); y0, y1 = np.percentile(ys, [0.2, 99.8])
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    r = ((x1 - x0) + (y1 - y0)) / 4 - shrink_px
    pad = 2
    box = (int(cx - r - pad), int(cy - r - pad), int(cx + r + pad), int(cy + r + pad))
    sq = im.crop(box).convert("RGBA")
    w, h = sq.size
    m = Image.new("L", (w * SS, h * SS), 0)
    cxm, cym = w * SS / 2, h * SS / 2
    ImageDraw.Draw(m).ellipse([cxm - r * SS, cym - r * SS, cxm + r * SS, cym + r * SS], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(0.8 * SS)).resize((w, h), Image.LANCZOS)
    sq.putalpha(m)
    side = max(w, h)
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(sq, ((side - w) // 2, (side - h) // 2))
    sq = canvas.resize((size, size), Image.LANCZOS)
    sq.save(out)
    print(os.path.basename(out), "disc centre", (round(cx), round(cy)), "radius", round(r))


if __name__ == "__main__":
    cut_disc(os.path.join(SRC, "sun_nasa_sdo_original.jpg"), os.path.join(ASSETS, "sun_nasa_sdo.png"), channel_thresh=150, shrink_px=3)
    cut_disc(os.path.join(SRC, "moon_nasa_original.jpg"), os.path.join(ASSETS, "moon_nasa.png"), channel_thresh=35, shrink_px=2)
