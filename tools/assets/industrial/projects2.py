import sys, inspect, textwrap
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import street2 as s2
g, v, m, C = s2.g, s2.v, s2.m, s2.C

FONT_X = dict(v.FONT57)
FONT_X.update({
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "V": ["10001", "10001", "10001", "10001", "01010", "01010", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "J": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
})
TAGS = ["RIP", "LOW", "ASH", "DOC", "SIN", "CROW", "ZERO", "KING", "NINE", "VULTURE"][:9]
TAGS = ["RIP", "LOW", "ASH", "DOC", "SIN", "ZED", "KING"[:3], "TOY", "MAD"]
TAG_COLS = ["#ff2aa0", "#2ae0ff", "#b8ff2a", "#ffe02a", "#ff7a2a", "#e8e8f0"]

def tag(cv, rng, x, y, word, col, scale, slant=2):
    mk = v.glyph_mask(word, FONT_X, slant=slant)
    out = v.grow(mk)
    v.stamp(cv, out, x + scale, y + scale, "#06060a", scale=scale)              # drop shadow
    v.stamp(cv, out, x, y, "#0a0a10", scale=scale)                              # dark outline so it reads on brick
    v.stamp(cv, mk, x, y, col, scale=scale, k=1.0)
    v.stamp(cv, mk, x, y, col, layer="emi", k=0.30, scale=scale)                 # paint catches the neon
    hi = np.zeros_like(mk); hi[:2] = mk[:2]
    v.stamp(cv, hi, x, y, "#ffffff", scale=scale, k=0.55)                        # glossy top edge
    h = mk.shape[0] * scale
    w = mk.shape[1] * scale
    cv.r(x - 2, y + h + 2, x + w - 6, y + h + 3, C(col) * 0.9)                   # underline swoosh
    for dxx in (int(w * 0.25), int(w * 0.62)):                                   # paint drips
        cv.r(x + dxx, y + h, x + dxx + 1, y + h + int(rng.integers(4, 11)), C(col) * 0.8)

def bars(cv, a, b, y0, y1):
    cv.r(a - 1, y0 - 1, b + 1, y0, (26, 28, 32)); cv.r(a - 1, y1, b + 1, y1 + 1, (26, 28, 32))
    for x in range(a + 2, b, 4):
        cv.r(x, y0, x + 1, y1, (34, 36, 42))

def plywood(cv, rng, a, b, y0, y1):
    wood = C("#3a2c1e")
    cv.r(a - 1, y0 - 1, b + 1, y1 + 1, wood * 0.8)
    for yy in range(y0, y1, 6):
        cv.r(a, yy, b, yy + 1, wood * 0.5)
    cv.r(a - 2, (y0 + y1) // 2 - 2, b + 2, (y0 + y1) // 2 + 1, wood * 1.1)
    for xx in (a + 1, b - 2):
        cv.p(xx, (y0 + y1) // 2 - 1, (150, 150, 150))

def trash_bags(cv, rng, x):
    y = m.WALK_TOP - 2
    for k in range(int(rng.integers(2, 5))):
        bx = x + k * 11 + int(rng.integers(-3, 3)); r = int(rng.integers(6, 10))
        col = C(["#2a2e38", "#2c3a2c", "#30303c"][k % 3])
        for yy in range(-r, 1):
            half = int(r * (1 - (yy / r) ** 2) ** 0.5 + 2)
            for xx in range(-half, half + 1):
                cv.p(bx + xx, y + yy, col * (2.0 if xx < -half + 3 and yy < -2 else 0.8 if xx > half - 3 else 1.0))
        cv.r(bx - 1, y - r - 2, bx + 2, y - r, col * 1.4)
        cv.occ[y - r - 2:y + 1, bx - r - 2:bx + r + 3] = True

def townhouse_front(cv, cfg, P, x0, x1, gf_top, base, idx):
    rng = cv.rng; base = C(base)
    w = x1 - x0
    door_w = 28
    dx = x0 + 14 + int(rng.integers(0, 6)) if idx % 2 == 0 else x1 - 14 - door_w - int(rng.integers(0, 6))
    wall = base * 1.0
    cv.r(x0, gf_top, x1, m.WALK_TOP, wall)
    for yy in range(gf_top, m.WALK_TOP, 8):                               # worn brick courses
        cv.r(x0, yy, x1, yy + 1, base * 0.5)
    for k in range(int(w * 0.5)):                                         # missing plaster patches
        pass
    # windows either side of the door: barred, boarded or dark
    wy0, wy1 = gf_top + 14, gf_top + 56
    for a, b in [(x0 + 8, dx - 8), (dx + door_w + 8, x1 - 8)]:
        if b - a < 14: continue
        roll = rng.random()
        cv.r(a - 2, wy0 - 2, b + 2, wy1 + 2, base * 1.2)
        if roll < 0.35:
            plywood(cv, rng, a, b, wy0, wy1)
        else:
            cv.r(a, wy0, b, wy1, P["win_off"])
            if roll < 0.55:
                v.E(cv, a, wy0, b, wy1, "#c8d8ff", 0.14)                   # a TV flicker behind the bars
                cv.light((a + b) / 2, wy1, "#a0b8ff", 40, 0.45)
            elif roll < 0.7:
                v.E(cv, a, wy0, b, wy1, "#ffb060", 0.16)
                cv.r(a, wy0, b, wy0 + 12, (20, 16, 14), 0.8)
                cv.light((a + b) / 2, wy1, "#ffb060", 40, 0.6)
            bars(cv, a, b, wy0, wy1)
        cv.r(a - 3, wy1 + 2, b + 3, wy1 + 5, base * 1.4)                    # sill
    # door
    top = gf_top + 10
    cv.r(dx - 5, top - 4, dx + door_w + 5, m.WALK_TOP - 6, base * 1.7)
    cv.r(dx - 7, top - 7, dx + door_w + 7, top - 4, base * 1.4)
    dcol = C(["#2e2a22", "#222a28", "#2a2024", "#1e2230"][idx % 4])
    cv.r(dx, top, dx + door_w, m.WALK_TOP - 6, dcol)
    cv.r(dx + 3, top + 4, dx + door_w - 3, top + 22, (8, 8, 10))
    if rng.random() < 0.5:
        v.E(cv, dx + 4, top + 5, dx + door_w - 4, top + 21, "#d8c890", 0.25)
    cv.r(dx + 4, top + 28, dx + door_w - 4, m.WALK_TOP - 10, dcol * 1.3)
    cv.r(dx + 5, top + 29, dx + door_w - 5, m.WALK_TOP - 11, dcol * 0.8)
    cv.r(dx + door_w - 6, top + 26, dx + door_w - 4, top + 28, (170, 150, 90))
    cv.r(dx + 2, top + 6, dx + door_w - 2, top + 7, (40, 42, 48))             # security grille over the glass
    for xx in range(dx + 4, dx + door_w - 3, 4):
        cv.r(xx, top + 3, xx + 1, top + 23, (40, 42, 48))
    lit = rng.random() < 0.55                                                # bare bulb over the door, if it works
    if lit:
        v.E(cv, dx + door_w // 2 - 1, top - 12, dx + door_w // 2 + 2, top - 9, "#ffd890", 1.5)
        cv.light(dx + door_w / 2, top - 6, "#ffc880", 36, 0.8)
    else:
        cv.r(dx + door_w // 2 - 1, top - 12, dx + door_w // 2 + 2, top - 9, (50, 48, 40))
    # stoop: three worn steps with a railing
    for s in range(3):
        cv.r(dx - 10 - s * 3, m.WALK_TOP - 2 - s * 2 - 2, dx + door_w + 10 + s * 3, m.WALK_TOP - s * 2, base * (1.5 - s * 0.12))
    for rx in (dx - 12, dx + door_w + 11):
        cv.r(rx, m.WALK_TOP - 26, rx + 2, m.WALK_TOP, (30, 32, 36))
        cv.r(rx - 1, m.WALK_TOP - 27, rx + 3, m.WALK_TOP - 25, (56, 58, 64))
    cv.r(dx - 12, m.WALK_TOP - 26, dx - 3, m.WALK_TOP - 24, (44, 46, 52))
    cv.r(dx + door_w + 3, m.WALK_TOP - 26, dx + door_w + 12, m.WALK_TOP - 24, (44, 46, 52))
    free = (dx + door_w + 16, x1 - 3) if idx % 2 == 0 else (x0 + 3, dx - 16)
    if rng.random() < 0.85 and free[1] - free[0] >= 40:
        word = TAGS[(idx * 2 + 1) % len(TAGS)]
        tag(cv, rng, free[0] + 2, gf_top + 64, word, TAG_COLS[(idx + int(rng.integers(0, 3))) % len(TAG_COLS)], 2)
    cv.doors = getattr(cv, "doors", []) + [dict(x=int(dx), y=int(top), w=int(door_w), h=int(m.WALK_TOP - 7 - top),
                                                lit=bool(lit), color=[255, 200, 140])]
    if idx == 0:
        cv.office_door = 0
    return dx, door_w

def boards_on_windows(cv, rng, top, gf_top, cols, sx, ww, fh, style):
    wh = v.STYLE_CFG[style]["win"][1]; gap = v.STYLE_CFG[style]["gap"]
    y = top + 16
    while y + wh < gf_top - 8:
        for c in range(cols):
            if rng.random() < 0.13:
                xx = sx + c * (ww + gap)
                plywood(cv, rng, xx + 1, xx + ww - 1, y + 1, y + wh - 1)
        y += fh

def court(cv, P, x0, x1, top_l, top_r):
    """Chain-link fence with a gate on the street side, a basketball court behind it."""
    rng = cv.rng
    wall_top = m.WALK_TOP - 230
    brick = C("#3a2c32")
    v.solid(cv, x0, wall_top, x1, m.WALK_TOP, brick)
    for y in range(wall_top, m.WALK_TOP, 5):                                   # brick courses
        cv.r(x0, y, x1, y + 1, brick * 0.7)
    for yy in range(wall_top + 20, m.WALK_TOP - 110, 28):                      # dark windows high up
        for xx in range(x0 + 14, x1 - 20, 34):
            cv.r(xx, yy, xx + 14, yy + 18, P["win_off"])
            if rng.random() < 0.2:
                v.E(cv, xx + 1, yy + 1, xx + 13, yy + 17, "#ffb060", 0.45)
    mural_y = m.WALK_TOP - 98
    cv.r(x0 + 8, mural_y - 6, x1 - 8, mural_y + 34, C("#16121a"), 0.85)         # a painted panel
    tag(cv, rng, x0 + 14, mural_y, "EAST", "#ffe02a", 3, slant=2)
    tag(cv, rng, x0 + 36, mural_y + 24, "KINGZ", "#2ae0ff", 1, slant=1) if False else None
    # court surface in perspective: a strip, with the paint lines
    cy0 = m.WALK_TOP - 26
    cv.r(x0, cy0, x1, m.WALK_TOP, C("#2a3a50"))
    for k in range(cy0, m.WALK_TOP):
        cv.r(x0, k, x1, k + 1, C("#2a3a50") * (0.8 + 0.5 * (k - cy0) / 26))
    line = C("#e0e8f0") * 1.0
    cv.r(x0 + 4, cy0 + 2, x1 - 4, cy0 + 3, line)                                # baseline
    cv.r(x0 + 56, cy0 + 3, x0 + 58, m.WALK_TOP - 2, line * 0.9)                 # key, seen from the side
    cv.r(x1 - 58, cy0 + 3, x1 - 56, m.WALK_TOP - 2, line * 0.9)
    cv.r(x0 + 56, m.WALK_TOP - 3, x1 - 56, m.WALK_TOP - 2, line * 0.7)
    cv.r(x0, cy0 - 1, x1, cy0, brick * 0.5)
    # hoop on a pole, seen face-on from the street
    px = x0 + int((x1 - x0) * 0.68)
    ground = cy0 + 3
    cv.r(px - 1, m.WALK_TOP - 118, px + 2, ground, (58, 60, 68)); cv.r(px - 1, m.WALK_TOP - 118, px, ground, (120, 124, 134))
    cv.r(px - 15, m.WALK_TOP - 160, px + 16, m.WALK_TOP - 120, (200, 206, 214))      # backboard
    cv.r(px - 14, m.WALK_TOP - 159, px + 15, m.WALK_TOP - 121, (150, 160, 172))
    cv.r(px - 6, m.WALK_TOP - 140, px + 7, m.WALK_TOP - 128, (200, 206, 214))        # the box
    cv.r(px - 5, m.WALK_TOP - 139, px + 6, m.WALK_TOP - 129, (150, 160, 172))
    v.E(cv, px - 15, m.WALK_TOP - 160, px + 16, m.WALK_TOP - 120, "#a8b8d8", 0.18)
    cv.r(px - 9, m.WALK_TOP - 127, px + 10, m.WALK_TOP - 124, (255, 110, 30))        # rim
    v.E(cv, px - 9, m.WALK_TOP - 127, px + 10, m.WALK_TOP - 124, "#ff8030", 0.5)
    for k in range(9):                                                                # net
        w_ = 9 - k // 2
        for xx in range(-w_, w_ + 1, 2):
            cv.r(px + xx, m.WALK_TOP - 124 + k, px + xx + 1, m.WALK_TOP - 123 + k, (214, 214, 220), 0.75)
    qx = x0 + 150
    cv.r(qx, m.WALK_TOP - 100, qx + 2, cy0 + 2, (46, 48, 54))
    cv.r(qx - 9, m.WALK_TOP - 124, qx + 11, m.WALK_TOP - 100, (170, 178, 190))
    cv.r(qx - 8, m.WALK_TOP - 123, qx + 10, m.WALK_TOP - 101, (130, 140, 152))
    cv.r(qx - 5, m.WALK_TOP - 104, qx + 7, m.WALK_TOP - 102, (255, 110, 30))
    # a basketball on the court
    for yy in range(-4, 5):
        for xx in range(-4, 5):
            if xx * xx + yy * yy <= 16:
                cv.p(x0 + 98 + xx, m.WALK_TOP - 8 + yy, C("#c0561e") * (1.4 if xx < 0 and yy < 0 else 1.0))
    # floodlight on a pole, throwing cold light on the court
    fx = x0 + 22
    cv.r(fx, m.WALK_TOP - 190, fx + 3, cy0, (36, 38, 44))
    cv.r(fx - 6, m.WALK_TOP - 196, fx + 10, m.WALK_TOP - 190, (60, 62, 70))
    v.E(cv, fx - 4, m.WALK_TOP - 190, fx + 8, m.WALK_TOP - 187, "#e8f0ff", 2.2)
    cv.light(fx + 3, m.WALK_TOP - 186, "#a8c0ff", 150, 0.9)
    cv.light(x0 + (x1 - x0) // 2, m.WALK_TOP - 12, "#90a8e0", 90, 0.5)
    # the fence: posts, rails, chain-link diamonds, barbed wire, a gate with a padlock
    fh = 100
    ft = m.WALK_TOP - fh
    steel = (96, 100, 110)
    gx0, gx1 = x0 + (x1 - x0) // 2 - 17, x0 + (x1 - x0) // 2 + 17
    for yy in range(ft, m.WALK_TOP):
        for xx in range(x0 + 4, x1 - 4):
            if ((xx + yy) % 5 == 0 or (xx - yy) % 5 == 0) and not (gx0 < xx < gx1):
                cv.r(xx, yy, xx + 1, yy + 1, steel, 0.5)
    cv.r(x0 + 4, ft, x1 - 4, ft + 2, steel)                                    # top rail
    cv.r(x0 + 4, m.WALK_TOP - 3, x1 - 4, m.WALK_TOP - 1, steel)                # bottom rail
    for post in sorted({x0 + 4, x1 - 6, gx0 - 2, gx1, x0 + 4 + (gx0 - x0) // 2, gx1 + (x1 - gx1) // 2}):
        cv.r(post, ft - 4, post + 3, m.WALK_TOP, (70, 74, 82)); cv.r(post, ft - 4, post + 1, m.WALK_TOP, (140, 144, 154))
    for xx in range(x0 + 4, x1 - 4, 3):                                        # barbed wire coil
        cv.r(xx, ft - 6 - (xx // 3 % 2) * 2, xx + 2, ft - 5 - (xx // 3 % 2) * 2, (120, 120, 126))
    # gate: frame and a few diagonal braces, hung a little ajar, chain and lock
    cv.r(gx0, ft + 4, gx0 + 2, m.WALK_TOP, steel); cv.r(gx1 - 2, ft + 4, gx1, m.WALK_TOP, steel)
    cv.r(gx0, ft + 4, gx1, ft + 6, steel); cv.r(gx0, m.WALK_TOP - 8, gx1, m.WALK_TOP - 6, steel)
    for yy in range(ft + 6, m.WALK_TOP - 8):
        for xx in range(gx0 + 2, gx1 - 2):
            if (xx + yy) % 4 == 0 or (xx - yy) % 4 == 0:
                cv.r(xx, yy, xx + 1, yy + 1, (120, 124, 134), 0.55)
    cv.r(gx1 - 6, m.WALK_TOP - 52, gx1 - 2, m.WALK_TOP - 46, (160, 130, 60))   # padlock
    cv.r(gx1 - 5, m.WALK_TOP - 56, gx1 - 3, m.WALK_TOP - 52, (140, 140, 150))
    cv.r(x0, m.WALK_TOP - 2, x1, m.WALK_TOP, (24, 24, 28))
    cv.occ[ft - 8:m.WALK_TOP, x0:x1] = True
    cv.doors = getattr(cv, "doors", []) + [dict(x=int(gx0), y=int(ft + 6), w=int(gx1 - gx0), h=int(m.WALK_TOP - ft - 6),
                                                lit=False, color=[160, 190, 255])]
    return dict(x0=int(x0), x1=int(x1), far_x0=int(x0 + 40), far_x1=int(x1 - 40), far_y=int(m.WALK_TOP - 150))


# ------------------------------------------------------------------ characters
def _extra_poses():
    P = {}
    def legs(S, off=0.0):
        S.append(("c", [(-0.045 + off, 0.47), (-0.05 + off, 0.03)], 0.045))
        S.append(("c", [(0.045 + off, 0.47), (0.05 + off, 0.03)], 0.045))
    # hoodie, hands in the pouch, hood up, shoulders hunched forward
    S = [("e", 0.03, 0.915, 0.062, 0.070), ("e", -0.02, 0.935, 0.098, 0.092),
         ("c", [(-0.115, 0.79), (0.115, 0.79)], 0.045), ("c", [(0.02, 0.76), (0.02, 0.58)], 0.120),
         ("c", [(0.02, 0.58), (0.02, 0.43)], 0.115),
         ("c", [(-0.14, 0.78), (-0.16, 0.62), (-0.06, 0.52)], 0.040), ("c", [(0.16, 0.78), (0.17, 0.62), (0.10, 0.52)], 0.040)]
    legs(S); P["hood"] = S
    # same, on the lean: one foot up against the wall
    S = [("e", 0.0, 0.905, 0.062, 0.070), ("e", -0.03, 0.925, 0.098, 0.092),
         ("c", [(-0.115, 0.78), (0.115, 0.78)], 0.045), ("c", [(0, 0.75), (0, 0.55)], 0.120), ("c", [(0, 0.55), (0, 0.42)], 0.115),
         ("c", [(-0.14, 0.77), (-0.16, 0.60), (-0.07, 0.50)], 0.040), ("c", [(0.16, 0.77), (0.17, 0.60), (0.10, 0.50)], 0.040),
         ("c", [(-0.045, 0.45), (-0.05, 0.03)], 0.045), ("c", [(0.05, 0.45), (-0.16, 0.30), (-0.19, 0.04)], 0.045)]
    P["hoodlean"] = S
    # a big guy in a puffer coat with a beanie
    S = [("e", 0.0, 0.925, 0.068, 0.075), ("e", 0.0, 0.985, 0.075, 0.040),
         ("c", [(-0.15, 0.78), (0.15, 0.78)], 0.055), ("c", [(0, 0.76), (0, 0.55)], 0.155), ("c", [(0, 0.55), (0, 0.38)], 0.150),
         ("c", [(-0.19, 0.78), (-0.22, 0.60), (-0.19, 0.45)], 0.050), ("c", [(0.19, 0.78), (0.22, 0.60), (0.19, 0.45)], 0.050)]
    legs(S); P["puffer"] = S
    # smoker: right hand up at the mouth
    S = [("e", 0.0, 0.925, 0.062, 0.072), ("e", 0.0, 0.962, 0.125, 0.016), ("e", 0.0, 0.99, 0.068, 0.038),
         ("c", [(-0.105, 0.79), (0.105, 0.79)], 0.042), ("c", [(0, 0.76), (0, 0.30)], 0.108),
         ("c", [(-0.14, 0.78), (-0.165, 0.62), (-0.14, 0.48)], 0.034), ("c", [(0.14, 0.78), (0.20, 0.68), (0.07, 0.88)], 0.034)]
    legs(S); P["smoker"] = S
    # sitting on a step, elbows on knees, hood up
    S = [("e", 0.05, 0.62, 0.062, 0.068), ("e", 0.0, 0.64, 0.095, 0.085),
         ("c", [(-0.02, 0.52), (-0.04, 0.32)], 0.110), ("c", [(-0.02, 0.30), (0.20, 0.30)], 0.060), ("c", [(0.21, 0.29), (0.22, 0.02)], 0.045),
         ("c", [(0.0, 0.50), (0.14, 0.38), (0.20, 0.46)], 0.034)]
    P["sitting"] = S
    return P

EXTRA = _extra_poses()
_orig_pose = v._pose
v._pose = lambda kind: EXTRA[kind] if kind in EXTRA else _orig_pose(kind)

def crowd(cv, rng, spots):
    v.SHOW_PEOPLE = True
    try:
        for kind, x, foot, hgt, face, rim in spots:
            mouth = v.person(cv, x, foot, kind, height=hgt, face=face, tint=(20, 18, 28), rim=tuple(3.2 * c for c in rim))
            if kind in ("smoker", "hoodlean") and mouth:
                cv.r(mouth[0] - 1, mouth[1], mouth[0] + 1, mouth[1] + 1, C("#ff7a20"), layer="emi")
                cv.light(mouth[0], mouth[1], "#ff7a20", 8, 0.3)
    finally:
        v.SHOW_PEOPLE = False

COURT = {}
ORANGE, COOL, PINK = (255, 150, 60), (80, 170, 255), (255, 60, 170)

def SPOTS(c):
    gate = (c["x0"] + c["x1"]) // 2
    fy = m.CURB_TOP - 14
    return [("hood", 650, fy - 2, 80, 1, ORANGE), ("puffer", 728, fy + 4, 84, -1, ORANGE), ("smoker", 768, fy - 4, 80, -1, ORANGE),
            ("hoodlean", 512, fy - 10, 80, 1, COOL), ("hood", gate + 6, fy - 16, 78, -1, COOL),
            ("sitting", 24, m.WALK_TOP - 5, 78, 1, PINK),
            ("smoker", 975, fy - 6, 82, -1, COOL), ("hood", 1040, fy - 2, 80, -1, PINK)]

def render(seed):
    src = inspect.getsource(g.render_near)
    src = src.replace("lamps = list(range(60, WORLD_W, 175))", "lamps = [70, 330, 850]")
    src = src.replace("manholes = [190, 520, 880]", "manholes = [150, 640, 960]")
    src = src.replace("drains=[30, 330, 700, 980]", "drains=[40, 410, 800, 1050]")
    src = src.replace("cfg = dict(THEME,", "cfg = dict(THEME, lit=0.22,")
    src = src.replace('alley_meta = v.alley(cv, P, x, x + ALLEY_W, top, next_top)', 'alley_meta = court(cv, P, x, x + ALLEY_W, top, next_top); COURT.update(x0=x, x1=x + ALLEY_W)')
    src = src.replace('styles = list(v.STYLES)', 'styles = ["brownstone", "tenement", "brownstone", "tenement", "brownstone"]')
    src = src.replace('rng.shuffle(styles)', '')
    src = src.replace('styles.remove("tenement"); styles.insert(0, "tenement")', '')
    src = src.replace('shops.remove("laundromat"); shops.insert(0, "laundromat")', '')
    src = src.replace("bw = int(rng.integers(115, 165))", "bw = int(rng.integers(118, 138))")
    src = src.replace("bw = 185 ", "bw = 128 ")
    src = src.replace("top = m.WALK_TOP - int(rng.integers(250, 390))\n        if forced_top", "top = m.WALK_TOP - int(rng.integers(280, 340))\n        if forced_top")
    src = src.replace("next_top = m.WALK_TOP - int(rng.integers(250, 390))", "next_top = m.WALK_TOP - int(rng.integers(280, 340))")
    src = src.replace("        lots.append(", "        boards_on_windows(cv, rng, top, gf_top, cols, sx, ww, fh, style)\n        lots.append(")
    src = src.replace("v.storefront(cv, cfg_b, P, x0, x1, gf_top, base, shop, stairs=(k == 0))", "townhouse_front(cv, cfg_b, P, x0, x1, gf_top, base, k)")
    # no bus stop on this street
    src = src.replace("    v.bus_stop_back(cv, v.BUS_STOP_X)\n", "")
    src = src.replace("    v.bus_stop_front(cv, v.BUS_STOP_X)\n", "")
    a = src.index("    for k, px in enumerate(range(120"); b = src.index("    # lamp posts and kerb props are drawn again")
    src = src[:a] + "    for kind, px in PROPS:\n        (trash_bags(cv, rng, px) if kind == 'bags' else s2.barrel_fire(cv, px, rng) if kind == 'fire' else PROPFN[kind](cv, px))\n    crowd(cv, rng, SPOTS(COURT))\n" + src[b:]
    ns = dict(g.__dict__)
    ns.update(COURT=COURT, SPOTS=SPOTS, crowd=crowd, court=court, tag=tag, boards_on_windows=boards_on_windows, townhouse_front=townhouse_front, trash_bags=trash_bags, s2=s2,
              PROPFN=dict(hydrant=v.hydrant, trash=v.trash_can, news=s2.news_box),
              PROPS=[("bags", 20), ("trash", 110), ("hydrant", 205), ("bags", 255), ("fire", 690), ("trash", 520),
                     ("bags", 590), ("news", 880), ("trash", 765), ("bags", 905), ("hydrant", 1010)])
    exec(textwrap.dedent(src), ns)
    return ns["render_near"](seed)

if __name__ == "__main__":
    seed, out = int(sys.argv[1]), sys.argv[2]
    g.ALLEY_AFTER = 4
    g.ALLEY_W = 210
    near, front, meta = render(seed)
    far = g.render_far(seed + 3)
    far = np.array(Image.fromarray(far).resize((g.WORLD_W, g.H), Image.NEAREST))
    bg = Image.fromarray(far).convert("RGBA")
    bg.alpha_composite(Image.fromarray(near, "RGBA")); bg.alpha_composite(Image.fromarray(front, "RGBA"))
    bg.convert("RGB").resize((2160, 1200), Image.NEAREST).save(out); print("ok")
