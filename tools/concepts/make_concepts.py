"""Generates 10 visual concepts for the noir detective game as one contact sheet.

Each concept is a 320x180 pixel-art street scene (bottom-up: road, sidewalk,
buildings, sky), upscaled with nearest-neighbour so the pixels stay crisp.

    python3 tools/concepts/make_concepts.py out.png
"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 320, 180
VIEW_W = 160       # camera shows half the street width (closer view)
ROAD_TOP = 150      # road: 150..180
CURB = 146          # curb: 146..150
WALK_TOP = 128      # sidewalk: 128..146, buildings stand on 128

BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0 - 0.5


def hexc(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=float)


def lerp(a, b, t):
    return a + (b - a) * t


class Scene:
    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)
        self.img = np.zeros((H, W, 3))
        self.light = np.zeros((H, W, 3))   # additive light layer (glows)

    def rect(self, x0, y0, x1, y1, col, alpha=1.0):
        x0, x1 = max(0, int(x0)), min(W, int(x1))
        y0, y1 = max(0, int(y0)), min(H, int(y1))
        if x1 <= x0 or y1 <= y0:
            return
        self.img[y0:y1, x0:x1] = lerp(self.img[y0:y1, x0:x1], np.asarray(col, float), alpha)

    def px(self, x, y, col, alpha=1.0):
        if 0 <= x < W and 0 <= y < H:
            self.img[y, x] = lerp(self.img[y, x], np.asarray(col, float), alpha)

    def glow(self, cx, cy, radius, col, strength=1.0, squash=1.0):
        yy, xx = np.mgrid[0:H, 0:W]
        d = np.sqrt((xx - cx) ** 2 + ((yy - cy) / squash) ** 2) / radius
        f = np.clip(1 - d, 0, 1) ** 2 * strength
        self.light += f[..., None] * np.asarray(col, float)

    def cone(self, cx, top, bottom, half_w, col, strength=0.6):
        yy, xx = np.mgrid[0:H, 0:W]
        t = (yy - top) / max(1, bottom - top)
        width = np.maximum(1, 1 + t * half_w)
        inside = (t >= 0) & (t <= 1)
        f = np.clip(1 - np.abs(xx - cx) / width, 0, 1) * inside * (1 - t * 0.5) * strength
        self.light += f[..., None] * np.asarray(col, float)


def render(cfg, seed):
    s = Scene(seed)
    rng = s.rng
    P = {k: hexc(v) if isinstance(v, str) else v for k, v in cfg["pal"].items()}

    # ---------- SKY ----------
    for y in range(WALK_TOP):
        t = y / WALK_TOP
        s.img[y, :] = lerp(P["sky_top"], P["sky_low"], t ** 1.3)
    # clouds: layered noise bands
    if cfg.get("clouds", 0) > 0:
        n = np.zeros((WALK_TOP, W))
        for octave in (8, 16, 32, 64):
            g = rng.random((WALK_TOP // octave + 2, W // octave + 2))
            up = np.kron(g, np.ones((octave, octave)))[:WALK_TOP, :W]
            # smooth a little
            n += up * (octave / 120)
        n = (n - n.min()) / (n.max() - n.min())
        mask = np.clip((n - 0.45) * 3, 0, 1) * cfg["clouds"]
        s.img[:WALK_TOP] = lerp(s.img[:WALK_TOP], P["cloud"], mask[..., None] * 0.6)
    if "moon" in cfg:
        mx, my, mr = cfg["moon"]
        s.glow(mx, my, mr * 6, P["moon"] * 0.35, 1.0)
        yy, xx = np.mgrid[0:H, 0:W]
        disc = (xx - mx) ** 2 + (yy - my) ** 2 <= mr * mr
        s.img[disc] = P["moon"]
        # craters
        for _ in range(4):
            cx, cy = mx + rng.integers(-mr // 2, mr // 2 + 1), my + rng.integers(-mr // 2, mr // 2 + 1)
            s.px(cx, cy, P["moon"] * 0.8)
    if cfg.get("searchlight"):
        sx = cfg["searchlight"]
        yy, xx = np.mgrid[0:H, 0:W]
        # beam from (sx, 128) going up-left
        dx, dy = -0.35, -1.0
        rel_x, rel_y = xx - sx, yy - 128
        along = rel_x * dx + rel_y * dy
        perp = np.abs(rel_x * dy - rel_y * dx) / np.hypot(dx, dy)
        f = np.clip(1 - perp / (2 + along * 0.12), 0, 1) * (along > 0) * 0.35
        s.light += f[..., None] * P["search"]
        # bat-like emblem replaced by a generic eye symbol on clouds
        ex, ey = int(sx + dx * 115), int(128 + dy * 115)
        s.glow(ex, ey, 14, P["search"] * 0.7, 1, squash=0.6)
    if cfg.get("lightning"):
        x = cfg["lightning"]
        y = 0
        while y < 70:
            s.rect(x, y, x + 1, y + 3, (235, 235, 255))
            x += rng.integers(-2, 3)
            y += 3
        s.light[:WALK_TOP] += np.array([18, 18, 30])

    # ---------- FAR SKYLINE ----------
    x = 0
    while x < W:
        bw = rng.integers(10, 26)
        bh = rng.integers(cfg.get("far_min", 30), cfg.get("far_max", 80))
        top = WALK_TOP - bh
        s.rect(x, top, x + bw, WALK_TOP, P["far"])
        if cfg.get("spires") and rng.random() < 0.45:
            for i in range(bw // 2):
                s.rect(x + i, top - (bw // 2 - i) * 2, x + bw - i, top - (bw // 2 - i) * 2 + 2, P["far"])
            s.rect(x + bw // 2, top - bw - 8, x + bw // 2 + 1, top, P["far"])
        elif rng.random() < 0.25:
            s.rect(x + bw // 2, top - rng.integers(6, 16), x + bw // 2 + 1, top, P["far"])
            s.px(x + bw // 2, top - 6, (200, 30, 30))
        for wy in range(top + 3, WALK_TOP - 2, 4):
            for wx in range(x + 2, x + bw - 2, 3):
                if rng.random() < cfg.get("far_lit", 0.12):
                    s.px(wx, wy, P["win_far"])
        x += bw + rng.integers(-3, 2)
    if cfg.get("fog", 0):
        for y in range(WALK_TOP):
            t = np.clip((y - 50) / 78, 0, 1)
            s.img[y] = lerp(s.img[y], P["fog"], t * cfg["fog"])

    # ---------- NEAR BUILDINGS ----------
    x = -rng.integers(0, 15)
    lamp_xs = []
    signs = list(cfg.get("signs", []))
    while x < W:
        bw = rng.integers(44, 76)
        bh = rng.integers(cfg.get("near_min", 55), cfg.get("near_max", 105))
        top = WALK_TOP - bh
        base = P["bld"][rng.integers(len(P["bld"]))]
        base = hexc(base) if isinstance(base, str) else base
        s.rect(x, top, x + bw, WALK_TOP, base)
        # texture: brick noise rows
        tex = cfg.get("texture", "brick")
        for yy in range(top, WALK_TOP):
            for xx in range(max(0, x), min(W, x + bw)):
                v = rng.random()
                if tex == "brick":
                    off = 3 if (yy // 3) % 2 else 0
                    if yy % 3 == 0 or (xx + off) % 6 == 0:
                        s.px(xx, yy, base * 0.78)
                    elif v < 0.15:
                        s.px(xx, yy, base * 1.12)
                elif tex == "stone":
                    if yy % 6 == 0 or ((xx // 9 + yy // 6) % 2 == 0 and xx % 9 == 0):
                        s.px(xx, yy, base * 0.75)
                    elif v < 0.2:
                        s.px(xx, yy, base * (0.9 + v))
                else:  # concrete / grime
                    if v < 0.25:
                        s.px(xx, yy, base * (0.85 + v * 0.6))
        # grime streaks
        for _ in range(cfg.get("grime", 3)):
            gx = x + rng.integers(0, bw)
            gl = rng.integers(8, 40)
            gy = top + rng.integers(0, max(1, bh - gl))
            s.rect(gx, gy, gx + 1, gy + gl, base * 0.6, 0.6)
        # cornice
        s.rect(x - 1, top, x + bw + 1, top + 3, base * 1.25)
        s.rect(x - 1, top + 3, x + bw + 1, top + 4, base * 0.5)
        if cfg.get("spires") and rng.random() < 0.6:
            for gx in (x + 2, x + bw - 6):
                s.rect(gx, top - 9, gx + 4, top, base * 1.1)
                s.rect(gx + 1, top - 13, gx + 3, top - 9, base * 1.1)
                s.px(gx + 2, top - 14, base * 1.1)
        if rng.random() < 0.35 and not cfg.get("spires"):   # water tower
            tx = x + rng.integers(6, bw - 16)
            s.rect(tx, top - 12, tx + 10, top - 4, P["far"] * 1.4)
            s.rect(tx - 1, top - 14, tx + 11, top - 12, P["far"] * 1.6)
            s.rect(tx + 1, top - 4, tx + 2, top, P["far"])
            s.rect(tx + 8, top - 4, tx + 9, top, P["far"])
        # windows
        ww, wh = cfg.get("win_size", (5, 7))
        cols = max(1, (bw - 8) // (ww + 5))
        xs0 = x + (bw - cols * (ww + 5) + 5) // 2
        for wy in range(top + 8, WALK_TOP - 24, wh + 7):
            for c in range(cols):
                wx = xs0 + c * (ww + 5)
                s.rect(wx - 1, wy - 1, wx + ww + 1, wy + wh + 1, base * 0.55)
                if rng.random() < cfg.get("lit", 0.3):
                    wc = P["win"] if rng.random() > 0.2 else P.get("win2", P["win"])
                    s.rect(wx, wy, wx + ww, wy + wh, wc)
                    s.glow(wx + ww / 2, wy + wh / 2, ww * 1.8, wc * 0.25, 1)
                    # blinds / silhouette
                    if rng.random() < 0.4:
                        for by in range(wy + 1, wy + wh, 2):
                            s.rect(wx, by, wx + ww, by + 1, wc * 0.55)
                    if rng.random() < 0.12:
                        s.rect(wx + 1, wy + 2, wx + 3, wy + wh, (10, 10, 12))
                        s.rect(wx + 1, wy + 1, wx + 3, wy + 2, (10, 10, 12))
                else:
                    s.rect(wx, wy, wx + ww, wy + wh, P["win_off"])
                    s.px(wx, wy, P["win_off"] * 1.6)
                s.rect(wx - 1, wy + wh + 1, wx + ww + 1, wy + wh + 2, base * 1.3)
        # fire escape
        if rng.random() < cfg.get("fire_escape", 0.5) and bw > 50:
            fx = x + bw - 22
            for fy in range(top + 18, WALK_TOP - 26, 14):
                s.rect(fx, fy, fx + 18, fy + 1, (25, 25, 28))
                for r in range(fx, fx + 18, 3):
                    s.rect(r, fy - 5, r + 1, fy, (25, 25, 28))
                s.rect(fx, fy - 5, fx + 18, fy - 4, (25, 25, 28))
                for k in range(14):
                    s.px(fx + 3 + k // 1, fy + k, (30, 30, 34))
        # ground floor: door + shop window + awning
        gf = WALK_TOP - 20
        s.rect(x, gf, x + bw, gf + 1, base * 0.5)
        dx = x + rng.integers(4, max(5, bw - 14))
        s.rect(dx, WALK_TOP - 14, dx + 8, WALK_TOP, (14, 12, 12))
        s.rect(dx + 1, WALK_TOP - 13, dx + 7, WALK_TOP - 9, P["win_off"] * 1.3)
        sx0 = x + 4 if dx - x > bw / 2 else dx + 12
        sw = min(22, bw - 26)
        if sw > 8:
            lit = rng.random() < 0.6
            sc = P.get("shop", P["win"]) if lit else P["win_off"]
            s.rect(sx0, WALK_TOP - 15, sx0 + sw, WALK_TOP - 3, sc)
            if lit:
                s.glow(sx0 + sw / 2, WALK_TOP - 3, 26, sc * 0.35, 1, squash=0.5)
            awn = P.get("awning")
            if awn is not None and rng.random() < 0.6:
                awn = hexc(awn) if isinstance(awn, str) else awn
                for i in range(sw + 4):
                    c = awn if (i // 3) % 2 else awn * 0.6
                    s.rect(sx0 - 2 + i, WALK_TOP - 19, sx0 - 1 + i, WALK_TOP - 16, c)
        # neon sign
        if signs and rng.random() < 0.75:
            text_w, ncol = signs.pop(0)
            ncol = hexc(ncol)
            ny = top + rng.integers(14, max(15, bh - 50))
            nx = x + bw - 6 if rng.random() < 0.5 else x + 2
            nh = text_w
            s.rect(nx, ny, nx + 5, ny + nh, (15, 12, 15))
            for k in range(ny + 1, ny + nh - 1, 3):
                s.rect(nx + 1, k, nx + 4, k + 2, ncol)
            s.glow(nx + 2, ny + nh / 2, nh * 0.9, ncol * 0.55, 1, squash=1.6)
        lamp_xs.append(x + bw)
        x += bw

    # ---------- SIDEWALK ----------
    for y in range(WALK_TOP, CURB):
        t = (y - WALK_TOP) / (CURB - WALK_TOP)
        s.img[y] = lerp(P["walk"] * 0.8, P["walk"], t)
    for y in range(WALK_TOP, CURB, 6):
        s.rect(0, y, W, y + 1, P["walk"] * 0.7)
    for xx in range(0, W, 16):
        s.rect(xx, WALK_TOP, xx + 1, CURB, P["walk"] * 0.7)
    s.rect(0, CURB, W, CURB + 1, P["walk"] * 1.4)
    s.rect(0, CURB + 1, W, ROAD_TOP, P["walk"] * 0.5)

    # ---------- ROAD ----------
    for y in range(ROAD_TOP, H):
        t = (y - ROAD_TOP) / (H - ROAD_TOP)
        s.img[y] = lerp(P["road"] * 0.85, P["road"], t)
    noise = rng.random((H - ROAD_TOP, W))
    s.img[ROAD_TOP:] *= (0.9 + noise * 0.15)[..., None]
    for xx in range(4, W, 28):
        s.rect(xx, 165, xx + 14, 167, P["lane"])
    # gutter puddles
    for _ in range(cfg.get("puddles", 6)):
        px0 = rng.integers(0, W - 30)
        py0 = rng.integers(ROAD_TOP + 2, H - 4)
        pw = rng.integers(12, 40)
        s.rect(px0, py0, px0 + pw, py0 + 2, P["sky_low"] * 0.8, 0.6)

    # ---------- STREET LAMPS ----------
    lamp_col = P["lamp"]
    for lx in cfg.get("lamps", [60, 190, 300]):
        s.rect(lx, 92, lx + 2, CURB - 1, (22, 22, 26))
        s.rect(lx - 2, CURB - 3, lx + 4, CURB - 1, (22, 22, 26))
        s.rect(lx, 92, lx + 9, 94, (22, 22, 26))
        s.rect(lx + 6, 94, lx + 11, 96, lamp_col)
        s.glow(lx + 8, 95, 10, lamp_col * 0.9, 1)
        s.cone(lx + 8, 96, CURB + 2, 26, lamp_col * 0.55, cfg.get("cone", 0.6))
        # reflection streak on the road
        for ry in range(ROAD_TOP, H):
            a = 0.5 * (1 - (ry - ROAD_TOP) / (H - ROAD_TOP)) * cfg.get("wet", 1)
            wob = int(np.sin(ry * 1.7) * 1.5)
            s.rect(lx + 7 + wob, ry, lx + 10 + wob, ry + 1, lamp_col, a)

    # reflections of neon/windows in wet road (mirror buildings dimly)
    wet = cfg.get("wet", 1)
    if wet:
        lit = s.img + s.light
        for ry in range(ROAD_TOP, H):
            src = WALK_TOP - 1 - (ry - ROAD_TOP) * 3
            if src < 0:
                break
            shift = int(np.sin(ry * 0.9) * 2)
            row = np.roll(lit[src], shift, axis=0)
            bright = np.clip(row.max(axis=1, keepdims=True) - 90, 0, 255) / 165
            s.img[ry] = lerp(s.img[ry], row, bright * 0.35 * wet)

    # ---------- CAR ----------
    if cfg.get("car"):
        cx = cfg["car"]
        cc = hexc(cfg.get("car_col", "#1a1a1e"))
        s.rect(cx, 158, cx + 46, 170, cc)
        s.rect(cx + 8, 150, cx + 34, 158, cc)
        s.rect(cx + 10, 152, cx + 20, 157, P["sky_low"] * 0.5)
        s.rect(cx + 22, 152, cx + 32, 157, P["sky_low"] * 0.5)
        s.rect(cx - 1, 161, cx + 47, 162, cc * 2.2)
        for wx in (cx + 6, cx + 34):
            s.rect(wx, 167, wx + 8, 174, (8, 8, 8))
            s.rect(wx + 3, 169, wx + 5, 171, (60, 60, 60))
        s.rect(cx - 1, 160, cx + 2, 163, (255, 240, 200))
        s.glow(cx - 20, 163, 30, np.array([255, 240, 200]) * 0.5, 1, squash=0.35)
        s.rect(cx + 45, 160, cx + 47, 163, (200, 20, 20))
        if cfg.get("siren"):
            s.rect(cx + 18, 148, cx + 22, 150, (220, 30, 30))
            s.rect(cx + 22, 148, cx + 26, 150, (30, 60, 230))
            s.glow(cx + 18, 148, 40, np.array([200, 20, 20]) * 0.5, 1)
            s.glow(cx + 26, 148, 40, np.array([20, 40, 220]) * 0.5, 1)

    # ---------- DETECTIVE ----------
    dx = cfg.get("detective", 70)
    coat = hexc(cfg.get("coat", "#2a2520"))
    fy = CURB - 2
    s.rect(dx, fy - 24, dx + 7, fy - 8, coat)          # coat body
    s.rect(dx - 1, fy - 12, dx + 8, fy - 6, coat)      # coat flare
    s.rect(dx + 1, fy - 6, dx + 3, fy, (12, 12, 12))   # legs
    s.rect(dx + 4, fy - 6, dx + 6, fy, (12, 12, 12))
    s.rect(dx + 2, fy - 28, dx + 6, fy - 24, (190, 150, 120))  # face
    s.rect(dx + 2, fy - 26, dx + 6, fy - 24, coat * 0.6)       # collar up
    s.rect(dx, fy - 30, dx + 8, fy - 29, (18, 16, 14))         # hat brim
    s.rect(dx + 1, fy - 33, dx + 7, fy - 30, (18, 16, 14))     # hat crown
    s.rect(dx, fy - 24, dx + 1, fy - 8, coat * 1.4)            # rim light
    if cfg.get("smoke"):
        s.px(dx + 7, fy - 26, (255, 120, 40))
        for k in range(6):
            s.px(dx + 8 + k // 2, fy - 28 - k, (150, 150, 150), 0.4)
    if cfg.get("umbrella"):
        for i in range(-6, 15):
            h = int(4 - abs(i - 4) * 0.4)
            s.rect(dx + i, fy - 38 - h, dx + i + 1, fy - 36, hexc(cfg["umbrella"]))
        s.rect(dx + 4, fy - 36, dx + 5, fy - 20, (20, 20, 20))

    # ---------- COMPOSITE LIGHT ----------
    s.img = s.img * P.get("ambient", 1.0) + s.light

    # ---------- WEATHER ----------
    rain = cfg.get("rain", 0)
    if rain:
        rc = P.get("rain", np.array([170, 180, 200]))
        for _ in range(int(rain * 900)):
            x0, y0 = rng.integers(-20, W), rng.integers(-10, H)
            ln = rng.integers(3, 7)
            for k in range(ln):
                s.px(x0 + k // 3, y0 + k, rc, 0.35)
        for _ in range(int(rain * 120)):
            x0, y0 = rng.integers(0, W), rng.integers(WALK_TOP, H)
            s.px(x0 - 1, y0, rc, 0.5)
            s.px(x0 + 1, y0, rc, 0.5)
            s.px(x0, y0 - 1, rc, 0.6)
    snow = cfg.get("snow", 0)
    if snow:
        for _ in range(int(snow * 500)):
            x0, y0 = rng.integers(0, W), rng.integers(0, H)
            s.px(x0, y0, (230, 232, 240), 0.8)
        s.rect(0, WALK_TOP, W, WALK_TOP + 2, (210, 212, 220), 0.8)
        s.rect(0, CURB - 1, W, CURB + 1, (210, 212, 220), 0.7)
    if cfg.get("steam"):
        for sx in cfg["steam"]:
            for k in range(40):
                yy = H - 6 - k * 1.2
                spread = 2 + k * 0.35
                for _ in range(4):
                    s.px(int(sx + rng.normal(0, spread)), int(yy), (200, 200, 205), 0.18)

    # ---------- GRADE ----------
    if cfg.get("mono"):
        g = s.img @ np.array([0.3, 0.59, 0.11])
        out = np.repeat(g[..., None], 3, axis=2)
        accent = cfg.get("accent")
        if accent:
            # keep strongly red pixels red
            r, gg, b = s.img[..., 0], s.img[..., 1], s.img[..., 2]
            m = (r > gg * 1.8) & (r > b * 1.8) & (r > 70)
            out[m] = s.img[m]
        s.img = out
    tint = P.get("tint")
    if tint is not None:
        s.img = s.img * (np.asarray(tint, float) / 255.0)
    # camera: keep half the street width, framed on the detective
    x0 = int(np.clip(dx + 4 - VIEW_W // 2, 0, W - VIEW_W))
    s.img = s.img[:, x0:x0 + VIEW_W]
    vw = VIEW_W
    # vignette
    yy, xx = np.mgrid[0:H, 0:vw]
    v = 1 - 0.55 * (((xx - vw / 2) / (vw / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / 2
    s.img *= v[..., None]
    # ordered dither + posterize to a limited ramp per channel
    levels = cfg.get("levels", 14)
    step = 255 / (levels - 1)
    d = np.tile(BAYER, (H // 4 + 1, vw // 4 + 1))[:H, :vw][..., None]
    out = np.round(np.clip(s.img, 0, 255) / step + d * 0.9) * step
    return np.clip(out, 0, 255).astype(np.uint8)


CONCEPTS = [
    dict(name="1. Precinct Rain", desc="Cold blue downpour, sodium lamps, wet asphalt mirrors every light.",
         pal=dict(sky_top="#06080f", sky_low="#1b2638", cloud="#2a3448", far="#0d121b", win_far="#c9a14a",
                  bld=["#2a2622", "#33291f", "#252a30"], win="#f0c060", win2="#a8c8e8", win_off="#141820",
                  walk="#3a3e46", road="#15171c", lane="#8a8060", lamp="#ffb04a", shop="#e8b060",
                  awning="#5a1a1a", rain="#9fb4d0"),
         rain=1.0, clouds=0.8, lit=0.3, car=200, detective=74, smoke=True),
    dict(name="2. Sodium Vapor '69", desc="Zodiac-era San Francisco: orange haze, grain, faded ad signs.",
         pal=dict(sky_top="#140c08", sky_low="#4a2a14", cloud="#3a2414", far="#1c130c", win_far="#e09a40",
                  bld=["#4a3626", "#5a3e2a", "#3a3028"], win="#ffb050", win_off="#1c140e",
                  walk="#5a4a3a", road="#221a14", lane="#c0a060", lamp="#ff8c1a", shop="#ffc070",
                  awning="#7a4a1a", rain="#c09060", fog="#5a3a20", ambient=0.9),
         rain=0.25, fog=0.35, clouds=0.5, lit=0.35, car=130, car_col="#3a2a1e", detective=230, levels=11,
         signs=[(22, "#ff7030"), (18, "#ffd040")]),
    dict(name="3. Gothic Spires", desc="Gotham-style cathedral towers, gargoyles and a searchlight in the clouds.",
         pal=dict(sky_top="#05080a", sky_low="#1c2e2a", cloud="#2c4038", far="#0a1210", win_far="#b0d070",
                  bld=["#23272a", "#2a2c2c", "#1e2226"], win="#d8e090", win_off="#0e1214",
                  walk="#2e3434", road="#101414", lane="#7a8a70", lamp="#d0e0a0", search="#e0f0d0",
                  shop="#c0d080", rain="#8aa8a0", fog="#203430"),
         spires=True, searchlight=250, rain=0.6, clouds=1.0, fog=0.25, far_min=50, far_max=110,
         near_min=80, near_max=118, texture="stone", lit=0.22, detective=150, fire_escape=0),
    dict(name="4. Black & White Noir", desc="Pure 1940s noir in monochrome. Only blood-red is allowed colour.",
         pal=dict(sky_top="#050505", sky_low="#2a2a2a", cloud="#3a3a3a", far="#0e0e0e", win_far="#c8c8c8",
                  bld=["#2e2e2e", "#383838", "#262626"], win="#e8e8e8", win_off="#101010",
                  walk="#4a4a4a", road="#141414", lane="#909090", lamp="#ffffff", shop="#d0d0d0",
                  awning="#b01010", rain="#c0c0c0"),
         mono=True, accent=True, rain=0.7, clouds=0.6, lit=0.25, moon=(270, 26, 9), detective=180,
         car=40, car_col="#202020", signs=[(20, "#e01010")], levels=12, smoke=True),
    dict(name="5. Se7en Decay", desc="Sickly green-yellow grime, endless rain, rot creeping up the walls.",
         pal=dict(sky_top="#0a0c06", sky_low="#2c3418", cloud="#3a4020", far="#12140a", win_far="#c8c060",
                  bld=["#3a3a24", "#2e3020", "#40382a"], win="#d8d070", win2="#90b060", win_off="#14160c",
                  walk="#3e4030", road="#16180e", lane="#a0a050", lamp="#e0e080", shop="#c0c060",
                  awning="#3a4a1a", rain="#a0a870", tint=(235, 245, 200)),
         rain=1.4, grime=14, texture="grime", clouds=1.0, lit=0.2, detective=120, umbrella="#141410", levels=12),
    dict(name="6. Neon Chinatown", desc="Magenta and cyan neon bleed into puddles. Steam rises from grates.",
         pal=dict(sky_top="#0a0614", sky_low="#2a1438", cloud="#3a1a48", far="#120a1c", win_far="#ff60c0",
                  bld=["#2a2030", "#30202a", "#202434"], win="#ff9ad0", win2="#60e0ff", win_off="#140e1c",
                  walk="#3a3448", road="#120e18", lane="#8060a0", lamp="#60e0ff", shop="#ff60b0",
                  awning="#a01050", rain="#c090e0"),
         rain=0.8, lit=0.4, signs=[(26, "#ff2aa0"), (20, "#2ae0ff"), (24, "#ffe02a"), (18, "#ff2aa0")],
         steam=[110, 240], detective=200, car=20, car_col="#1a1020"),
    dict(name="7. Prisoners' Winter", desc="Pennsylvania sleet, overcast grey, dread in a quiet suburb street.",
         pal=dict(sky_top="#3a3e44", sky_low="#6a6e72", cloud="#7a7e84", far="#3a3e44", win_far="#e0c890",
                  bld=["#4a4642", "#3e4448", "#52483e"], win="#f0d8a0", win_off="#2a2e32",
                  walk="#6a6c70", road="#2a2c30", lane="#c0c0b0", lamp="#f0e0b0", shop="#e0d0a0",
                  rain="#c8ccd4", ambient=0.85, fog="#7a7e84"),
         snow=1.0, fog=0.4, clouds=1.0, lit=0.18, cone=0.3, wet=0.4, detective=96, car=210,
         car_col="#3a3430", levels=13),
    dict(name="8. Harbor Fog", desc="Dockside district drowned in fog. Shapes appear only near the lamps.",
         pal=dict(sky_top="#0c1218", sky_low="#34444c", cloud="#40525a", far="#1c2830", win_far="#c0d0c0",
                  bld=["#2a3034", "#30343a", "#262c2c"], win="#e0e8c8", win_off="#1a2024",
                  walk="#3a4248", road="#161c20", lane="#808a80", lamp="#e8f0d0", shop="#c8d0b0",
                  rain="#a0b0b8", fog="#4a5a62"),
         fog=0.75, rain=0.15, clouds=0.3, lit=0.15, moon=(60, 30, 7), detective=250, umbrella="#20282c"),
    dict(name="9. Blood Moon", desc="Crimson sky, black silhouettes, a city holding its breath.",
         pal=dict(sky_top="#140204", sky_low="#6a1410", cloud="#4a0e0c", far="#0a0304", win_far="#ff8050",
                  bld=["#1c1012", "#22100e", "#181012"], win="#ff9050", win_off="#0c0606",
                  walk="#2a1a1a", road="#0e0808", lane="#804030", lamp="#ffb060", shop="#ff7040",
                  moon="#ff5030", rain="#b06050"),
         moon=(160, 34, 16), clouds=0.4, rain=0.3, lit=0.15, detective=150, car=240, car_col="#120808",
         siren=True, lightning=None),
    dict(name="10. 5 A.M. Stakeout", desc="Bruised purple dawn after the storm. Steam, wet streets, cold coffee.",
         pal=dict(sky_top="#1a1030", sky_low="#c07080", cloud="#6a4060", far="#2a1c34", win_far="#ffd0a0",
                  bld=["#3a2a3a", "#2e2a3c", "#44303a"], win="#ffd8a0", win_off="#1e1828",
                  walk="#5a4a5a", road="#1e1824", lane="#c0a0a0", lamp="#ffe0b0", shop="#ffc090",
                  awning="#2a3a5a", rain="#d0b0c0", moon="#fff0e0"),
         clouds=0.7, rain=0.0, lit=0.12, steam=[60, 280], detective=130, car=180, car_col="#2a2430",
         cone=0.35, smoke=True),
]
CONCEPTS[2]["pal"]["moon"] = "#e0f0d0"
CONCEPTS[3]["pal"]["moon"] = "#f0f0f0"
CONCEPTS[7]["pal"]["moon"] = "#d0d8d0"
CONCEPTS[0]["lightning"] = 40


def main(out_path):
    scale = 4
    cols, rows = 5, 2
    pad, label_h, title_h = 24, 92, 110
    tw, th = VIEW_W * scale, H * scale
    sheet_w = cols * tw + (cols + 1) * pad
    sheet_h = title_h + rows * (th + label_h) + (rows + 1) * pad
    sheet = Image.new("RGB", (sheet_w, sheet_h), (10, 10, 12))
    d = ImageDraw.Draw(sheet)
    font_t = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 52)
    font_s = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 19)
    font_n = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 28)
    d.text((pad, 24), "DETEC  -  10 visual concepts", font=font_t, fill=(230, 220, 200))
    d.text((pad + 4, 84), "Layout, bottom up: road, sidewalk, buildings, sky", font=font_s, fill=(150, 150, 150))
    for i, cfg in enumerate(CONCEPTS):
        c, r = i % cols, i // cols
        x = pad + c * (tw + pad)
        y = title_h + pad + r * (th + label_h + pad)
        img = Image.fromarray(render(cfg, seed=100 + i)).resize((tw, th), Image.NEAREST)
        sheet.paste(img, (x, y))
        d.rectangle([x - 1, y - 1, x + tw, y + th], outline=(60, 60, 64))
        d.text((x, y + th + 8), cfg["name"], font=font_n, fill=(235, 225, 205))
        import textwrap
        d.multiline_text((x, y + th + 40), textwrap.fill(cfg["desc"], 52), font=font_s, fill=(160, 160, 165), spacing=4)
    sheet.save(out_path)
    print("wrote", out_path, sheet.size)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "concepts.png")
