"""The Neon Noon office staged like the street: a flat, side-on, side-scrolling view.

Same camera angle as outside (straight at the wall, looking slightly down so the floor
reads as a strip like the sidewalk), feet on the same screen line as on the street.
The room is one long wall you walk along: office door + coat rack on the far left,
files, the window and desk in the middle, bookshelf, couch, safe on the right.
The building around the room is drawn as a cut-away section (dollhouse style).

    python3 tools/concepts/make_office_side.py OUT_DIR
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(__file__))
import make_office_concepts as oc  # noqa: E402
import make_phone_concepts as m  # noqa: E402

C, Quad, box, Light = oc.C, oc.Quad, oc.box, oc.Light
H = 600
FEET_Y = 478                 # same line the detective walks on outside
WALK_Z = 0.75                # walking line, in front of the furniture
PX_PER_M = 100
PITCH = math.radians(13.5)
RW, RH, RD = 13.6, 3.5, 3.2
MARGIN = 0.4                 # cut wall shown past each end of the room
SW = int(round((RW + 2 * MARGIN) * PX_PER_M))

DESIGN = oc.D(seed=10, blinds_down=0.55, blinds_open=0.35, neon_power=3.4, wall="#3a2440", haze=1.6,
              size=(RW, RH, RD), window=(4.6, 7.0, 0.95, 2.85), desk=(4.95, 1.2), detective=(2.9, WALK_Z),
              ceiling_on=False, fan=False, client_chair=False, cabinets=0, shelf=False, coat_rack=False,
              rack_detail=(2.05, RD - 0.45), cork=(2.6, 4.0, 1.6, 2.45), rug=True, rug_col="#3a1620",
              vignette=False, exposure=1.4, sign_dx=0.3)


def fq(x0, y0, x1, y1, z, col, emit=False, **kw):
    """Flat quad on a plane facing the camera (-z)."""
    return Quad([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], C(col) if isinstance(col, str) else col, (0, 0, -1), emit=emit, **kw)


def side_office(d, _orig=oc.office):
    q, lights, neon_pos, window_poly, stripes, room = _orig(d)
    rng = np.random.default_rng(77)
    wall = C(d["wall"])
    Z = RD
    # wainscot: darker panelled lower wall + dado rail + crown moulding
    for a, b in ((0, d["window"][0] - 0.08), (d["window"][1] + 0.08, RW)):
        q.append(fq(a, 0.12, b, 0.95, Z - 0.01, wall * 0.62, layer=0))
        q += box(a, 0.93, Z - 0.04, b, 0.98, Z, wall * 0.9, faces="zY", layer=0)
        x = a + 0.15
        while x + 0.55 < b:
            q.append(fq(x, 0.25, x + 0.5, 0.82, Z - 0.012, wall * 0.52, layer=0))
            x += 0.65
    q += box(0, RH - 0.12, Z - 0.06, RW, RH, Z, wall * 1.15, faces="zy", layer=0)

    # ---- office door on the far left, seen from inside: frosted glass lit from the hall
    a, b = 0.55, 1.55
    case, door = C("#3a2216"), C("#4a2c1c")
    q += box(a - 0.12, 0, Z - 0.07, a, 2.37, Z, case * 1.2, faces="zxX")
    q += box(b, 0, Z - 0.07, b + 0.12, 2.37, Z, case * 1.2, faces="zxX")
    q += box(a - 0.16, 2.27, Z - 0.09, b + 0.16, 2.39, Z, case * 1.35, faces="zYy")
    q += box(a, 2.04, Z - 0.05, b, 2.1, Z, case * 1.2, faces="zy")
    q.append(fq(a, 2.1, b, 2.27, Z - 0.02, C("#e0d0a0") * 0.6, emit=True))           # transom
    q.append(fq(a, 0, b, 2.04, Z - 0.02, door))
    for ya, yb in ((0.15, 0.55), (0.62, 1.0)):
        q += box(a + 0.12, ya, Z - 0.045, b - 0.12, yb, Z - 0.02, door * 1.15, faces="zYy")
        q.append(fq(a + 0.16, ya + 0.04, b - 0.16, yb - 0.04, Z - 0.05, door * 0.82))
    q.append(fq(a + 0.1, 1.1, b - 0.1, 1.95, Z - 0.035, C("#d8d0b8") * 0.62, emit=True))
    for row, n_, h_ in ((1.62, 7, 0.1), (1.45, 12, 0.07)):                            # lettering, back to front
        w_ = (b - a - 0.3) / n_
        for i in range(n_):
            x = a + 0.15 + i * w_
            q.append(fq(x, row, x + w_ * 0.78, row + h_, Z - 0.04, C("#c89a30") * 0.85, emit=True))
    q.append(fq(a + 0.3, 1.28, b - 0.3, 1.33, Z - 0.04, C("#c89a30") * 0.7, emit=True))
    q += box(b - 0.16, 0.98, Z - 0.1, b - 0.09, 1.05, Z - 0.02, C("#d0a850"))           # brass knob
    q += box(a + 0.35, 0.84, Z - 0.03, b - 0.35, 0.88, Z - 0.02, C("#b09040"), faces="z")
    q.append(Quad([(a - 0.1, 0.004, Z - 0.9), (b + 0.1, 0.004, Z - 0.9), (b, 0.004, Z), (a, 0.004, Z)],
                  C("#e0c890") * 0.16, (0, 1, 0), emit=True))                            # hall light spill
    lights.append(Light(((a + b) / 2 + 0.4, 1.7, Z - 0.6), "#ffd8a0", 0.9, 1.3))

    # ---- filing cabinets under the corkboard, calendar beside it
    for k in range(2):
        x0, z0 = 2.62 + k * 0.6, Z - 0.55
        q += box(x0, 0, z0, x0 + 0.57, 1.35, Z, C("#4a5048"), faces="xXYz", front=C("#4a5048"))
        for j in range(4):
            y = 0.06 + j * 0.32
            q += box(x0 + 0.04, y, z0 - 0.02, x0 + 0.53, y + 0.28, z0, C("#5a6058"), faces="zY")
            q += box(x0 + 0.23, y + 0.2, z0 - 0.05, x0 + 0.34, y + 0.23, z0 - 0.02, C("#a0a0a0"), faces="zY")
            q += box(x0 + 0.2, y + 0.1, z0 - 0.025, x0 + 0.37, y + 0.15, z0 - 0.02, C("#d8d0b8"), faces="z")
    q += box(2.7, 1.35, Z - 0.45, 3.05, 1.39, Z - 0.1, C("#c8a060"))
    q += box(3.3, 1.35, Z - 0.4, 3.6, 1.56, Z - 0.15, C("#3a3a40"), top=C("#5a5a60"))      # radio
    q.append(fq(3.38, 1.41, 3.52, 1.5, Z - 0.405, C("#e0a040") * 0.8, emit=True))
    q.append(fq(4.1, 1.35, 4.45, 1.95, Z - 0.01, C("#d8ccb0")))                          # calendar
    for r_ in range(4):
        for c_ in range(4):
            if (r_ * 4 + c_) % 3 == 0:
                x, y = 4.14 + c_ * 0.08, 1.42 + r_ * 0.1
                q.append(fq(x, y, x + 0.05, y + 0.06, Z - 0.015, C("#a02020")))

    # ---- wall clock between window and bookshelf
    for k in range(12):
        a_ = k / 12 * 2 * math.pi
        cx, cy = 7.27 + math.sin(a_) * 0.17, 2.5 + math.cos(a_) * 0.17
        q.append(fq(cx - 0.025, cy - 0.025, cx + 0.025, cy + 0.025, Z - 0.02, C("#e8e0c8")))
    q.append(fq(7.255, 2.49, 7.285, 2.64, Z - 0.025, C("#111111")))
    q.append(fq(7.255, 2.49, 7.39, 2.52, Z - 0.025, C("#111111")))

    # ---- bookshelf against the back wall
    s0, s1, sz = 7.55, 8.8, Z - 0.38
    shelf = C(d["wood"]) * 0.7
    q += box(s0, 0, sz, s0 + 0.05, 2.25, Z, shelf, faces="zxX")
    q += box(s1 - 0.05, 0, sz, s1, 2.25, Z, shelf, faces="zxX")
    q.append(fq(s0, 0, s1, 2.25, Z - 0.01, shelf * 0.55))
    for j in range(5):
        y = 0.05 + j * 0.44
        q += box(s0, y, sz, s1, y + 0.04, Z, C(d["wood"]) * 0.9, faces="zY")
        x = s0 + 0.07
        while x < s1 - 0.12:
            bw = 0.04 + rng.random() * 0.06
            bh = 0.24 + rng.random() * 0.13
            bc = C(["#6a2020", "#203a5a", "#3a3a20", "#5a4a30", "#2a2a2a", "#702a50"][rng.integers(6)])
            if j < 4 and rng.random() < 0.86:
                lean = rng.random() < 0.08
                q += box(x, y + 0.04, sz + 0.03, x + bw, y + 0.04 + bh * (0.8 if lean else 1), Z - 0.04, bc, faces="zY")
            x += bw + 0.006
    q += box(s0 + 0.2, 2.29, sz + 0.05, s0 + 0.55, 2.47, Z - 0.05, C("#3a3022"))         # box of old cases
    q += box(s0 + 0.7, 2.29, sz + 0.08, s0 + 0.8, 2.6, Z - 0.1, C("#2a4a30"), top=C("#3a6a40"))   # bottle

    # ---- potted plant
    px, pz = 9.1, Z - 0.35
    q += box(px - 0.16, 0, pz - 0.16, px + 0.16, 0.36, pz + 0.16, C("#6a3a28"))
    for k in range(11):
        a_ = k * 0.57
        h_ = 0.8 + (k % 3) * 0.17
        q.append(Quad([(px, 0.36, pz), (px + math.cos(a_) * 0.38, h_, pz + math.sin(a_) * 0.2 - 0.05),
                       (px + math.cos(a_ + 0.22) * 0.38, h_ + 0.06, pz + math.sin(a_ + 0.22) * 0.2 - 0.05), (px, 0.42, pz)],
                      C("#2a5a30") * (0.8 + 0.1 * (k % 3)), (0, 0.5, -1)))

    # ---- leather couch, pictures above
    c0, c1 = 9.5, 11.35
    leather = C("#4a1e18")
    q += box(c0, 0.1, Z - 0.85, c1, 0.45, Z, leather, top=leather * 1.25)
    q += box(c0, 0.45, Z - 0.25, c1, 1.02, Z, leather * 0.9, faces="zYxX")
    q += box(c0 - 0.13, 0.1, Z - 0.88, c0, 0.7, Z, leather * 0.95)
    q += box(c1, 0.1, Z - 0.88, c1 + 0.13, 0.7, Z, leather * 0.95)
    for x in (c0 + 0.62, c0 + 1.24):
        q += box(x - 0.01, 0.45, Z - 0.85, x + 0.01, 0.47, Z - 0.25, leather * 0.6, faces="Y")
        q += box(x - 0.01, 0.47, Z - 0.26, x + 0.01, 1.0, Z - 0.25, leather * 0.6, faces="z")
    for x in (c0, c1 - 0.06):
        q += box(x, 0, Z - 0.84, x + 0.06, 0.1, Z - 0.78, C("#1a1010"))
    q += box(c0 + 0.2, 0.45, Z - 0.6, c0 + 0.7, 0.47, Z - 0.3, C("#d8d0b8"))             # newspaper
    for x0, x1, y0, y1, c in ((c0 + 0.15, c0 + 0.75, 1.45, 1.95, "#c8b898"), (c0 + 0.95, c0 + 1.5, 1.35, 2.05, "#5a6a7a"),
                              (c0 + 1.62, c0 + 1.85, 1.6, 1.9, "#8a6a4a")):
        q += box(x0, y0, Z - 0.04, x1, y1, Z, C("#2a1a10"), faces="z")
        q.append(fq(x0 + 0.05, y0 + 0.05, x1 - 0.05, y1 - 0.05, Z - 0.045, C(c)))

    # ---- floor lamp
    lx, lz = 11.68, Z - 0.4
    q += box(lx - 0.13, 0, lz - 0.13, lx + 0.13, 0.03, lz + 0.13, C("#222222"))
    q += box(lx - 0.02, 0.03, lz - 0.02, lx + 0.02, 1.55, lz + 0.02, C("#2a2a2a"))
    q += box(lx - 0.22, 1.55, lz - 0.22, lx + 0.22, 1.86, lz + 0.22, C("#c89a50"), top=C("#ffdca0"))
    q.append(fq(lx - 0.2, 1.57, lx + 0.2, 1.84, lz - 0.225, C("#e8b870") * 0.85, emit=True))
    lights.append(Light((lx, 1.45, lz - 0.3), "#ffc070", 1.4, 1.7))
    # ---- a kitchenette at the right end: he lives here
    k0 = 12.0
    cream = C("#c8bc98")
    q += box(k0, 0, Z - 0.62, k0 + 0.6, 1.42, Z - 0.02, cream * 0.9, front=cream, top=cream * 1.1)   # old round-shouldered fridge
    q += box(k0 + 0.02, 1.0, Z - 0.63, k0 + 0.58, 1.02, Z - 0.62, cream * 0.6, faces="z")          # freezer door seam
    q += box(k0 + 0.48, 1.08, Z - 0.66, k0 + 0.53, 1.3, Z - 0.62, C("#a0a0a0"), faces="zx")      # handles
    q += box(k0 + 0.48, 0.55, Z - 0.66, k0 + 0.53, 0.9, Z - 0.62, C("#a0a0a0"), faces="zx")
    q.append(fq(k0 + 0.05, 0.05, k0 + 0.3, 0.22, Z - 0.625, C("#6a4a2a") * 0.8))                 # rust at the foot
    q.append(fq(k0 + 0.12, 0.62, k0 + 0.24, 0.76, Z - 0.625, C("#e8e0c0")))                      # a note under a magnet
    q.append(fq(k0 + 0.16, 0.76, k0 + 0.2, 0.79, Z - 0.626, C("#c02020")))
    c0k, c1k = k0 + 0.66, RW - 0.05
    q += box(c0k, 0, Z - 0.58, c1k, 0.88, Z - 0.02, C("#4a3a2c"), front=C("#54402e"), top=C("#7a6a58"))   # counter
    q += box(c0k + 0.05, 0.08, Z - 0.59, (c0k + c1k) / 2 - 0.02, 0.8, Z - 0.58, C("#3e3024"), faces="z")  # cupboard doors
    q += box((c0k + c1k) / 2 + 0.02, 0.08, Z - 0.59, c1k - 0.05, 0.8, Z - 0.58, C("#3e3024"), faces="z")
    q += box(c0k + 0.42, 0.06, Z - 0.6, (c0k + c1k) / 2 - 0.02, 0.4, Z - 0.59, C("#2a2018"), faces="z")  # one door hanging off
    q += box(c0k + 0.08, 0.88, Z - 0.48, c0k + 0.55, 0.95, Z - 0.12, C("#262626"), top=C("#303030"))  # two-ring hot plate
    for bx, hot in ((c0k + 0.2, True), (c0k + 0.43, False)):
        if hot:                                                    # one ring left on, glowing dull orange
            q += box(bx - 0.08, 0.95, Z - 0.38, bx + 0.08, 0.96, Z - 0.22, C("#ff5020") * 0.45, faces="Y", emit=True)
        else:
            q += box(bx - 0.08, 0.95, Z - 0.38, bx + 0.08, 0.96, Z - 0.22, C("#101010"), faces="Y")
    q += box(c0k + 0.33, 0.96, Z - 0.36, c0k + 0.52, 1.14, Z - 0.22, C("#8a8a90"), top=C("#a0a0a8"))   # dented kettle
    q += box(c0k + 0.52, 1.06, Z - 0.3, c0k + 0.58, 1.09, Z - 0.27, C("#8a8a90"))
    q += box(c0k + 0.06, 0.96, Z - 0.34, c0k + 0.3, 1.0, Z - 0.2, C("#2a2a2e"))                    # frying pan
    q += box(c0k - 0.12, 0.98, Z - 0.28, c0k + 0.06, 1.0, Z - 0.26, C("#2a2a2e"))
    for i, (mx, col) in enumerate(((c1k - 0.5, "#e8e0d0"), (c1k - 0.38, "#7a2a2a"), (c1k - 0.26, "#e8e0d0"))):   # dirty mugs
        q += box(mx, 0.88, Z - 0.4 + i * 0.05, mx + 0.08, 0.98, Z - 0.32 + i * 0.05, C(col))
    q += box(c1k - 0.2, 0.88, Z - 0.5, c1k - 0.08, 1.08, Z - 0.38, C("#b03020"), top=C("#d0d0d0"))    # coffee can
    q += box(c0k, 1.55, Z - 0.28, c1k, 1.58, Z - 0.02, C("#5a4630"), top=C("#6a5638"))             # shelf
    for i, (x, h, col) in enumerate(((c0k + 0.1, 0.18, "#a03020"), (c0k + 0.25, 0.18, "#a03020"), (c0k + 0.42, 0.22, "#d0c070"),
                                     (c0k + 0.62, 0.14, "#e0e0e0"), (c0k + 0.78, 0.26, "#3a5a30"))):    # cans, salt, a bottle
        q += box(x, 1.58, Z - 0.22, x + 0.1, 1.58 + h, Z - 0.1, C(col), top=C(col) * 1.2)
    q.append(fq(c0k + 0.1, 0.92, c1k - 0.05, 1.5, Z - 0.008, C("#8a8070") * 0.7))                   # greasy splash-back tiles
    for ty in (1.06, 1.2, 1.34):
        q.append(fq(c0k + 0.1, ty, c1k - 0.05, ty + 0.01, Z - 0.009, C("#4a4438")))
    # ---- signs of living here: a pillow and a blanket on the couch, bottles, takeout
    q += box(c1 - 0.55, 0.45, Z - 0.75, c1 - 0.08, 0.62, Z - 0.3, C("#b8b0a0"), top=C("#d0c8b8"))   # pillow
    q += box(c0 + 0.1, 0.45, Z - 0.88, c1 - 0.6, 0.5, Z - 0.28, C("#3a4a3a"), top=C("#4a5a48"))     # blanket
    q += box(c0 + 0.4, 0.15, Z - 0.9, c0 + 1.0, 0.5, Z - 0.87, C("#3a4a3a") * 0.85, faces="z")      # hanging over the edge
    for bx in (c1 + 0.2, c1 + 0.32, c0 - 0.35):                                                    # empty bottles on the floor
        q += box(bx, 0, Z - 1.05, bx + 0.07, 0.26, Z - 0.98, C("#2a4a20"), top=C("#4a7a30"))
    q += box(c0 - 0.6, 0, Z - 0.95, c0 - 0.35, 0.12, Z - 0.75, C("#e8e0c8"), top=C("#f0e8d0"))       # takeout cartons
    q += box(c0 - 0.55, 0.12, Z - 0.92, c0 - 0.38, 0.2, Z - 0.78, C("#e8e0c8"), top=C("#c04030"))
    # ---- the room's gone to seed: water stains, peeling paper, a crack in the plaster
    for (sx, sy, w, h) in ((1.9, 2.6, 0.9, 0.7), (6.3, 2.9, 1.3, 0.5), (8.4, 2.4, 0.6, 0.9), (11.2, 2.7, 1.1, 0.6)):
        for k in range(5):
            f = 1 - k * 0.18
            q.append(fq(sx + w * (1 - f) / 2, sy + h * (1 - f), sx + w * (1 + f) / 2, sy + h, Z - 0.013 + k * 0.0005,
                        wall * (0.72 - 0.06 * k) + C("#2a2010") * 0.15 * k, layer=0))
        q.append(fq(sx, sy + h - 0.03, sx + w, sy + h, Z - 0.016, wall * 0.4, layer=0))            # tide line
    for (px_, py_, w, h) in ((3.4, 2.2, 0.35, 0.8), (7.6, 1.6, 0.25, 0.5), (10.9, 1.2, 0.3, 0.6)):
        q.append(fq(px_, py_, px_ + w, py_ + h, Z - 0.014, C("#8a7a6a") * 0.75, layer=0))           # paper torn away to the plaster
        q.append(fq(px_ - 0.02, py_ + h, px_ + w + 0.06, py_ + h + 0.05, Z - 0.02, wall * 1.1))      # the curl
        q.append(fq(px_, py_ - 0.02, px_ + w, py_, Z - 0.014, wall * 0.5, layer=0))
    for i in range(7):                                                                              # crack running down
        cxk = 8.9 + 0.08 * math.sin(i * 1.7) + i * 0.03
        q.append(fq(cxk, 3.3 - i * 0.18, cxk + 0.012, 3.3 - (i - 1) * 0.18, Z - 0.017, wall * 0.35, layer=0))
    return q, lights, neon_pos, window_poly, stripes, room


def brick(img, x0, x1, y0, y1, base, fade_to=None, rng=None):
    x0, x1, y0, y1 = max(0, int(x0)), min(img.shape[1], int(x1)), max(0, int(y0)), min(H, int(y1))
    if x1 <= x0 or y1 <= y0:
        return
    ys, xs = np.mgrid[y0:y1, x0:x1]
    row = ys // 7
    off = (row % 2) * 8
    mortar = ((ys % 7) == 0) | (((xs + off) % 16) == 0)
    noise = 0.85 + 0.3 * rng.random((y1 - y0, x1 - x0))
    tone = 0.9 + 0.2 * ((((xs + off) // 16) * 7 + row * 13) % 5) / 4
    col = np.asarray(base, float)[None, None, :] * (noise * tone)[..., None]
    col[mortar] = np.asarray(base, float) * 0.45
    if fade_to is not None:
        t = ((ys - y0) / max(1, y1 - y0))[..., None]
        k = t if fade_to == "up" else 1 - t
        col *= 0.25 + 0.75 * k
    img[y0:y1, x0:x1] = col


def paint_cutaway(img, cam, rng):
    """The building around the room, cut open: slab above, floor joists below, brick at the ends."""
    P = lambda p: cam.project(cam.to_cam(np.asarray(p, float)))  # noqa: E731
    top = int(round(P((0, RH, RD))[1]))
    front = int(round(P((0, 0, 0))[1]))
    xl = int(round(P((0, 0, 0))[0]))
    xr = int(round(P((RW, 0, 0))[0]))
    Wd = img.shape[1]
    # upstairs: dark brick fading into the dark, a slab with a pipe in it
    brick(img, 0, Wd, 0, top - 30, (34, 22, 30), fade_to="up", rng=rng)
    img[top - 30:top] = np.array([48, 44, 54], float) * (0.85 + 0.2 * rng.random((30, Wd, 1)))
    img[top - 30:top - 28] = (82, 76, 88)
    img[top - 3:top] = (24, 20, 28)
    for x in range(0, Wd, 24):                                   # rebar dots in the slab
        img[top - 16:top - 14, x + 6:x + 8] = (28, 24, 30)
    img[top - 26:top - 20] = (60, 52, 46)                        # heating pipe through the slab
    img[top - 25] = (92, 80, 66)
    # below the floor: board edge, joists, the dark shop downstairs
    img[front:front + 5] = (96, 60, 38)
    img[front + 5:front + 6] = (40, 24, 18)
    img[front + 6:front + 30] = (26, 18, 18)
    for x in range(-((xl) % 30), Wd, 30):
        x = max(0, x)
        img[front + 6:front + 30, x:x + 12] = (70, 44, 30)
        img[front + 6:front + 8, x:x + 12] = (96, 62, 40)
    img[front + 30:front + 36] = (44, 38, 50)
    brick(img, 0, Wd, front + 36, H, (34, 22, 30), fade_to="down", rng=rng)
    # cut walls at both ends
    for a, b in ((0, xl), (xr, Wd)):
        brick(img, a, b, top - 30, front + 36, (64, 34, 30), rng=rng)
        edge = b - 2 if a == 0 else a
        img[top - 30:front + 36, edge:edge + 2] = (100, 64, 56)
    return img


def make_camera():
    tx = RW / 2
    tgt = np.array([tx, 1.2, WALK_Z])
    pos = tgt + 30 * np.array([0, math.sin(PITCH), -math.cos(PITCH)])
    cam = oc.Camera(pos, tgt, ortho=H / PX_PER_M, center=(0.5, 0.5))
    y = cam.project(cam.to_cam(np.array([tx, 0, WALK_Z])))[1]
    return dict(pos=tuple(pos), target=tuple(tgt), ortho=H / PX_PER_M, center=(0.5, 0.5 + (FEET_Y - y) / H))


def render_strip():
    oc.W = m.W = SW
    m.YY, m.XX = np.mgrid[0:H, 0:SW]
    oc.office = side_office
    d = dict(DESIGN, paint=paint_cutaway)
    return Image.fromarray(oc.render(d, make_camera(), seed=900))


VIEWS = [(0.25, "Office door & coat rack"), (2.45, "Files & corkboard"), (4.45, "Window & desk"),
         (7.2, "Clock & bookshelf"), (9.3, "Couch"), (RW + 2 * MARGIN - 2.7, "Kitchenette")]


def main(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    strip = render_strip()
    strip.resize((SW * 4, H * 4), Image.NEAREST).save(os.path.join(out_dir, "office-side-full.png"))
    print("strip", strip.size)
    # one phone screen per stop along the wall, as you'd see it walking right
    phones = []
    for x_m, name in VIEWS:
        x = int(round(x_m * PX_PER_M))
        scr = strip.crop((x, 0, x + 270, H))
        phones.append((m.phone(scr.resize((540, 1200), Image.NEAREST), name, ""), name))
    pw, ph = phones[0][0].size
    pad, title_h, lab = 40, 150, 70
    big = strip.resize((SW * 2 // 1, H * 2), Image.NEAREST)
    scale = (len(phones) * (pw + pad) - pad) / big.width
    big = strip.resize((int(SW * 2 * scale), int(H * 2 * scale)), Image.NEAREST)
    sheet_w = pad * 2 + len(phones) * (pw + pad) - pad
    sheet = Image.new("RGB", (sheet_w, title_h + big.height + pad + ph + lab + pad), (12, 12, 14))
    d = ImageDraw.Draw(sheet)
    ft = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 64)
    fs = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 26)
    fn = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 30)
    d.text((pad, 30), "CASEFILE  -  the office, side-on like the street (Neon Noon)", font=ft, fill=(230, 220, 200))
    d.text((pad + 4, 108), "Top: the whole room as one strip you walk along. Bottom: what a phone shows at each stop, "
           "same camera angle and feet line as outside.", font=fs, fill=(150, 150, 150))
    sheet.paste(big, (pad, title_h))
    y = title_h + big.height + pad
    for i, (ph_img, name) in enumerate(phones):
        x = pad + i * (pw + pad)
        sheet.paste(ph_img, (x, y), ph_img)
        d.text((x + 10, y + ph + 12), name, font=fn, fill=(235, 225, 205))
    sheet.save(os.path.join(out_dir, "office-side.png"))
    print("sheet", sheet.size)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "office_side")
