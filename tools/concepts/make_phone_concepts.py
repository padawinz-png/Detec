"""Detailed concept renders, shown full-screen on an average phone (1080x2400, held upright).

The scene is painted at 270x600 "game pixels" and every game pixel becomes a 4x4 block
on the phone, so it stays pixel art. Bottom up: road, sidewalk, buildings, sky.

    python3 tools/concepts/make_phone_concepts.py OUT_DIR
writes OUT_DIR/phones-sheet.png and OUT_DIR/screen-01.png ... screen-10.png (1080x2400).
"""
import os
import sys
import textwrap
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 270, 600
SCALE = 4                      # 270x600 -> 1080x2400
WALK_TOP, CURB_TOP, ROAD_TOP = 430, 492, 500
BAYER = (np.array([[0, 32, 8, 40, 2, 34, 10, 42], [48, 16, 56, 24, 50, 18, 58, 26],
                   [12, 44, 4, 36, 14, 46, 6, 38], [60, 28, 52, 20, 62, 30, 54, 22],
                   [3, 35, 11, 43, 1, 33, 9, 41], [51, 19, 59, 27, 49, 17, 57, 25],
                   [15, 47, 7, 39, 13, 45, 5, 37], [63, 31, 55, 23, 61, 29, 53, 21]]) / 64.0 - 0.5)
YY, XX = np.mgrid[0:H, 0:W]


def C(h):
    if not isinstance(h, str):
        return np.asarray(h, float)
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float)


class Canvas:
    """albedo (surface colour), emissive (things that glow), wet (reflectivity), plus lights."""

    def __init__(self, rng):
        self.rng = rng
        self.alb = np.zeros((H, W, 3))
        self.emi = np.zeros((H, W, 3))
        self.wet = np.zeros((H, W))
        self.lights = []           # (x, y, colour, radius, strength)
        self.cones = []            # (x, y_top, y_bottom, spread, colour, strength)
        self.occ = np.zeros((H, W), bool)   # "solid" pixels in front of the sky

    def r(self, x0, y0, x1, y1, col, a=1.0, layer="alb"):
        x0, x1 = max(0, int(round(x0))), min(W, int(round(x1)))
        y0, y1 = max(0, int(round(y0))), min(H, int(round(y1)))
        if x1 <= x0 or y1 <= y0:
            return
        buf = self.alb if layer == "alb" else self.emi
        if layer == "add":
            self.emi[y0:y1, x0:x1] += C(col) * a
        else:
            buf[y0:y1, x0:x1] = buf[y0:y1, x0:x1] * (1 - a) + C(col) * a

    def p(self, x, y, col, a=1.0, layer="alb"):
        x, y = int(x), int(y)
        if 0 <= x < W and 0 <= y < H:
            buf = self.alb if layer == "alb" else self.emi
            buf[y, x] = buf[y, x] * (1 - a) + C(col) * a

    def light(self, x, y, col, radius, strength=1.0):
        self.lights.append((x, y, C(col), radius, strength))


# ---------------------------------------------------------------- sky + skyline
def paint_sky(cv, cfg, P):
    rng = cv.rng
    t = (YY[:WALK_TOP] / WALK_TOP) ** 1.4
    sky = P["sky_top"] * (1 - t[..., None]) + P["sky_low"] * t[..., None]
    # clouds: fractal value noise, lit from below by the city glow
    n = np.zeros((WALK_TOP, W))
    for o, amp in ((64, 0.5), (32, 0.25), (16, 0.15), (8, 0.07), (4, 0.03)):
        g = rng.random((WALK_TOP // o + 3, W // o + 3))
        img = Image.fromarray((g * 255).astype(np.uint8)).resize(((W // o + 3) * o, (WALK_TOP // o + 3) * o),
                                                                  Image.BICUBIC)
        n += np.asarray(img, float)[:WALK_TOP, :W] / 255 * amp
    n = (n - n.min()) / (n.max() - n.min())
    dens = np.clip((n - (0.62 - cfg.get("clouds", 0.6) * 0.35)) * 3.5, 0, 1)
    under = np.clip(YY[:WALK_TOP] / WALK_TOP, 0, 1)[..., None]
    cloud_col = P["cloud"] * (0.6 + 0.8 * under)
    sky = sky * (1 - dens[..., None] * 0.85) + cloud_col * dens[..., None] * 0.85
    cv.emi[:WALK_TOP] = sky            # sky is self-lit
    if "moon" in cfg:
        mx, my, mr = cfg["moon"]
        d = np.hypot(XX - mx, YY - my)
        disc = d <= mr
        shade = np.clip(1 - ((XX - mx + mr * 0.3) ** 2 + (YY - my + mr * 0.3) ** 2) / (mr * mr * 2.2), 0.55, 1)
        mtex = 0.88 + 0.12 * rng.random((H, W))
        cv.emi[disc] = (P["moon"] * shade[..., None] * mtex[..., None])[disc]
        halo = np.clip(1 - d / (mr * 5), 0, 1) ** 2.2 * 0.5
        cv.emi += halo[..., None] * P["moon"] * (1 - dens.mean())
        # clouds drift over the moon
        mask = disc[:WALK_TOP] & (dens > 0.4)
        cv.emi[:WALK_TOP][mask] = cv.emi[:WALK_TOP][mask] * 0.45 + cloud_col[mask] * 0.55
    if cfg.get("searchlight"):
        sx = cfg["searchlight"]
        dx, dy = -0.32, -1.0
        rx, ry = XX - sx, YY - 300
        along = rx * dx + ry * dy
        perp = np.abs(rx * dy - ry * dx) / np.hypot(dx, dy)
        beam = np.clip(1 - perp / np.maximum(3 + along * 0.1, 0.5), 0, 1) * (along > 0) * 0.22
        cv.emi += beam[..., None] * P["search"]
        ex, ey = sx + dx * 270, 300 + dy * 270
        spot = np.clip(1 - np.hypot((XX - ex) / 1.6, YY - ey) / 22, 0, 1) ** 1.5
        cv.emi += spot[..., None] * P["search"] * 0.55
    if cfg.get("lightning"):
        x, y = cfg["lightning"], 0
        while y < 200:
            nx = x + rng.integers(-3, 4)
            for k in range(4):
                cv.p(x + (nx - x) * k / 4, y + k, "#f0f0ff", layer="emi")
            x, y = nx, y + 4
            if rng.random() < 0.1:
                bx, by = x, y
                for k in range(rng.integers(6, 18)):
                    bx += rng.integers(-1, 3)
                    cv.p(bx, by + k, "#b0b0e0", layer="emi")


def paint_far_city(cv, cfg, P):
    rng = cv.rng
    for layer, (lo, hi, k) in enumerate(((130, 300, 0.55), (90, 230, 0.8))):
        x = -rng.integers(0, 20)
        while x < W:
            bw = rng.integers(16, 40)
            top = WALK_TOP - rng.integers(lo, hi)
            col = P["far"] * (0.7 + 0.3 * layer)
            cv.r(x, top, x + bw, WALK_TOP, col, layer="emi")
            cv.occ[max(0, top):WALK_TOP, max(0, x):min(W, x + bw)] = True
            if cfg.get("spires") and rng.random() < 0.5:
                for i in range(bw // 2):
                    cv.r(x + i, top - (bw // 2 - i) * 1.6, x + bw - i, top, col, layer="emi")
                cv.r(x + bw // 2, top - bw - 18, x + bw // 2 + 1, top, col, layer="emi")
            elif rng.random() < 0.3:
                cv.r(x + bw // 2, top - rng.integers(10, 26), x + bw // 2 + 1, top, col, layer="emi")
                if cfg.get("antenna_lights", True):
                    cv.p(x + bw // 2, top - 10, "#ff2020", layer="emi")
            elif rng.random() < 0.3:
                cv.r(x + 3, top - 6, x + bw - 3, top, col * 1.1, layer="emi")
            fw, fh = cfg.get("far_win", (1, 1))                   # window size in pixels
            for wy in range(top + 4, WALK_TOP - 4, 4 + fh):
                for wx in range(x + 2, x + bw - 1 - fw, 2 + fw):
                    if rng.random() < cfg.get("far_lit", 0.13):
                        wc = P["win_far"] if "far_win_cols" not in cfg else C(cfg["far_win_cols"][rng.integers(len(cfg["far_win_cols"]))])
                        cv.r(wx, wy, wx + fw, wy + fh, wc * (0.5 + 0.5 * rng.random()) * k, layer="emi")
            x += bw + rng.integers(-4, 3)
    if cfg.get("fog"):
        t = np.clip((YY[:WALK_TOP] - 150) / 280, 0, 1)[..., None] * cfg["fog"]
        cv.emi[:WALK_TOP] = cv.emi[:WALK_TOP] * (1 - t) + P["fog"] * t


# ---------------------------------------------------------------- near buildings
def window(cv, cfg, P, x, y, ww, wh, base, lit):
    rng = cv.rng
    trim = base * 1.35 if cfg.get("texture") != "stone" else base * 0.75
    cv.r(x - 2, y - 4, x + ww + 2, y - 1, base * 1.25)           # lintel
    cv.r(x - 2, y - 1, x + ww + 2, y, base * 0.6)
    cv.r(x - 1, y, x + ww + 1, y + wh, trim)                      # frame
    cv.r(x - 3, y + wh, x + ww + 3, y + wh + 2, base * 1.45)      # sill
    cv.r(x - 3, y + wh + 2, x + ww + 3, y + wh + 3, base * 0.45)  # sill shadow
    gx0, gy0, gx1, gy1 = x, y + 1, x + ww, y + wh - 1
    if lit:
        wc = P["win"] if rng.random() > 0.25 else P.get("win2", P["win"])
        g = np.linspace(1.0, 0.65, gy1 - gy0)[:, None, None]
        cv.emi[gy0:gy1, gx0:gx1] = wc * g * (0.75 + 0.25 * rng.random())
        cv.alb[gy0:gy1, gx0:gx1] = 0
        kind = rng.random()
        if kind < 0.35:      # curtains half drawn
            cw = ww // 3
            for side in (gx0, gx1 - cw):
                for xx in range(side, side + cw):
                    fold = 0.35 + 0.15 * ((xx - side) % 2)
                    cv.r(xx, gy0, xx + 1, gy1, wc * fold, layer="emi")
        elif kind < 0.6:     # venetian blinds
            for by in range(gy0, gy1, 2):
                cv.r(gx0, by, gx1, by + 1, wc * 0.45, layer="emi")
        elif kind < 0.7:     # someone standing at the window
            sx = gx0 + rng.integers(2, max(3, ww - 5))
            cv.r(sx, gy0 + 4, sx + 4, gy1, (8, 8, 10), layer="emi")
            cv.r(sx + 1, gy0 + 1, sx + 3, gy0 + 4, (8, 8, 10), layer="emi")
        elif kind < 0.8:     # table lamp
            lx = gx0 + rng.integers(2, max(3, ww - 4))
            cv.r(lx, gy1 - 6, lx + 4, gy1 - 3, wc * 1.4, layer="emi")
            cv.r(lx + 1, gy1 - 3, lx + 3, gy1, (20, 16, 12), layer="emi")
        cv.light(x + ww / 2, y + wh + 4, wc, 22, 0.35)
    else:
        cv.r(gx0, gy0, gx1, gy1, P["win_off"])
        # reflection of the sky: diagonal sheen
        for k in range(min(ww, wh)):
            cv.p(gx0 + k, gy0 + k * 2, P["sky_low"] * 0.8, 0.5, layer="emi")
            cv.p(gx0 + k + 1, gy0 + k * 2, P["sky_low"] * 0.5, 0.4, layer="emi")
        cv.wet[gy0:gy1, gx0:gx1] = 0.3
    # mullions
    mid = gy0 + (gy1 - gy0) * 2 // 5
    cv.r(gx0, mid, gx1, mid + 1, trim, layer="alb")
    cv.emi[mid, gx0:gx1] *= 0.15
    cv.r(gx0 + ww // 2, gy0, gx0 + ww // 2 + 1, mid, trim)
    cv.emi[gy0:mid, gx0 + ww // 2] *= 0.15
    # grime streak under the sill
    for k in range(rng.integers(0, 12)):
        cv.p(x + rng.integers(0, ww), y + wh + 3 + k, base * 0.55, 0.5)
    # AC unit or flower box
    roll = rng.random()
    if roll < 0.12:
        cv.r(x + 2, y + wh - 9, x + ww - 2, y + wh, (70, 72, 74))
        for gy in range(y + wh - 8, y + wh, 2):
            cv.r(x + 3, gy, x + ww - 3, gy + 1, (40, 42, 44))
        cv.r(x + 2, y + wh - 9, x + ww - 2, y + wh - 8, (110, 112, 115))
    elif roll < 0.2:
        cv.r(x - 1, y + wh - 4, x + ww + 1, y + wh, (60, 36, 24))
        for k in range(ww + 2):
            if rng.random() < 0.7:
                cv.p(x - 1 + k, y + wh - 5 - rng.integers(0, 3), (40, 70, 36))


def facade_texture(cv, cfg, P, x0, x1, top, base):
    rng = cv.rng
    tex = cfg.get("texture", "brick")
    xs = slice(max(0, x0), min(W, x1))
    region = cv.alb[top:WALK_TOP, xs]
    hh, ww = region.shape[:2]
    gy, gx = np.mgrid[0:hh, 0:ww]
    gx = gx + max(0, x0) - x0
    if tex == "brick":
        row = gy // 4
        brick_id = (gx + (row % 2) * 4) // 8 + row * 97
        jitter = np.sin(brick_id * 12.9898) * 43758.5453 % 1
        col = base * (0.82 + 0.3 * jitter)[..., None]
        mortar = (gy % 4 == 3) | ((gx + (row % 2) * 4) % 8 == 7)
        col[mortar] = base * 0.55 + 20
    elif tex == "stone":
        row = gy // 9
        sid = (gx + (row % 2) * 7) // 14 + row * 53
        jitter = np.sin(sid * 7.233) * 1e4 % 1
        col = base * (0.85 + 0.22 * jitter)[..., None]
        col *= (0.92 + 0.1 * rng.random((hh, ww)))[..., None]
        joint = (gy % 9 == 8) | ((gx + (row % 2) * 7) % 14 == 13)
        col[joint] = base * 0.6
    else:
        col = base * (0.8 + 0.3 * rng.random((hh, ww)))[..., None]
        for _ in range(ww // 6):
            sx = rng.integers(0, ww)
            col[:, sx:sx + 1] *= 0.88
    # dirt: darker toward the street, water stains from the roof
    dirt = 1 - 0.35 * (gy / hh) ** 2
    col *= dirt[..., None]
    for _ in range(cfg.get("grime", 4) + ww // 20):
        sx = rng.integers(0, ww)
        ln = rng.integers(10, 80)
        sy = rng.integers(0, max(1, hh - ln))
        wv = rng.integers(1, 4)
        col[sy:sy + ln, sx:sx + wv] *= np.linspace(0.6, 1, ln)[:, None, None]
    cv.alb[top:WALK_TOP, xs] = col
    cv.occ[top:WALK_TOP, xs] = True


def paint_building(cv, cfg, P, x0, x1, top, base):
    rng = cv.rng
    base = C(base)
    facade_texture(cv, cfg, P, x0, x1, top, base)
    # cornice with dentils
    cv.r(x0 - 3, top - 5, x1 + 3, top - 1, base * 1.3)
    cv.r(x0 - 3, top - 6, x1 + 3, top - 5, base * 1.6)
    for dx in range(x0 - 2, x1 + 2, 3):
        cv.r(dx, top - 1, dx + 2, top + 2, base * 1.15)
    cv.r(x0 - 3, top + 2, x1 + 3, top + 4, base * 0.4)
    cv.occ[max(0, top - 6):top, max(0, x0 - 3):min(W, x1 + 3)] = True
    if cfg.get("spires"):
        for gx in (x0 + 4, x1 - 14):     # gargoyle perches + finials
            cv.r(gx, top - 22, gx + 10, top - 6, base * 1.1)
            cv.r(gx + 2, top - 30, gx + 8, top - 22, base * 1.05)
            cv.r(gx + 4, top - 38, gx + 6, top - 30, base)
            cv.r(gx - 4, top - 12, gx + 2, top - 8, base * 0.9)   # gargoyle head
            cv.p(gx - 4, top - 11, "#c0d080", layer="emi")
            cv.occ[max(0, top - 38):top, max(0, gx - 4):gx + 10] = True
    elif rng.random() < 0.5:             # water tower
        tx = x0 + rng.integers(8, max(9, x1 - x0 - 36))
        wood = C("#3a2c22")
        cv.r(tx, top - 34, tx + 26, top - 14, wood)
        for k in range(tx, tx + 26, 3):
            cv.r(k, top - 34, k + 1, top - 14, wood * 0.7)
        for k in (top - 30, top - 22):
            cv.r(tx, k, tx + 26, k + 1, (30, 30, 32))
        for k in range(14):
            cv.r(tx + 13 - k, top - 48 + k, tx + 13 + k, top - 47 + k, wood * 0.8)
        for lx in (tx + 2, tx + 12, tx + 22):
            cv.r(lx, top - 14, lx + 2, top - 6, (28, 28, 30))
        cv.occ[max(0, top - 48):top, max(0, tx):tx + 26] = True
    # windows
    ww, wh, fh = cfg.get("win", (14, 22)), 0, 0
    ww, wh = cfg.get("win_size", (14, 22))
    fh = wh + 14
    cols = max(1, (x1 - x0 - 12) // (ww + 12))
    span = cols * ww + (cols - 1) * 12
    sx = x0 + (x1 - x0 - span) // 2
    gf_top = WALK_TOP - cfg.get("gf_h", 52)
    y = top + 14
    while y + wh < gf_top - 8:
        for c in range(cols):
            window(cv, cfg, P, sx + c * (ww + 12), y, ww, wh, base, rng.random() < cfg.get("lit", 0.3))
        y += fh
    # belt course over the ground floor
    cv.r(x0, gf_top - 6, x1, gf_top - 2, base * 1.3)
    cv.r(x0, gf_top - 2, x1, gf_top, base * 0.45)
    # drainpipe
    px = x1 - 4 if rng.random() < 0.5 else x0 + 2
    cv.r(px, top + 2, px + 2, WALK_TOP, (38, 40, 42))
    cv.r(px, top + 2, px + 1, WALK_TOP, (70, 72, 76))
    for by in range(top + 10, WALK_TOP, 30):
        cv.r(px - 1, by, px + 3, by + 2, (28, 28, 30))
    cv.wet[top:WALK_TOP, px:px + 2] = 0.6
    return gf_top, cols, sx, ww, fh


def fire_escape(cv, x, top, bottom, fh, P):
    iron = C("#1c1c1f")
    hi = C("#3a3a40")
    for y in range(top, bottom, fh):
        cv.r(x, y, x + 40, y + 2, iron)
        cv.r(x, y, x + 40, y + 1, hi)
        for k in range(x, x + 41, 4):
            cv.r(k, y - 9, k + 1, y, iron)
        cv.r(x, y - 10, x + 40, y - 9, iron)
        for k in range(fh - 2):                 # stair to the next platform
            cv.p(x + 6 + k * 26 // fh, y + 2 + k, iron)
            cv.p(x + 7 + k * 26 // fh, y + 2 + k, hi)
    # drop ladder
    cv.r(x + 34, bottom, x + 35, bottom + 26, iron)
    cv.r(x + 39, bottom, x + 40, bottom + 26, iron)
    for k in range(bottom, bottom + 26, 3):
        cv.r(x + 34, k, x + 40, k + 1, iron)


def storefront(cv, cfg, P, x0, x1, gf_top, base):
    rng = cv.rng
    sign_col = None
    inner_l, inner_r = x0 + 6, x1 - 6
    door_w = cfg.get("door_w", 16)
    door_x = inner_l + 4 if rng.random() < 0.5 else inner_r - door_w - 4
    lit = rng.random() < cfg.get("shop_lit", 0.75)
    sc = P.get("shop", P["win"])
    # sign board
    sb0, sb1 = gf_top + 2, gf_top + 12
    cv.r(inner_l, sb0, inner_r, sb1, base * 0.5)
    cv.r(inner_l, sb0, inner_r, sb0 + 1, base * 1.2)
    letters = rng.integers(5, 11)
    lx = (inner_l + inner_r) // 2 - letters * 3
    neon = cfg.get("board_neon")
    for i in range(letters):
        if rng.random() < 0.9:
            colr = C(neon) if neon else C("#d8c8a0") * 0.8
            cv.r(lx + i * 6, sb0 + 3, lx + i * 6 + 4, sb1 - 2, colr, layer="emi" if neon else "alb")
            if rng.random() < 0.5:
                cv.r(lx + i * 6 + 1, sb0 + 4, lx + i * 6 + 3, sb1 - 3, base * 0.5,
                     layer="emi" if neon else "alb")
    if neon:
        cv.emi[sb0 + 4:sb1 - 3] *= 1
        cv.light((inner_l + inner_r) / 2, sb1, neon, 40, 0.6)
        sign_col = neon
    # display window(s)
    gy0, gy1 = sb1 + 4, WALK_TOP - 6
    segs = [(inner_l, door_x - 3), (door_x + door_w + 3, inner_r)]
    for a, b in segs:
        if b - a < 8:
            continue
        cv.r(a - 1, gy0 - 1, b + 1, gy1 + 1, (24, 22, 22))
        if lit:
            g = np.linspace(0.75, 1.0, gy1 - gy0)[:, None, None]
            cv.emi[gy0:gy1, a:b] = sc * g * 0.85
            cv.alb[gy0:gy1, a:b] = 0
            for shelf in range(gy0 + 8, gy1 - 2, 9):     # shelves with goods
                cv.r(a + 1, shelf, b - 1, shelf + 1, sc * 0.35, layer="emi")
                for k in range(a + 2, b - 2, 3):
                    if rng.random() < 0.45:
                        h = rng.integers(1, 7)
                        cv.r(k, shelf - h, k + 2, shelf, sc * (0.3 + 0.4 * rng.random()), layer="emi")
            cv.light((a + b) / 2, WALK_TOP + 4, sc, 46, 0.8)
        else:
            cv.r(a, gy0, b, gy1, P["win_off"])
            for k in range(0, gy1 - gy0, 2):
                cv.p(a + k // 2 + 2, gy0 + k, P["sky_low"] * 0.7, 0.5, layer="emi")
            cv.wet[gy0:gy1, a:b] = 0.4
        cv.r(a, gy1, b, gy1 + 6, base * 0.7)          # bulkhead
        cv.r(a, gy1, b, gy1 + 1, base * 1.2)
    # recessed door
    cv.r(door_x - 2, gy0 - 2, door_x + door_w + 2, WALK_TOP, (18, 14, 12))
    cv.r(door_x, gy0, door_x + door_w, WALK_TOP - 1, C("#2a1e16"))
    door_h = WALK_TOP - gy0
    cv.r(door_x + 3, gy0 + 3, door_x + door_w - 3, gy0 + int(door_h * 0.45), sc * 0.5 if lit else P["win_off"],
         layer="emi" if lit else "alb")
    cv.r(door_x + door_w - 5, gy0 + int(door_h * 0.6), door_x + door_w - 3, gy0 + int(door_h * 0.6) + 2, (190, 160, 90))
    if door_h > 50:   # panel moulding on big doors
        cv.r(door_x + 3, gy0 + int(door_h * 0.52), door_x + door_w - 3, WALK_TOP - 5, C("#2a1e16") * 1.3)
        cv.r(door_x + 4, gy0 + int(door_h * 0.52) + 1, door_x + door_w - 4, WALK_TOP - 6, C("#2a1e16") * 0.85)
    cv.doors = getattr(cv, "doors", []) + [dict(x=int(door_x), y=int(gy0), w=int(door_w), h=int(WALK_TOP - 1 - gy0),
                                                lit=bool(lit), color=[int(v) for v in np.clip(sc, 0, 255)])]
    cv.r(door_x - 3, WALK_TOP - 2, door_x + door_w + 3, WALK_TOP, base * 0.9)   # step
    # awning
    awn = P.get("awning")
    if awn is not None and rng.random() < cfg.get("awnings", 0.6):
        a0, a1 = inner_l - 3, inner_r + 3
        ay = gf_top + 13
        for k in range(10):
            for xx in range(a0 - k // 3, a1 + k // 3):
                stripe = ((xx - a0) // 5) % 2
                colr = awn * (0.55 + 0.45 * stripe) * (1.05 - k * 0.04)
                cv.p(xx, ay + k, colr)
        for xx in range(a0 - 3, a1 + 3):        # scalloped edge
            cv.p(xx, ay + 10 + (xx % 4 == 0), awn * 0.4)
        cv.r(a0 - 3, ay + 11, a1 + 3, ay + 14, (0, 0, 0), 0.4)
        cv.wet[ay:ay + 10, max(0, a0):min(W, a1)] = 0.5
        cv.drips = getattr(cv, "drips", []) + [(a0, a1, ay + 11)]
    return sign_col


def blade_sign(cv, x, y, h, col, P):
    col = C(col)
    cv.r(x - 6, y + 3, x, y + 5, (30, 30, 32))
    cv.r(x - 6, y + h - 5, x, y + h - 3, (30, 30, 32))
    cv.r(x, y, x + 10, y + h, (14, 12, 16))
    cv.r(x, y, x + 10, y + 1, (60, 60, 64))
    for k in range(y + 3, y + h - 3, 7):
        cv.r(x + 2, k, x + 8, k + 5, col, layer="emi")
        cv.r(x + 4, k + 1, x + 6, k + 4, col * 0.25, layer="emi")
    cv.r(x + 1, y + 1, x + 9, y + 2, col * 0.8, layer="emi")
    cv.r(x + 1, y + h - 2, x + 9, y + h - 1, col * 0.8, layer="emi")
    cv.light(x + 5, y + h / 2, col, h * 1.3, 1.0)


# ---------------------------------------------------------------- street level
def paint_street(cv, cfg, P):
    rng = cv.rng
    walk = P["walk"]
    # sidewalk slabs
    for y in range(WALK_TOP, CURB_TOP):
        t = (y - WALK_TOP) / (CURB_TOP - WALK_TOP)
        cv.alb[y] = walk * (0.8 + 0.2 * t)
    cv.alb[WALK_TOP:CURB_TOP] *= (0.88 + 0.16 * rng.random((CURB_TOP - WALK_TOP, W)))[..., None]
    for y in (WALK_TOP + 20, WALK_TOP + 42):
        cv.r(0, y, W, y + 1, walk * 0.55)
    for x in range(-((WALK_TOP) % 30), W, 30):
        for y in range(WALK_TOP, CURB_TOP):
            cv.p(x + (y - WALK_TOP) * 0.35, y, walk * 0.55)      # slight perspective
    for _ in range(8):                                             # cracks
        x, y = rng.integers(0, W), rng.integers(WALK_TOP + 2, CURB_TOP - 2)
        for k in range(rng.integers(4, 12)):
            cv.p(x, y, walk * 0.45)
            x += rng.integers(-1, 2)
            y += rng.integers(0, 2)
    cv.r(0, WALK_TOP, W, WALK_TOP + 2, (0, 0, 0), 0.35)          # contact shadow at walls
    # curb
    cv.r(0, CURB_TOP, W, CURB_TOP + 2, walk * 1.25)
    cv.r(0, CURB_TOP + 2, W, ROAD_TOP, walk * 0.6)
    # road
    road = P["road"]
    for y in range(ROAD_TOP, H):
        t = (y - ROAD_TOP) / (H - ROAD_TOP)
        cv.alb[y] = road * (0.85 + 0.25 * t)
    agg = rng.random((H - ROAD_TOP, W))
    cv.alb[ROAD_TOP:] *= (0.82 + 0.28 * agg)[..., None]
    cv.alb[ROAD_TOP:][agg > 0.97] *= 1.5
    for y0 in (530, 575):                                          # tyre polish
        cv.alb[y0:y0 + 8] *= 0.85
    # gutter + worn lane dashes
    cv.r(0, ROAD_TOP, W, ROAD_TOP + 4, road * 0.6)
    for x in range(-10, W, 46):
        for y in range(556, 560):
            for k in range(26):
                if rng.random() < 0.85:
                    cv.p(x + k + (y - 556), y, P["lane"] * (0.7 + 0.3 * rng.random()))
    # storm drain and manhole
    for dx0 in cfg.get("drains", [30]):
        cv.r(dx0, CURB_TOP + 1, dx0 + 22, ROAD_TOP + 2, (12, 12, 12))
        for k in range(dx0 + 1, dx0 + 22, 3):
            cv.r(k, CURB_TOP + 2, k + 1, ROAD_TOP + 2, (45, 45, 48))
    my = 584
    for mx in cfg.get("manholes", [190]):
        for y in range(-5, 6):
            for x in range(-16, 17):
                if (x / 16) ** 2 + (y / 5) ** 2 <= 1:
                    v = 0.6 if (x + y) % 3 == 0 else 0.8
                    cv.p(mx + x, my + y, road * v + 10)
    # wetness
    wet = cfg.get("wet", 1.0)
    cv.wet[WALK_TOP:CURB_TOP] = 0.25 * wet
    cv.wet[ROAD_TOP:] = (0.35 + 0.15 * rng.random((H - ROAD_TOP, W))) * wet
    for _ in range(cfg.get("puddles", 9)):
        px, py = rng.integers(-10, W), rng.integers(ROAD_TOP + 6, H - 4)
        pw, ph = rng.integers(16, 60), rng.integers(2, 6)
        m = ((XX - px) / pw) ** 2 + ((YY - py) / ph) ** 2 <= 1
        cv.wet[m] = 0.85 * wet
        cv.alb[m] *= 0.5
    for _ in range(3):
        px, py = rng.integers(0, W), rng.integers(WALK_TOP + 8, CURB_TOP - 4)
        m = ((XX - px) / rng.integers(8, 22)) ** 2 + ((YY - py) / 3) ** 2 <= 1
        cv.wet[m] = 0.7 * wet
        cv.alb[m] *= 0.6


def street_lamp(cv, x, P, cfg):
    iron = C("#18181b")
    hi = C("#34343a")
    lamp = P["lamp"]
    base_y = cfg.get("lamp_base", CURB_TOP - 6)
    cv.r(x - 4, base_y - 6, x + 4, base_y, iron)
    cv.r(x - 3, base_y - 10, x + 3, base_y - 6, iron)
    cv.r(x - 1, 300, x + 2, base_y - 10, iron)
    cv.r(x - 1, 300, x, base_y - 10, hi)
    for k in (330, 370):
        cv.r(x - 2, k, x + 3, k + 2, iron)
    # lantern
    cv.r(x - 6, 286, x + 7, 288, iron)
    cv.r(x - 5, 288, x + 6, 300, iron)
    cv.r(x - 4, 289, x + 5, 299, lamp, layer="emi")
    cv.r(x - 1, 289, x + 2, 299, lamp * 1.3, layer="emi")
    cv.r(x - 3, 283, x + 4, 286, iron)
    cv.r(x, 280, x + 1, 283, iron)
    cv.occ[280:base_y, x - 6:x + 7] = True
    cv.light(x, 294, lamp, 230, 1.5 * cfg.get("lamp_power", 1.0))
    cv.light(x, CURB_TOP - 10, lamp, 80, 0.9 * cfg.get("lamp_power", 1.0))   # pool of light on the pavement
    cv.cones.append((x, 300, H, 0.55, lamp, 0.35 * cfg.get("cone", 1.0)))


def hydrant(cv, x):
    red = C("#7a1612")
    y = CURB_TOP - 4
    cv.r(x - 4, y - 2, x + 5, y, red * 0.6)
    cv.r(x - 3, y - 16, x + 4, y - 2, red)
    cv.r(x - 3, y - 16, x - 2, y - 2, red * 1.5)
    cv.r(x - 5, y - 12, x + 6, y - 9, red * 0.8)
    cv.r(x - 2, y - 19, x + 3, y - 16, red * 0.9)
    cv.p(x, y - 20, red)
    cv.occ[y - 20:y, x - 5:x + 6] = True


def trash_can(cv, x):
    m = C("#3c3e40")
    y = CURB_TOP - 6
    for k in range(22):
        cv.r(x - 7 + k // 11, y - k, x + 7 - k // 11, y - k + 1, m * (0.8 + 0.2 * ((k % 4) == 0)))
    for xx in range(x - 6, x + 7, 3):
        cv.r(xx, y - 21, xx + 1, y, m * 0.6)
    cv.r(x - 8, y - 23, x + 8, y - 21, m * 1.3)
    cv.r(x - 2, y - 25, x + 2, y - 23, m)
    cv.r(x + 3, y - 24, x + 9, y - 22, (190, 180, 160))    # newspaper sticking out
    cv.occ[y - 25:y, x - 8:x + 9] = True


def detective(cv, x, cfg, P):
    """About 22x64 game pixels. x is the left edge; stands on the sidewalk."""
    coat = C(cfg.get("coat", "#3a3026"))
    dark = coat * 0.55
    hat = C("#1c1916")
    skin = C("#b08068")
    y = CURB_TOP - 14        # feet
    # ground shadow
    for k in range(-14, 22):
        cv.p(x + 4 + k, y + 1, (0, 0, 0), 0.4 * (1 - abs(k - 4) / 18))
    cv.r(x + 4, y - 3, x + 10, y, (12, 10, 10))     # shoes
    cv.r(x + 12, y - 3, x + 19, y, (12, 10, 10))
    cv.r(x + 5, y - 3, x + 6, y - 2, (60, 55, 50))
    cv.r(x + 5, y - 14, x + 9, y - 3, (26, 24, 26))  # trousers
    cv.r(x + 13, y - 14, x + 17, y - 3, (26, 24, 26))
    # coat: flared skirt, body, shoulders
    for k in range(26):
        flare = k // 6
        cv.r(x + 3 - flare, y - 14 - k, x + 19 + flare, y - 13 - k, coat)
    cv.r(x + 2, y - 52, x + 20, y - 38, coat)
    cv.r(x + 1, y - 50, x + 21, y - 44, coat)        # shoulders
    cv.r(x + 3, y - 32, x + 19, y - 30, dark)          # belt
    cv.r(x + 10, y - 32, x + 13, y - 30, (120, 100, 60))
    for k in range(18):                                # overlap seam + lapel
        cv.p(x + 11 + (k < 8) * (8 - k) // 3, y - 50 + k, dark)
    cv.r(x + 11, y - 30, x + 12, y - 14, dark)
    for k in range(12):                                # folds
        cv.p(x + 6, y - 28 + k, coat * 0.75)
        cv.p(x + 16, y - 26 + k, coat * 0.75)
    cv.r(x + 1, y - 46, x + 4, y - 26, coat * 0.85)    # arms (hands in pockets)
    cv.r(x + 18, y - 46, x + 21, y - 26, coat * 0.85)
    cv.r(x + 2, y - 28, x + 5, y - 25, dark)
    cv.r(x + 17, y - 28, x + 20, y - 25, dark)
    cv.r(x + 4, y - 56, x + 18, y - 50, coat * 1.05)   # upturned collar
    cv.r(x + 7, y - 54, x + 15, y - 51, dark)
    # head
    cv.r(x + 7, y - 61, x + 15, y - 54, skin)
    cv.r(x + 7, y - 61, x + 15, y - 59, skin * 0.45)   # brim shadow
    cv.p(x + 9, y - 58, skin * 0.3)
    cv.p(x + 13, y - 58, skin * 0.3)
    cv.r(x + 8, y - 56, x + 14, y - 54, skin * 0.6)    # stubble
    # fedora
    cv.r(x + 3, y - 63, x + 20, y - 61, hat)
    cv.r(x + 6, y - 70, x + 17, y - 63, hat)
    cv.r(x + 6, y - 65, x + 17, y - 63, C("#6a1a14") if cfg.get("red_band") else hat * 2.0)
    cv.r(x + 10, y - 70, x + 13, y - 69, hat * 0.5)    # pinch
    cv.r(x + 3, y - 63, x + 20, y - 62, hat * 1.8)
    cv.occ[y - 70:y, x:x + 22] = True
    for k in range(y - 62, y - 14):          # rim light on the lamp side
        cv.p(x + 1 + (k > y - 50) * 0 - (k > y - 40) * (k - (y - 40)) // 6, k, coat * 2.2, 0.8)
    cv.r(x + 3, y - 63, x + 12, y - 62, hat * 3.5)
    if cfg.get("smoke"):
        cv.p(x + 15, y - 55, (255, 140, 60), layer="emi")
        cv.p(x + 16, y - 55, (220, 200, 180))
        cv.light(x + 15, y - 55, (255, 120, 40), 8, 0.6)
        cv.smoke = (x + 16, y - 57)
    if cfg.get("umbrella"):
        uc = C(cfg["umbrella"])
        for i in range(-12, 35):
            arc = int(10 - ((i - 11) / 23) ** 2 * 10)
            cv.r(x + i, y - 74 - arc, x + i + 1, y - 72, uc * (0.8 + 0.2 * ((i + 12) % 8 < 4)))
        cv.r(x + 11, y - 82, x + 12, y - 74 - 9, uc)
        cv.r(x + 19, y - 74, x + 20, y - 40, (30, 30, 30))
        cv.occ[y - 86:y - 70, x - 12:x + 35] = True


def car(cv, x, cfg, P):
    body = C(cfg.get("car_col", "#30343e")) * 1.3
    y = 588                          # wheel bottom
    chrome = C("#9a9aa0")
    # lower body
    for k in range(22):
        bulge = 1 if 4 < k < 18 else 0
        cv.r(x - bulge, y - 8 - k, x + 118 + bulge, y - 7 - k, body * (0.75 + 0.5 * (k > 12)))
    # cabin
    for k in range(18):
        inset = max(0, 18 - k) // 2
        cv.r(x + 26 + inset, y - 30 - k, x + 86 - inset // 2, y - 29 - k, body * 1.05)
    glass = P["sky_low"] * 0.45
    cv.r(x + 34, y - 45, x + 56, y - 32, glass, layer="emi")
    cv.r(x + 59, y - 45, x + 80, y - 32, glass, layer="emi")
    for k in range(10):
        cv.p(x + 38 + k, y - 44 + k, P["sky_low"] * 0.9, 0.6, layer="emi")
        cv.p(x + 62 + k, y - 44 + k, P["sky_low"] * 0.9, 0.6, layer="emi")
    cv.r(x + 56, y - 46, x + 59, y - 30, body * 0.8)
    cv.r(x + 26, y - 30, x + 92, y - 29, body * 1.8)      # belt line highlight
    cv.r(x - 2, y - 12, x + 120, y - 9, chrome)           # bumpers/trim
    cv.r(x - 2, y - 12, x + 120, y - 11, chrome * 1.4)
    cv.r(x + 30, y - 20, x + 90, y - 19, chrome * 0.8)
    cv.wet[y - 48:y - 8, max(0, x):min(W, x + 118)] = 0.5
    for wx in (x + 14, x + 90):                            # wheels
        for yy in range(-9, 10):
            for xx in range(-9, 10):
                d = np.hypot(xx, yy)
                if d <= 9:
                    colr = (10, 10, 10) if d > 5 else ((150, 150, 155) if d < 2 else (70, 70, 74))
                    cv.p(wx + xx, y - 9 + yy, colr)
        cv.r(wx - 11, y - 20, wx + 11, y - 18, body * 0.4)
    cv.r(x - 2, y - 26, x + 4, y - 20, (255, 244, 210), layer="emi")    # headlight
    cv.light(x - 30, y - 18, (255, 240, 200), 70, 1.2)
    cv.cones.append((x - 2, y - 23, H, -2.5, C("#fff0c8"), 0.15))
    cv.r(x + 114, y - 26, x + 119, y - 20, (220, 20, 20), layer="emi")  # tail light
    cv.light(x + 118, y - 22, (255, 20, 20), 30, 0.7)
    cv.occ[y - 48:y, max(0, x - 2):min(W, x + 120)] = True
    if cfg.get("siren"):
        cv.r(x + 48, y - 51, x + 55, y - 47, (255, 30, 30), layer="emi")
        cv.r(x + 56, y - 51, x + 63, y - 47, (40, 70, 255), layer="emi")
        cv.light(x + 50, y - 50, (255, 20, 20), 110, 1.4)
        cv.light(x + 60, y - 50, (30, 60, 255), 110, 1.4)


# ---------------------------------------------------------------- lighting + post
def compose(cv, cfg, P):
    amb = P.get("ambient", C("#2a2c34")) if "ambient" in P else C("#30323a")
    L = np.ones((H, W, 3)) * amb / 255.0
    for (x, y, col, rad, s) in cv.lights:
        d2 = ((XX - x) ** 2 + (YY - y) ** 2) / (rad * rad)
        f = s / (1 + 12 * d2) * np.clip(1 - d2, 0, 1)
        L += f[..., None] * col / 255.0
    for (x, yt, yb, spread, col, s) in cv.cones:
        t = (YY - yt)
        inside = t > 0
        if spread > 0:
            wdt = 2 + t * spread
            f = np.clip(1 - np.abs(XX - x) / wdt, 0, 1) ** 1.3 * inside * s * np.clip(1 - t / 260, 0, 1)
        else:   # headlight beam pointing left
            dist = x - XX
            wdt = 3 + np.clip(dist, 0, None) * 0.18
            f = np.clip(1 - np.abs(YY - yt - dist * 0.05) / wdt, 0, 1) * (dist > 0) * s * np.clip(1 - dist / 200, 0, 1)
        L += f[..., None] * col / 255.0
        cv.emi += f[..., None] * col * 0.12 * cfg.get("haze", 1.0)    # light shafts in rain
    img = cv.alb * L + cv.emi
    # wet reflections: mirror bright things above each wet surface
    src = img.copy()
    soft = np.clip(src - 60, 0, 255)
    soft = np.asarray(Image.fromarray(soft.astype(np.uint8)).filter(ImageFilter.BoxBlur(1)), float)
    for (lo, hi_, axis) in ((ROAD_TOP, H, ROAD_TOP), (WALK_TOP, CURB_TOP, WALK_TOP)):
        for y in range(lo, hi_):
            sy = 2 * axis - y - 2
            if sy < 0:
                continue
            ripple = int(np.sin(y * 0.8) * 1.5 + np.sin(y * 2.3) * 0.8)
            row = np.roll(soft[sy], ripple, axis=0)
            fade = 1 - (y - lo) / (hi_ - lo) * 0.6
            img[y] += row * cv.wet[y][:, None] * fade * 0.75
    # long vertical light streaks on wet asphalt under lamps / signs
    bright = np.clip(src.max(axis=2) - 200, 0, None) / 55
    cols = bright[:ROAD_TOP].sum(axis=0)
    for x in np.nonzero(cols > 3)[0]:
        ys = np.nonzero(bright[:ROAD_TOP, x] > 0.3)[0]
        if len(ys) == 0:
            continue
        colr = src[ys, x].mean(axis=0)
        k = np.arange(ROAD_TOP, H)
        a = 0.12 * (1 - (k - ROAD_TOP) / (H - ROAD_TOP)) * min(1.0, cols[x] / 6)
        img[ROAD_TOP:, x] += colr * (a * cv.wet[ROAD_TOP:, x])[:, None]
    return img


def weather(cv, img, cfg, P):
    rng = cv.rng
    lum = np.clip(img.mean(axis=2) / 255, 0, 1)
    rain = cfg.get("rain", 0)
    if rain:
        rc = P.get("rain", C("#a0b0c8"))
        for _ in range(int(rain * 1500)):
            x, y = rng.integers(-30, W), rng.integers(-20, H)
            ln = rng.integers(5, 14)
            near = rng.random()
            a = 0.06 + 0.24 * near
            for k in range(ln):
                xx, yy = int(x + k * 0.3), y + k
                if 0 <= xx < W and 0 <= yy < H:
                    boost = 0.6 + 2.2 * lum[yy, xx]       # drops catch the light
                    img[yy, xx] = img[yy, xx] * (1 - a) + rc * boost * a
        for _ in range(int(rain * 110)):                   # splashes
            x, y = rng.integers(0, W), rng.integers(WALK_TOP, H)
            for dx, dy, a in ((-1, 0, 0.2), (1, 0, 0.2), (0, -1, 0.3)):
                if 0 <= x + dx < W and 0 <= y + dy < H:
                    img[y + dy, x + dx] = img[y + dy, x + dx] * (1 - a) + rc * (0.8 + lum[y, x]) * a
        for (a0, a1, ay) in getattr(cv, "drips", []):       # drips off awnings
            for _ in range(int((a1 - a0) / 6)):
                x = rng.integers(max(0, a0), min(W, a1))
                y = ay + rng.integers(0, 30)
                if y < H:
                    img[y:y + 2, x] = img[y:y + 2, x] * 0.5 + rc * 0.6
    if cfg.get("snow"):
        for _ in range(int(cfg["snow"] * 1400)):
            x, y = rng.integers(0, W), rng.integers(0, H)
            s = rng.random()
            img[y, x] = img[y, x] * (1 - 0.8 * s) + C("#e8eaf0") * 0.8 * s
            if s > 0.85 and x + 1 < W:
                img[y, x + 1] = img[y, x + 1] * 0.5 + C("#e8eaf0") * 0.5
        # snow on ledges: any solid pixel with sky above it gets a cap
        solid = cv.occ
        cap = solid & ~np.roll(solid, 1, axis=0)
        cap[:2] = False
        img[cap] = img[cap] * 0.2 + C("#c8ccd4") * 0.8
        img[WALK_TOP:WALK_TOP + 3] = img[WALK_TOP:WALK_TOP + 3] * 0.3 + C("#b0b4bc") * 0.7
        img[CURB_TOP - 2:CURB_TOP + 1] = img[CURB_TOP - 2:CURB_TOP + 1] * 0.3 + C("#c8ccd4") * 0.7
    for sx in cfg.get("steam", []):
        for _ in range(900):
            k = rng.random() ** 0.7
            y = int(H - 14 - k * 200)
            x = int(sx + rng.normal(0, 3 + k * 22) + np.sin(k * 6) * 10)
            if 0 <= x < W and 0 <= y < H:
                a = 0.10 * (1 - k)
                img[y, x] = img[y, x] * (1 - a) + (C("#c8c8cc") * (0.5 + lum[y, x])) * a
    if hasattr(cv, "smoke"):
        x0, y0 = cv.smoke
        for k in range(40):
            x = int(x0 + np.sin(k * 0.35) * 2 + k * 0.15)
            y = y0 - k
            if 0 <= y < H and 0 <= x < W:
                img[y, x] = img[y, x] * 0.8 + C("#a0a0a0") * 0.2
    if cfg.get("fog_low"):
        t = np.clip((YY - 250) / 250, 0, 1)[..., None] * cfg["fog_low"]
        img = img * (1 - t) + P["fog"] * (0.6 + 0.8 * lum[..., None]) * t
    return img


def post(img, cfg, P, rng):
    # bloom
    bright = np.clip(img - 150, 0, 255)
    b = Image.fromarray(np.clip(bright, 0, 255).astype(np.uint8))
    bl = np.asarray(b.filter(ImageFilter.GaussianBlur(5)), float)
    bl2 = np.asarray(b.filter(ImageFilter.GaussianBlur(14)), float)
    img = img + bl * 0.7 + bl2 * 0.6
    if cfg.get("mono"):
        g = img @ np.array([0.3, 0.59, 0.11])
        out = np.repeat(g[..., None], 3, axis=2)
        r, gg, bb = img[..., 0], img[..., 1], img[..., 2]
        m = (r > gg * 1.7) & (r > bb * 1.7) & (r > 50)
        out[m] = img[m]
        img = out
    if "tint" in P:
        img = img * P["tint"] / 255
    # filmic curve
    x = np.clip(img / 255, 0, None)
    img = 255 * (x * (1 + x / 2.2)) / (1 + x)
    img = np.clip(img * cfg.get("exposure", 1.25), 0, 255)
    v = 1 - 0.6 * (((XX - W / 2) / (W * 0.75)) ** 2 + ((YY - H * 0.55) / (H * 0.75)) ** 2)
    if cfg.get("vignette", True):
        img *= np.clip(v, 0.25, 1)[..., None]
    img += rng.normal(0, 3, (H, W, 1))                 # film grain
    levels = cfg.get("levels", 24)
    step = 255 / (levels - 1)
    d = np.tile(BAYER, (H // 8 + 1, W // 8 + 1))[:H, :W][..., None]
    return np.clip(np.round(img / step + d * 0.85) * step, 0, 255).astype(np.uint8)


def render(cfg, seed):
    rng = np.random.default_rng(seed)
    cv = Canvas(rng)
    P = {k: C(v) for k, v in cfg["pal"].items() if k != "bld"}
    paint_sky(cv, cfg, P)
    paint_far_city(cv, cfg, P)
    # two near buildings fill the width (half a block), maybe a gap/alley between
    split = rng.integers(115, 155)
    lots = [(-rng.integers(0, 12), split), (split + rng.integers(0, 6), W + rng.integers(0, 12))]
    signs = list(cfg.get("signs", []))
    gf = []
    for i, (x0, x1) in enumerate(lots):
        top = WALK_TOP - rng.integers(cfg.get("near_min", 250), cfg.get("near_max", 380))
        base = cfg["pal"]["bld"][i % len(cfg["pal"]["bld"])]
        gf_top, cols, sx, ww, fh = paint_building(cv, cfg, P, x0, x1, top, base)
        gf.append((x0, x1, gf_top, C(base), top, fh))
    if rng.random() < cfg.get("fire_escape", 0.7):
        x0, x1, gf_top, base, top, fh = gf[rng.integers(0, 2)]
        fire_escape(cv, max(x0 + 6, min(x1 - 46, (x0 + x1) // 2 - 20)), top + 14 + fh - 2, gf_top - 10, fh, P)
    for (x0, x1, gf_top, base, top, fh) in gf:
        storefront(cv, cfg, P, x0, x1, gf_top, base)
    for i, (x0, x1, gf_top, base, top, fh) in enumerate(gf):
        if signs:
            h, colr = signs.pop(0)
            sx = x1 - 4 if i == 0 else x0 + 6
            blade_sign(cv, sx, gf_top - h - 30 - rng.integers(0, 60), h, colr, P)
    paint_street(cv, cfg, P)
    for lx in cfg.get("lamps", [60, 232]):
        street_lamp(cv, lx, P, cfg)
    for prop, px in cfg.get("props", [("hydrant", 205), ("trash", 150)]):
        hydrant(cv, px) if prop == "hydrant" else trash_can(cv, px)
    detective(cv, cfg.get("detective", 72), cfg, P)
    if cfg.get("car") is not None:
        car(cv, cfg["car"], cfg, P)
    img = compose(cv, cfg, P)
    img = weather(cv, img, cfg, P)
    return post(img, cfg, P, rng)


CONCEPTS = [
    dict(name="1. Precinct Rain", desc="Cold blue downpour, sodium lamps, wet asphalt mirrors every light.",
         pal=dict(sky_top="#05070d", sky_low="#202c40", cloud="#3a4660", far="#0c111a", win_far="#c9a14a",
                  bld=["#4a3a30", "#3a3e46"], win="#f0b860", win2="#a8c8e8", win_off="#10141c",
                  walk="#5a6070", road="#262a32", lane="#a89c70", lamp="#ffb04a", shop="#f0c070",
                  awning="#6a1a1a", rain="#a8bcd8", ambient="#3a4458"),
         rain=1.0, clouds=0.9, lightning=60, lit=0.35, car=130, smoke=True,
         signs=[(40, "#ff4030")]),
    dict(name="2. Sodium Vapor '69", desc="Zodiac-era streets: orange haze, grain, tired neon over a diner.",
         pal=dict(sky_top="#120a06", sky_low="#5a3416", cloud="#4a2c16", far="#1c130c", win_far="#e09a40",
                  bld=["#6a4a32", "#5a4434"], win="#ffb050", win_off="#1c140e", walk="#7a6650",
                  road="#2c221a", lane="#d0b070", lamp="#ff8a1a", shop="#ffc070", awning="#8a5a1a",
                  rain="#c09060", fog="#6a4422", ambient="#4a3424"),
         rain=0.3, fog=0.4, clouds=0.6, lit=0.38, car=150, car_col="#4a3424", levels=18, board_neon="#ff6a20",
         signs=[(44, "#ffd040"), (36, "#ff5020")], exposure=1.2),
    dict(name="3. Gothic Spires", desc="Gotham-style stone towers, gargoyles and a searchlight cutting the clouds.",
         pal=dict(sky_top="#04070a", sky_low="#1c302c", cloud="#33504a", far="#0a1412", win_far="#b0d070",
                  bld=["#4a4c4e", "#3e4244"], win="#d8e090", win_off="#0c1012", walk="#4e5656",
                  road="#1e2424", lane="#8a9a80", lamp="#d0e0a0", search="#e0f0d0", shop="#c0d080",
                  rain="#90b0a8", fog="#223a36", ambient="#2a3a38"),
         spires=True, searchlight=230, rain=0.7, clouds=1.0, fog=0.3, near_min=320, near_max=400,
         texture="stone", lit=0.25, fire_escape=0, awnings=0.2),
    dict(name="4. Black & White Noir", desc="1940s noir in monochrome. Only blood-red gets to keep its colour.",
         pal=dict(sky_top="#050505", sky_low="#2c2c2c", cloud="#4a4a4a", far="#101010", win_far="#c8c8c8",
                  bld=["#505050", "#444444"], win="#f0f0f0", win_off="#0c0c0c", walk="#6a6a6a",
                  road="#202020", lane="#a0a0a0", lamp="#ffffff", shop="#e0e0e0", awning="#a01010",
                  rain="#d0d0d0", moon="#f4f4f4", ambient="#3a3a3a"),
         mono=True, rain=0.8, clouds=0.6, lit=0.28, moon=(200, 70, 16), car=None, red_band=True,
         signs=[(46, "#ff1010")], smoke=True, levels=20),
    dict(name="5. Se7en Decay", desc="Sickly green-yellow grime, rain that never stops, rot up the walls.",
         pal=dict(sky_top="#0a0c06", sky_low="#30381a", cloud="#465024", far="#12140a", win_far="#c8c060",
                  bld=["#5a5434", "#4a4a30"], win="#d8d070", win2="#90b060", win_off="#14160c",
                  walk="#5e604a", road="#22241a", lane="#a0a050", lamp="#e0e080", shop="#c0c060",
                  awning="#3a4a1a", rain="#a8b078", tint=(235, 245, 195), ambient="#383c22"),
         rain=1.5, grime=22, texture="grime", clouds=1.0, lit=0.22, umbrella="#141410", levels=20,
         detective=150),
    dict(name="6. Neon Chinatown", desc="Magenta and cyan neon bleeding into puddles, steam from the grates.",
         pal=dict(sky_top="#0a0614", sky_low="#2c1640", cloud="#46205a", far="#120a1c", win_far="#ff60c0",
                  bld=["#40303e", "#2e3240"], win="#ff9ad0", win2="#60e0ff", win_off="#140e1c",
                  walk="#544a64", road="#1c1624", lane="#8060a0", lamp="#60e0ff", shop="#ff60b0",
                  awning="#a01050", rain="#c8a0f0", ambient="#2e2440"),
         rain=0.9, lit=0.42, signs=[(60, "#ff2aa0"), (50, "#2ae0ff")], board_neon="#ffe02a",
         steam=[190], car=140, car_col="#24142a"),
    dict(name="7. Prisoners' Winter", desc="Sleet under a flat grey sky, a quiet street full of dread.",
         pal=dict(sky_top="#3e4248", sky_low="#767a80", cloud="#8a8e94", far="#40444a", win_far="#e0c890",
                  bld=["#5e5650", "#4e5458"], win="#f0d8a0", win_off="#2a2e32", walk="#7c7e82",
                  road="#34363a", lane="#c8c8b8", lamp="#f0e0b0", shop="#e0d0a0", rain="#c8ccd4",
                  fog="#868a90", ambient="#6a6e76"),
         snow=1.0, fog=0.45, clouds=1.0, lit=0.18, cone=0.4, wet=0.45, car=150, car_col="#4a4440",
         lamp_power=0.6, exposure=1.05, haze=0.4),
    dict(name="8. Harbor Fog", desc="Dockside block drowned in fog. Shapes only exist near the lamps.",
         pal=dict(sky_top="#0c1218", sky_low="#38484e", cloud="#4a5c64", far="#1e2a32", win_far="#c0d0c0",
                  bld=["#3e4448", "#383e44"], win="#e0e8c8", win_off="#1a2024", walk="#4e585e",
                  road="#1e2428", lane="#808a80", lamp="#e8f0d0", shop="#c8d0b0", rain="#a0b0b8",
                  fog="#4e5e66", moon="#d0d8d0", ambient="#2c363c"),
         fog=0.8, fog_low=0.55, rain=0.2, clouds=0.4, lit=0.16, moon=(70, 80, 12), umbrella="#20282c",
         car=None, detective=170),
    dict(name="9. Blood Moon", desc="A crimson sky, black silhouettes and sirens: the city holds its breath.",
         pal=dict(sky_top="#120204", sky_low="#701810", cloud="#501210", far="#0a0304", win_far="#ff8050",
                  bld=["#2e1c1c", "#2a1a18"], win="#ff9050", win_off="#0c0606", walk="#3e2a28",
                  road="#160c0c", lane="#804030", lamp="#ffb060", moon="#ff5a30", shop="#ff7040",
                  rain="#b06050", ambient="#3a1a18"),
         moon=(150, 90, 26), clouds=0.45, rain=0.35, lit=0.16, car=135, car_col="#1a0c0c", siren=True),
    dict(name="10. 5 A.M. Stakeout", desc="Bruised purple dawn after the storm. Steam, wet streets, cold coffee.",
         pal=dict(sky_top="#1a1030", sky_low="#c87888", cloud="#7a4a6a", far="#2a1c34", win_far="#ffd0a0",
                  bld=["#58404e", "#463e56"], win="#ffd8a0", win_off="#1e1828", walk="#6e5c6e",
                  road="#2a2230", lane="#c0a0a0", lamp="#ffe0b0", shop="#ffc090", awning="#2a3a5a",
                  rain="#d0b0c0", ambient="#5a4a64"),
         clouds=0.7, rain=0.0, lit=0.14, steam=[200], car=140, car_col="#2a2430", cone=0.5,
         lamp_power=0.7, smoke=True, haze=0.3),
]


def phone(screen, label, desc):
    """Draws an average 6.4" phone (20:9 screen) around a screen image."""
    sw, sh = screen.size
    bez = 22
    fw, fh = sw + bez * 2, sh + bez * 2
    im = Image.new("RGBA", (fw + 8, fh + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([4, 4, fw + 3, fh + 3], radius=70, fill=(28, 28, 32), outline=(70, 70, 76), width=3)
    d.rounded_rectangle([bez, bez, bez + sw, bez + sh], radius=48, fill=(0, 0, 0))
    mask = Image.new("L", (sw, sh), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, sw - 1, sh - 1], radius=46, fill=255)
    im.paste(screen, (bez, bez), mask)
    cx = bez + sw // 2
    d.ellipse([cx - 11, bez + 18, cx + 11, bez + 40], fill=(5, 5, 8))     # punch-hole camera
    d.rectangle([fw + 3, 300, fw + 7, 400], fill=(50, 50, 56))           # side buttons
    d.rectangle([fw + 3, 460, fw + 7, 520], fill=(50, 50, 56))
    return im


def main(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    phones = []
    for i, cfg in enumerate(CONCEPTS):
        raw = Image.fromarray(render(cfg, seed=200 + i))
        full = raw.resize((W * SCALE, H * SCALE), Image.NEAREST)           # 1080x2400
        full.save(os.path.join(out_dir, f"screen-{i + 1:02d}.png"))
        phones.append(phone(raw.resize((W * 2, H * 2), Image.NEAREST), cfg["name"], cfg["desc"]))
        print("rendered", cfg["name"])
    pw, ph = phones[0].size
    cols, rows, pad, lab = 5, 2, 40, 120
    title_h = 150
    sheet = Image.new("RGB", (cols * pw + (cols + 1) * pad, title_h + rows * (ph + lab) + (rows + 1) * pad),
                      (12, 12, 14))
    d = ImageDraw.Draw(sheet)
    ft = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 64)
    fs = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 26)
    fn = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 34)
    d.text((pad, 30), "DETEC  -  10 concepts on an average phone", font=ft, fill=(230, 220, 200))
    d.text((pad + 4, 108), "6.4\" phone held upright, 1080x2400 screen. One game pixel = 4x4 screen pixels. "
           "Full-size screens are in the same folder.", font=fs, fill=(150, 150, 150))
    for i, ph_img in enumerate(phones):
        c, r = i % cols, i // cols
        x = pad + c * (pw + pad)
        y = title_h + pad + r * (ph + lab + pad)
        sheet.paste(ph_img, (x, y), ph_img)
        d.text((x + 10, y + ph + 10), CONCEPTS[i]["name"], font=fn, fill=(235, 225, 205))
        d.multiline_text((x + 10, y + ph + 54), textwrap.fill(CONCEPTS[i]["desc"], 44), font=fs,
                         fill=(160, 160, 165), spacing=4)
    sheet.save(os.path.join(out_dir, "phones-sheet.png"))
    print("sheet", sheet.size)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "phone_concepts")
