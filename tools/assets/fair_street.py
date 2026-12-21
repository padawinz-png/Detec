"""Preview render: the fairground street, in the same engine and palette as the main street.

    python3 tools/assets/fair_street.py OUT.png [seed]

Bottom up: road, sidewalk (stalls along it), the fair itself (ferris wheel, carousel, big top, drop tower),
sky. Writes a 1080x600 game-pixel scene scaled 2x.
"""
import math
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(__file__))
import make_game_assets as g  # noqa: E402

m, v, C = g.m, g.v, g.m.C
WORLD_W = g.WORLD_W
WT, CT = m.WALK_TOP, m.CURB_TOP
BULBS = ["#ff2aa0", "#2ae0ff", "#ffe02a", "#ff5a2a", "#9a5cff"]
IRON = (22, 22, 28)
STEEL = (120, 126, 156)


def bulb(cv, x, y, col, k=1.0, glow=0):
    cv.p(x, y, C(col) * k, layer="emi")
    cv.p(x, y, C(col))
    if glow:
        cv.light(x, y, col, glow, 0.25)


def ferris_wheel(cv, cx, cy, R):
    cv.r(cx - 3, cy, cx + 4, WT, STEEL)
    for s in (-1, 1):                                       # A-frame legs
        for off in (0, 1, 2, 3):
            v.line(cv, cx + s * 2 + off, cy, cx + s * (R * 0.55) + off, WT, STEEL, occ=True)
    v.line(cv, cx - R * 0.45, WT - 36, cx + R * 0.45, WT - 36, STEEL, occ=True)
    n = 20
    for k in range(n):                                      # spokes
        a = 2 * math.pi * k / n
        v.line(cv, cx, cy, cx + R * math.cos(a), cy + R * math.sin(a), (96, 100, 128), occ=True)
    for ring, wd in ((R, 3), (R * 0.62, 2)):
        for t in range(int(ring * 9)):
            a = t / ring
            for w_ in range(wd):
                rr = ring + w_ - wd // 2
                xx_, yy_ = int(cx + rr * math.cos(a)), int(cy + rr * math.sin(a))
                cv.p(xx_, yy_, STEEL)
                cv.p(xx_, yy_, (70, 74, 100), 0.5, layer="emi")
                cv.occ[yy_, xx_] = True
    for t in range(int(R * 3.2)):                           # bulbs along the rim
        a = t / (R * 0.5)
        if t % 3 == 0:
            col = BULBS[(t // 3) % 3]
            bulb(cv, int(cx + (R + 2) * math.cos(a)), int(cy + (R + 2) * math.sin(a)), col)
    for k in range(n):                                      # spoke lights, chasing colours
        a = 2 * math.pi * k / n
        for rr in range(14, int(R * 0.62), 12):
            bulb(cv, int(cx + rr * math.cos(a)), int(cy + rr * math.sin(a)), BULBS[(k + rr // 12) % 3], 0.8)
    cars = [BULBS[0], BULBS[1], BULBS[2], BULBS[3], BULBS[4]]
    for k in range(16):                                     # gondolas stay upright
        a = 2 * math.pi * k / 16
        gx, gy = int(cx + R * math.cos(a)), int(cy + R * math.sin(a))
        cv.r(gx, gy, gx + 1, gy + 5, IRON)
        col = cars[k % 5]
        cv.r(gx - 5, gy + 5, gx + 6, gy + 14, C(col) * 0.55)
        cv.r(gx - 5, gy + 5, gx + 6, gy + 7, C(col) * 0.9)
        cv.r(gx - 4, gy + 8, gx + 5, gy + 12, (255, 220, 150), 0.7, layer="emi")
        cv.occ[gy:gy + 15, gx - 6:gx + 7] = True
    cv.r(cx - 6, cy - 6, cx + 7, cy + 7, IRON)
    for yy in range(-4, 5, 2):
        bulb(cv, cx, cy + yy, "#ffe02a")
    cv.light(cx, cy, "#ff2aa0", int(R * 1.25), 0.9)
    cv.light(cx, cy + 30, "#2ae0ff", int(R * 1.1), 0.7)


def striped_tent(cv, x0, x1, peak, eave, cols, flag=True):
    """A big top: striped roof between peak and eave, scalloped valance, lit entrance."""
    cx = (x0 + x1) // 2
    for xx in range(x0, x1):
        t = abs(xx - cx) / ((x1 - x0) / 2)
        top = int(peak + (eave - peak) * t ** 1.6)
        col = C(cols[((xx - x0) // 11) % len(cols)]) * (0.55 + 0.35 * (1 - t) - (0.18 if xx > cx else 0))
        cv.r(xx, top, xx + 1, eave, col)
        cv.occ[top:WT, xx] = True
    for xx in range(x0, x1, 11):                            # valance scallops
        cv.r(xx, eave, xx + 11, eave + 5, C(cols[((xx - x0) // 11) % len(cols)]) * 0.7)
        cv.r(xx + 3, eave + 5, xx + 8, eave + 7, C(cols[((xx - x0) // 11) % len(cols)]) * 0.7)
    cv.r(x0 + 4, eave + 7, x1 - 4, WT, (12, 8, 18))
    cv.r(cx - 14, eave + 14, cx + 14, WT, (60, 30, 40))
    cv.r(cx - 12, eave + 16, cx + 12, WT, (255, 170, 90), 0.22, layer="emi")
    for yy_ in range(eave + 16, WT, 6):
        cv.r(cx - 12, yy_, cx + 12, yy_ + 1, (255, 200, 130), 0.3, layer="emi")
    for s in (-1, 1):
        cv.r(cx + s * 14 - 2, eave + 12, cx + s * 14 + 2, WT, (30, 14, 24))
    cv.light(cx, eave + 40, "#ffb060", 110, 0.8)
    for xx in range(x0 + 2, x1 - 2, 6):                     # bulbs under the valance
        bulb(cv, xx, eave + 8, BULBS[(xx // 6) % 3])
    if flag:
        cv.r(cx, peak - 22, cx + 1, peak, IRON)
        for k in range(10):
            cv.r(cx + 1 + k, peak - 22 + k // 3, cx + 2 + k, peak - 15 + k // 3 - k // 4, C("#ff2aa0") * 0.9)
        cv.occ[peak - 22:peak, cx - 1:cx + 12] = True
    v.text(cv, cx - 16, eave + 15, "SHOW", "#ffe02a", 1)


def carousel(cv, x0, x1, top):
    cx = (x0 + x1) // 2
    base = WT - 14
    cv.r(x0, base, x1, WT, (28, 22, 34))                      # platform
    cv.r(x0, base, x1, base + 2, (90, 70, 90))
    cv.occ[top:WT, x0:x1] = True
    cv.r(x0 - 6, top + 18, x1 + 6, top + 24, (50, 20, 50))      # canopy
    for xx in range(x0 - 6, x1 + 6):
        t = abs(xx - cx) / ((x1 - x0) / 2 + 6)
        y = int(top + 18 - 18 * (1 - t) ** 1.2)
        cv.r(xx, y, xx + 1, top + 22, C("#9a2a50" if (xx // 8) % 2 else "#e8d0a0") * (0.6 if xx > cx else 0.75))
    cv.r(cx, top - 8, cx + 1, top, IRON)
    bulb(cv, cx, top - 9, "#ffe02a")
    for xx in range(x0 - 4, x1 + 5, 5):
        bulb(cv, xx, top + 25, BULBS[(xx // 5) % 3])
    for px in range(x0 + 4, x1 - 2, 22):                       # poles with horses
        cv.r(px, top + 24, px + 2, base, C("#d8b860") * 0.8)
        bulb(cv, px + 1, top + 40, "#ffe02a", 0.7)
        hy = top + 44 + (px // 22 % 2) * 10
        cv.r(px - 7, hy, px + 9, hy + 8, C("#e8e0d0") * 0.55)
        cv.r(px + 6, hy - 4, px + 11, hy + 3, C("#e8e0d0") * 0.55)
        cv.r(px - 8, hy - 1, px - 6, hy + 4, C("#2a2a30"))
    cv.r(x0, top + 24, x1, base, (255, 200, 120), 0.18, layer="emi")
    cv.light(cx, top + 50, "#ffb060", 120, 0.8)
    v.text(cv, cx - 20, top + 28 - 2, "RIDES", "#ff2aa0", 1)


def drop_tower(cv, x, top):
    cv.r(x - 4, top, x + 5, WT, STEEL)
    cv.r(x - 4, top, x - 2, WT, (110, 112, 130))
    cv.occ[top:WT, x - 8:x + 9] = True
    for yy in range(top + 6, WT - 10, 8):
        cv.r(x - 4, yy, x + 5, yy + 1, IRON)
        bulb(cv, x - 5, yy, BULBS[(yy // 8) % 3])
        bulb(cv, x + 5, yy, BULBS[(yy // 8 + 1) % 3])
    cv.r(x - 12, top + 70, x + 13, top + 76, C("#ff5a2a") * 0.7)       # the seat ring, half way down
    cv.r(x - 12, top + 70, x + 13, top + 71, C("#ff9a60"))
    for sx in range(x - 10, x + 12, 5):
        cv.r(sx, top + 76, sx + 1, top + 84, IRON)
    cv.r(x - 6, top - 4, x + 7, top, IRON)
    bulb(cv, x, top - 6, "#ff2a2a")
    cv.light(x, top + 60, "#ff5a2a", 90, 0.6)


def coaster(cv, x0, x1, base_y):
    """A distant roller coaster: lattice track in dark steel against the sky."""
    for xx in range(x0, x1):
        t = (xx - x0) / (x1 - x0)
        y = int(base_y - 90 * abs(math.sin(t * math.pi * 2.2)) ** 0.8 - 20)
        cv.r(xx, y, xx + 1, y + 3, (70, 66, 96))
        if xx % 30 == 0:
            cv.r(xx, y + 2, xx + 2, WT, (46, 44, 64))
            v.line(cv, xx - 12, WT, xx, y + 2, (46, 44, 64), occ=True)
        cv.occ[y:y + 3, xx] = True
        if xx % 24 == 0:
            bulb(cv, xx, y - 1, BULBS[(xx // 24) % 3], 0.9)


def stall(cv, rng, x, w, kind, accent, word, lit="#ffc070"):
    """A booth standing on the pavement: counter, striped awning, lit hatch, prizes, sign."""
    top = WT - 18
    foot = WT + 34
    ht = foot - top
    cv.r(x, top, x + w, foot, (24, 18, 26))
    cv.r(x + 3, top + 24, x + w - 3, foot - 14, C(lit) * 0.35)
    cv.r(x + 3, top + 24, x + w - 3, foot - 14, C(lit) * 0.9, 0.6, layer="emi")
    # counter
    cv.r(x - 2, foot - 14, x + w + 2, foot - 11, C(accent) * 0.7)
    cv.r(x - 2, foot - 11, x + w + 2, foot, C(accent) * 0.35)
    cv.r(x - 2, foot - 14, x + w + 2, foot - 13, C(accent) * 1.3)
    # awning
    for xx in range(x - 4, x + w + 4):
        stripe = ((xx - x) // 6) % 2
        col = C(accent) * (0.9 if stripe else 0.25) + (C("#f0e0c8") * 0.55 if stripe == 0 else 0)
        cv.r(xx, top + 6, xx + 1, top + 20, col * (0.65 if xx > x + w / 2 else 0.8))
        e = 3 if (xx // 6) % 2 else 0
        cv.r(xx, top + 20, xx + 1, top + 24 + e, col * 0.6)
    cv.r(x - 6, top + 2, x + w + 6, top + 8, C(accent) * 0.55)
    cv.r(x - 6, top + 2, x + w + 6, top + 3, C(accent) * 1.2)
    for xx in range(x - 2, x + w + 3, 7):
        bulb(cv, xx, top + 1, BULBS[(xx // 7) % 5])
    for s in (-1, 1):                                        # posts
        cv.r(x + (0 if s < 0 else w - 2), top + 6, x + (2 if s < 0 else w), foot - 11, IRON)
    cv.occ[top - 6:foot, x - 8:x + w + 8] = True
    # sign board above
    cv.r(x + 6, top - 12, x + w - 6, top - 1, (14, 10, 20))
    v.text(cv, x + 9, top - 10, word, accent, 1)
    cv.light(x + w // 2, top + 34, lit, 55, 0.55)
    # wares
    if kind == "balloons":
        for k in range(7):
            bx = x + 5 + (k * 9) % (w - 8); by = top + 28 + (k * 5) % 12
            for dy in range(-4, 5):
                for dx in range(-3, 4):
                    if dx * dx / 9 + dy * dy / 16 <= 1:
                        cv.p(bx + dx, by + dy, C(BULBS[k % 5]) * (1.0 if dx < 1 else 0.7))
            cv.r(bx, by + 5, bx + 1, by + 10, (200, 200, 210), 0.6)
    elif kind == "bears":
        for k in range(5):
            bx = x + 8 + k * ((w - 16) // 4); by = top + 32
            col = ["#c08850", "#e8a0c0", "#a0c8e8", "#e8d060", "#c08850"][k]
            cv.r(bx - 4, by, bx + 5, by + 8, C(col) * 0.8)
            cv.r(bx - 3, by - 5, bx + 4, by, C(col) * 0.95)
            cv.r(bx - 4, by - 7, bx - 2, by - 5, C(col) * 0.8); cv.r(bx + 3, by - 7, bx + 5, by - 5, C(col) * 0.8)
    elif kind == "popcorn":
        cv.r(x + w // 2 - 11, top + 28, x + w // 2 + 12, top + 46, (200, 190, 170), 0.5)
        cv.r(x + w // 2 - 10, top + 30, x + w // 2 + 11, top + 46, (255, 240, 190), 0.55, layer="emi")
        for _ in range(26):
            cv.p(x + w // 2 + rng.integers(-9, 10), top + 29 + rng.integers(0, 6), (255, 245, 200))
        cv.r(x + w // 2 - 11, top + 40, x + w // 2 + 12, top + 46, C("#a02a1e"))
    elif kind == "cotton":
        for k in range(4):
            bx = x + 8 + k * ((w - 16) // 3); by = top + 30
            col = ["#ff9ad0", "#9ad8ff", "#ff9ad0", "#d8b8ff"][k]
            for dy in range(-6, 5):
                for dx in range(-6, 7):
                    if dx * dx / 36 + dy * dy / 30 <= 1 and rng.random() < 0.9:
                        cv.p(bx + dx, by + dy, C(col) * (0.9 + 0.1 * rng.random()))
            cv.r(bx, by + 5, bx + 1, by + 15, (190, 170, 130))
    elif kind == "target":
        for k in range(3):
            bx = x + 10 + k * ((w - 20) // 2); by = top + 36
            for rr, col in ((8, "#e8e0d0"), (6, "#c02a2a"), (4, "#e8e0d0"), (2, "#c02a2a")):
                for dy in range(-rr, rr + 1):
                    for dx in range(-rr, rr + 1):
                        if dx * dx + dy * dy <= rr * rr:
                            cv.p(bx + dx, by + dy, C(col) * 0.8)
    elif kind == "rings":
        for k in range(6):
            bx = x + 8 + k * ((w - 16) // 5); by = top + 38
            cv.r(bx, by, bx + 2, by + 14, (200, 200, 210), 0.7)
            cv.r(bx - 3, by - 2, bx + 5, by, C(BULBS[k % 5]))
    elif kind == "hotdog":
        for k in range(4):
            bx = x + 8 + k * ((w - 16) // 3); by = top + 36
            cv.r(bx - 5, by, bx + 6, by + 5, (210, 150, 80))
            cv.r(bx - 6, by + 1, bx + 7, by + 4, (190, 50, 40))
        cv.r(x + 4, top + 26, x + w - 4, top + 28, (255, 120, 40), 0.9, layer="emi")
    elif kind == "ticket":
        cv.r(x + 6, top + 26, x + w - 6, top + 44, (10, 10, 14))
        cv.r(x + 8, top + 28, x + w - 8, top + 42, (255, 230, 150), 0.85, layer="emi")
        v.person(cv, x + w // 2, top + 46, "stand", height=18, clip=(x + 8, top + 28, x + w - 8, top + 46), tint=(18, 14, 22), rim=C("#ffc070"))


def string_lights(cv, x0, x1, y_top, sag, step=4, phase=0):
    for xx in range(x0, x1, 1):
        t = (xx - x0) / (x1 - x0)
        y = int(y_top + sag * 4 * t * (1 - t))
        cv.p(xx, y, (14, 14, 18))
        if (xx - x0) % step == 0:
            bulb(cv, xx, y + 1, BULBS[((xx - x0) // step + phase) % 5], glow=18 if (xx - x0) % (step * 6) == 0 else 0)


def pole(cv, x, top):
    cv.r(x - 1, top, x + 2, WT + 40, IRON)
    cv.r(x - 1, top, x, WT + 40, STEEL)
    cv.occ[top:WT + 40, x - 2:x + 3] = True


def render(seed):
    g.set_width(WORLD_W + 200)
    rng = np.random.default_rng(seed)
    cv = m.Canvas(rng)
    P = g.palette()
    cfg = dict(g.THEME, drains=[30, 330, 700, 980], manholes=[190, 520, 880], lamp_base=CT + 1, far_lit=0.1)
    m.paint_sky(cv, cfg, P)
    m.paint_far_city(cv, dict(cfg, far_lit=0.15), P)
    cv.occ[:] = False
    # the ground behind the stalls: dark packed earth and a hoarding
    cv.r(0, WT - 4, WORLD_W + 200, WT, (20, 16, 26))
    coaster(cv, 700, 1060, WT - 150)
    drop_tower(cv, 1010, WT - 270)
    striped_tent(cv, 780, 960, WT - 175, WT - 100, ["#8a1a44", "#e8d0a0", "#2a5a8a", "#e8d0a0"])
    carousel(cv, 70, 260, WT - 120)
    ferris_wheel(cv, 560, WT - 190, 150)
    m.paint_street(cv, cfg, P)
    # sidewalk strips: grass-less trampled mud, confetti, ticket stubs
    for _ in range(260):
        cv.p(rng.integers(0, WORLD_W), rng.integers(WT + 2, CT - 2), BULBS[rng.integers(0, 5)], 0.7)
    for mx in cfg["manholes"]:
        v.manhole(cv, mx, 584, P["road"])
    # stalls along the pavement
    stalls = [(14, 56, "popcorn", "#e8d060", "CORN"), (86, 54, "cotton", "#ff7ac0", "SWEET"), (156, 58, "rings", "#2ae0ff", "RINGS"),
              (296, 58, "bears", "#ff5a2a", "TOYS"), (366, 56, "target", "#9a5cff", "SHOOT"),
              (770, 60, "ticket", "#ffe02a", "TICKETS"), (844, 56, "hotdog", "#ff5a2a", "HOT"),
              (914, 54, "balloons", "#2ae0ff", "POP"), (984, 58, "bears", "#ff2aa0", "WIN")]
    for (x, w, kind, col, word) in stalls:
        stall(cv, rng, x, w, kind, col, word)
    before = np.concatenate([cv.alb, cv.emi], axis=2).copy()
    lamps = [128, 262, 700, 1062]
    for lx in lamps:
        m.street_lamp(cv, lx, P, cfg)
    for px in (40, 420, 640, 740):
        pass
    # string lights across the strip, between poles
    pls = [20, 240, 440, 640, 860, 1070]
    for px in pls:
        pole(cv, px, WT - 70)
    for k in range(len(pls) - 1):
        string_lights(cv, pls[k], pls[k + 1], WT - 66, 22, 4, k)
        string_lights(cv, pls[k], pls[k + 1], WT - 50, 26, 5, k + 2)
    # a crowd on the pavement, backlit
    for k, (px, kind) in enumerate([(300, "stand"), (332, "stand"), (480, "stand"), (505, "stand"), (610, "stand"), (655, "stand"),
                                     (130, "stand"), (738, "stand"), (905, "stand")]):
        v.person(cv, px, CT - 16 + int(rng.integers(-8, 6)), "stand", height=int(rng.integers(34, 40)),
                 tint=(int(rng.integers(14, 36)), 12, int(rng.integers(20, 40))), rim=C(BULBS[k % 3]))
    img = m.compose(cv, cfg, P)
    img = m.post(img, cfg, P, rng)
    return img[:, :WORLD_W]


if __name__ == "__main__":
    out = sys.argv[1]
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 7
    im = Image.fromarray(render(seed))
    im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(out)
    print("ok", im.size)
