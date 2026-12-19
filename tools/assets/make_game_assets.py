"""Builds the in-game art for the Neon Chinatown theme (concept 6).

    python3 tools/assets/make_game_assets.py app/src/main/assets

Writes:
  near.png       the walkable street, 1080x600 game pixels (4 phone screens wide), transparent sky
  far.png        sky + distant skyline for parallax, 540x600
  detective.png  sprite sheet, 8 frames of 32x80: 2 idle (facing camera) + 6 walk (facing right)
  car.png        a car driving left, with its headlight on the left edge
  scene.json     positions the game needs (sidewalk line, lamps, manholes...)
  (the office behind the first door comes from tools/assets/make_office_assets.py)
"""
import copy
import json
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "concepts"))
import make_phone_concepts as m  # noqa: E402
import street_variety as v  # noqa: E402

H = m.H
WORLD_W = 1080
FAR_W = 540
ALLEY_AFTER = 3        # the alley sits after the third building
ALLEY_W = 138        # three people wide; runs through to the next street
THEME = dict(m.CONCEPTS[5])          # 6. Neon Chinatown
THEME.update(rain=0, steam=[], car=None, vignette=False)
# distant windows: small warm and cool panes, not single pink dots that read as noise
THEME.update(antenna_lights=False, far_win=(2, 3), far_win_cols=["#c8a060", "#a08860", "#7090b0", "#b07890"])
NEONS = ["#ff2aa0", "#2ae0ff", "#ffe02a", "#ff2aa0", "#9a5cff", "#2ae0ff", "#ff5a2a"]
BOARDS = ["#ffe02a", "#ff2aa0", "#2ae0ff", None, "#ff5a2a", None, "#ffe02a", "#9a5cff"]


def OFFICE_DOOR_IDX(cv):
    """Index of the office stairwell door in the (cropped) door list."""
    kept = [i for i, d in enumerate(cv.doors) if d["x"] >= 0 and d["x"] + d["w"] <= WORLD_W]
    return kept.index(cv.office_door)


def set_width(w):
    m.W = w
    m.YY, m.XX = np.mgrid[0:H, 0:w]


def palette():
    return {k: m.C(v) for k, v in THEME["pal"].items() if k != "bld"}


def render_far(seed):
    set_width(FAR_W)
    rng = np.random.default_rng(seed)
    cv = m.Canvas(rng)
    P = palette()
    cfg = dict(THEME, far_lit=0.2)
    m.paint_sky(cv, cfg, P)
    m.paint_far_city(cv, cfg, P)
    img = m.compose(cv, cfg, P)
    return m.post(img, cfg, P, rng)


def render_near(seed):
    set_width(WORLD_W + 200)     # painted wider, then cropped, so edge buildings never fall off the canvas
    rng = np.random.default_rng(seed)
    cv = m.Canvas(rng)
    P = palette()
    lamps = list(range(60, WORLD_W, 175))
    manholes = [190, 520, 880]
    cfg = dict(THEME, drains=[30, 330, 700, 980], manholes=manholes, lamp_base=m.CURB_TOP + 1,
               gf_h=100, door_w=30)   # doors big enough for the characters
    m.paint_sky(cv, cfg, P)
    # the distant skyline lives in far.png; here it only darkens the sky behind the near buildings.
    # Its lit windows would be left glowing through their walls (walls only repaint albedo), which is
    # where the stray coloured dots came from, so none are lit in this pass.
    emi_before = cv.emi.copy()
    m.paint_far_city(cv, dict(cfg, far_lit=0.0), P)
    cv.emi = np.minimum(cv.emi, emi_before)          # it may darken the sky here, but never add light
    cv.occ[:] = False                      # from here on, everything belongs to the near layer
    bld_cols = ["#40303e", "#2e3240", "#3a2a30", "#30303a", "#44323a", "#2a2e3a"]
    styles = list(v.STYLES)
    shops = list(v.SHOPS)
    rng.shuffle(styles)
    rng.shuffle(shops)
    x, i = -6, 0
    lots = []
    alley_meta = None
    forced_top = None
    # the first building holds the detective's office: a plain tenement, laundromat downstairs
    styles.remove("tenement"); styles.insert(0, "tenement")
    shops.remove("laundromat"); shops.insert(0, "laundromat")
    while x < WORLD_W:
        style = styles[i % len(styles)]
        bw = int(rng.integers(150, 185)) if style == "loft" else int(rng.integers(115, 165))
        if i == 0:
            bw = 185                      # room for the stairwell door and a proper laundromat
        top = m.WALK_TOP - int(rng.integers(250, 390))
        if forced_top is not None:
            top, forced_top = forced_top, None
        cfg_b = dict(cfg, board_neon=BOARDS[i % len(BOARDS)])
        gf_top, cols, sx, ww, fh = v.paint_building(cv, cfg_b, P, x, x + bw, top, bld_cols[i % len(bld_cols)], style)
        lots.append((x, x + bw, gf_top, m.C(bld_cols[i % len(bld_cols)]), top, fh, cfg_b, shops[i % len(shops)]))
        x += bw
        i += 1
        if i == ALLEY_AFTER:              # one alley per street, out to the next street behind
            next_top = m.WALK_TOP - int(rng.integers(250, 390))
            alley_meta = v.alley(cv, P, x, x + ALLEY_W, top, next_top)
            x += ALLEY_W
            forced_top = next_top
    for k, (x0, x1, gf_top, base, top, fh, cfg_b, shop) in enumerate(lots):
        v.storefront(cv, cfg_b, P, x0, x1, gf_top, base, shop, stairs=(k == 0))
    signs = []
    for k, (x0, x1, gf_top, base, top, fh, cfg_b, _) in enumerate(lots):
        if rng.random() < 0.8:
            h = int(rng.integers(40, 70))
            sx = x1 - 4 if k % 2 == 0 else x0 + 6
            sy = gf_top - h - 30 - int(rng.integers(0, 80))
            m.blade_sign(cv, sx, sy, h, NEONS[k % len(NEONS)], P)
            if sx + 10 <= WORLD_W:
                signs.append([int(sx), int(sy), 10, int(h)])
    m.paint_street(cv, cfg, P)
    for mx in manholes:
        v.manhole(cv, mx, 584, P["road"])
    v.bus_stop_back(cv, v.BUS_STOP_X)
    before = np.concatenate([cv.alb, cv.emi], axis=2).copy()
    n_lights, n_cones = len(cv.lights), len(cv.cones)
    for lx in lamps:
        m.street_lamp(cv, lx, P, cfg)
    for k, px in enumerate(range(120, WORLD_W - 20, 140)):
        px += int(rng.integers(-20, 20))
        if all(abs(px - lx) > 20 for lx in lamps) and not (v.BUS_STOP_X - 30 < px < v.BUS_STOP_X + v.BUS_STOP_W + 16):
            (v.hydrant if k % 3 == 0 else v.trash_can)(cv, px)
    v.bus_stop_front(cv, v.BUS_STOP_X)
    # lamp posts and kerb props are drawn again in front of the people walking by
    front_mask = np.abs(np.concatenate([cv.alb, cv.emi], axis=2) - before).max(axis=2) > 0.01
    # the front layer is lit on its own, by the street lamps only: shop windows and signs sit
    # behind the poles, so their light and bloom must not wash over them
    fcv = copy.copy(cv)
    fcv.alb = cv.alb * front_mask[..., None]
    fcv.emi = np.clip(cv.emi - before[..., 3:], 0, None) * front_mask[..., None]   # only their own glow
    fcv.wet = np.zeros_like(cv.wet)
    fcv.lights = cv.lights[n_lights:]
    fcv.cones = cv.cones[n_cones:]
    fimg = m.post(m.compose(fcv, cfg, P), cfg, P, np.random.default_rng(seed + 1))
    img = m.compose(cv, cfg, P)
    img = m.post(img, cfg, P, rng)
    front = np.dstack([fimg, (front_mask * 255).astype(np.uint8)])[:, :WORLD_W]
    alpha = cv.occ.copy()
    alpha[m.WALK_TOP - 2:] = True
    # keep the thin bloom halo around near things so edges don't look cut out
    rgba = np.dstack([img, (alpha * 255).astype(np.uint8)])[:, :WORLD_W]
    meta = dict(world_w=WORLD_W, height=H, walk_top=m.WALK_TOP, curb_top=m.CURB_TOP, road_top=m.ROAD_TOP,
                feet_y=m.CURB_TOP - 14, lamps=lamps, signs=signs,
                doors=[d for d in cv.doors if d["x"] >= 0 and d["x"] + d["w"] <= WORLD_W], manholes=manholes, manhole_y=584, far_w=FAR_W,
                alley=alley_meta, bus_stop=dict(x0=v.BUS_STOP_X, x1=v.BUS_STOP_X + v.BUS_STOP_W, sign_x=v.BUS_STOP_X - 12,
                                                sign_y=m.WALK_TOP - 70), office_door=OFFICE_DOOR_IDX(cv))
    return rgba, front, meta


# ------------------------------------------------------------------ sprites
FW, FH = 32, 80


def sprite_canvas(w, h):
    return np.zeros((h, w, 4))


def put(a, x0, y0, x1, y1, col):
    x0, x1 = max(0, int(x0)), min(a.shape[1], int(x1))
    y0, y1 = max(0, int(y0)), min(a.shape[0], int(y1))
    if x1 > x0 and y1 > y0:
        a[y0:y1, x0:x1, :3] = col
        a[y0:y1, x0:x1, 3] = 255


def dot(a, x, y, col):
    put(a, x, y, x + 1, y + 1, col)


COAT = m.C("#4a3c30")
COAT_D = COAT * 0.6
HAT = m.C("#221e1c")
SKIN = m.C("#c08a70")
TROUSER = m.C("#24222a")
SHOE = m.C("#100e0e")
PINK = m.C("#ff4ab8")
CYAN = m.C("#5ae8ff")


def neon_light(a):
    """Rim lights: magenta from the left, cyan from the right, on the opaque pixels only."""
    op = a[..., 3] > 0
    left_edge = op & ~np.roll(op, 1, axis=1)
    right_edge = op & ~np.roll(op, -1, axis=1)
    top_edge = op & ~np.roll(op, 1, axis=0)
    a[..., :3] *= 0.85
    a[left_edge, :3] = a[left_edge, :3] * 0.35 + PINK * 0.65
    a[right_edge, :3] = a[right_edge, :3] * 0.4 + CYAN * 0.6
    a[top_edge & ~left_edge & ~right_edge, :3] = a[top_edge & ~left_edge & ~right_edge, :3] * 0.6 + CYAN * 0.25
    a[..., :3] = np.clip(a[..., :3], 0, 255)


def limb(a, pts, col, w=3, outline=True):
    """A sleeve: thick line through the points, with a dark crease so it reads against the coat."""
    if outline:
        limb(a, pts, COAT_D * 0.7, w + 2, False)
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        n = int(max(abs(x1 - x0), abs(y1 - y0))) * 2 + 1
        for k in range(n + 1):
            px = x0 + (x1 - x0) * k / n
            py = y0 + (y1 - y0) * k / n
            put(a, round(px - w / 2), round(py), round(px - w / 2) + w, round(py) + 1, col)


# Smoking poses: where the right hand goes, and where the cigarette's lit tip is (sprite pixels)
SMOKE_POSES = ["pocket", "light", "hold", "puff"]
SMOKE_TIPS = {"pocket": None, "light": (21, 22), "hold": (28, 34), "puff": (21, 22)}


def frame_front(breath, arm=None):
    a = sprite_canvas(FW, FH)
    x, y = 5, FH - 2 - breath * 0     # feet line
    b = breath
    put(a, x + 4, y - 3, x + 10, y, SHOE)
    put(a, x + 12, y - 3, x + 19, y, SHOE)
    put(a, x + 5, y - 14, x + 9, y - 3, TROUSER)
    put(a, x + 13, y - 14, x + 17, y - 3, TROUSER)
    for k in range(26):
        fl = k // 6
        put(a, x + 3 - fl, y - 14 - k, x + 19 + fl, y - 13 - k, COAT)
    put(a, x + 2, y - 52 + b, x + 20, y - 38, COAT)
    put(a, x + 1, y - 50 + b, x + 21, y - 44, COAT)
    put(a, x + 3, y - 32, x + 19, y - 30, COAT_D)
    put(a, x + 10, y - 32, x + 13, y - 30, m.C("#b09060"))
    for k in range(18):
        dot(a, x + 11 + (k < 8) * (8 - k) // 3, y - 50 + k + b, COAT_D)
    put(a, x + 11, y - 30, x + 12, y - 14, COAT_D)
    for k in range(12):
        dot(a, x + 6, y - 28 + k, COAT * 0.8)
        dot(a, x + 16, y - 26 + k, COAT * 0.8)
    if arm != "light":
        put(a, x + 1, y - 46 + b, x + 4, y - 26, COAT * 0.88)
        put(a, x + 2, y - 28, x + 5, y - 25, COAT_D)
    if arm is None:
        put(a, x + 18, y - 46 + b, x + 21, y - 26, COAT * 0.88)
        put(a, x + 17, y - 28, x + 20, y - 25, COAT_D)
    put(a, x + 4, y - 56 + b, x + 18, y - 50 + b, COAT * 1.05)
    put(a, x + 7, y - 54 + b, x + 15, y - 51 + b, COAT_D)
    put(a, x + 7, y - 61 + b, x + 15, y - 54 + b, SKIN)
    put(a, x + 7, y - 61 + b, x + 15, y - 59 + b, SKIN * 0.5)
    dot(a, x + 9, y - 58 + b, SKIN * 0.3)
    dot(a, x + 13, y - 58 + b, SKIN * 0.3)
    put(a, x + 8, y - 56 + b, x + 14, y - 54 + b, SKIN * 0.65)
    put(a, x + 3, y - 63 + b, x + 20, y - 61 + b, HAT)
    put(a, x + 6, y - 68 + b, x + 17, y - 63 + b, HAT)
    put(a, x + 7, y - 69 + b, x + 16, y - 68 + b, HAT)
    put(a, x + 6, y - 65 + b, x + 17, y - 63 + b, m.C("#7a1a2a"))
    put(a, x + 10, y - 69 + b, x + 13, y - 67 + b, HAT * 0.5)
    put(a, x + 3, y - 63 + b, x + 20, y - 62 + b, HAT * 2.2)
    sh = (x + 19, y - 45)                                # right shoulder
    if arm == "pocket":                                  # hand inside the coat, finding the pack
        limb(a, [sh, (x + 20, y - 38), (x + 15, y - 36)], COAT * 1.1)
        put(a, x + 13, y - 38, x + 16, y - 35, SKIN * 0.8)
        put(a, x + 12, y - 37, x + 14, y - 35, m.C("#e0d8c8"))        # the pack's corner
    elif arm in ("light", "puff"):                       # hand up at the mouth
        limb(a, [sh, (x + 21, y - 38), (x + 17, y - 52)], COAT * 1.1)
        put(a, x + 15, y - 55, x + 18, y - 51, SKIN * 0.85)
        put(a, x + 13, y - 56 + b, x + 16, y - 55 + b, m.C("#e0d8c8"))  # cigarette in the lips
        if arm == "light":                               # left hand cupped round a lighter
            limb(a, [(x + 3, y - 45), (x + 1, y - 38), (x + 8, y - 51)], COAT * 1.1)
            put(a, x + 8, y - 54, x + 12, y - 50, SKIN * 0.8)
    elif arm == "hold":                                  # resting, cigarette between two fingers
        limb(a, [sh, (x + 21, y - 37), (x + 19, y - 43)], COAT * 1.1)
        put(a, x + 18, y - 45, x + 21, y - 42, SKIN * 0.85)
        put(a, x + 20, y - 44, x + 23, y - 43, m.C("#e0d8c8"))
    neon_light(a)
    return a


def frame_side(phase):
    """Walk cycle in profile, facing right. phase 0..5."""
    a = sprite_canvas(FW, FH)
    t = phase / 6 * 2 * np.pi
    stride = np.sin(t)
    bob = int(round(abs(np.cos(t)) * 1))     # body rises mid-stride
    y = FH - 2
    cx = 15
    # legs: front leg (near) and back leg (far)
    for sgn, shade in ((-1, 0.65), (1, 1.0)):
        off = sgn * stride * 6
        swinging = sgn * np.cos(t) > 0            # this leg is moving forward
        lift = 3 if swinging and abs(off) < 4 else 0
        hip = (cx, y - 22 - bob)
        foot = (cx + off, y - 1 - lift)
        knee = ((hip[0] + foot[0]) / 2 + 2 + lift, (hip[1] + foot[1]) / 2)
        for (p0, p1) in ((hip, knee), (knee, foot)):
            for k in range(12):
                px = p0[0] + (p1[0] - p0[0]) * k / 11
                py = p0[1] + (p1[1] - p0[1]) * k / 11
                put(a, round(px) - 1, round(py), round(px) + 2, round(py) + 1, TROUSER * shade)
        fx, fy = int(round(foot[0])), int(round(foot[1]))
        heel_up = (not swinging) and off < -2
        put(a, fx - 2, fy - 2 - heel_up, fx + 5, fy + 1, SHOE * (shade + 0.3))
        dot(a, fx + 4, fy - 2, SHOE * 3)
    # coat: tapered, hem sways opposite to stride
    sway = int(round(-stride * 1.5))
    for k in range(36):
        yy = y - 17 - k - bob
        half = 6 + max(0, (12 - k)) // 4
        put(a, cx - half + sway * (k < 14), yy, cx + half + 1 + sway * (k < 14), yy + 1, COAT)
    put(a, cx - 6, y - 55 - bob, cx + 7, y - 50 - bob, COAT)            # shoulders
    put(a, cx - 6, y - 33 - bob, cx + 7, y - 31 - bob, COAT_D)          # belt
    put(a, cx + 5, y - 33 - bob, cx + 7, y - 31 - bob, m.C("#b09060"))
    for k in range(30):                                                  # front edge of the coat
        dot(a, cx + 5 + (k > 14) + (k > 24), y - 50 + k - bob, COAT_D)
    # arm swings with the stride (opposite to the near leg)
    arm = int(round(-stride * 4))
    for k in range(18):
        px = int(round(cx + arm * k / 17))
        put(a, px - 2, y - 50 + k - bob, px + 2, y - 49 + k - bob, COAT * 0.8)
    put(a, cx + arm - 1, y - 33 - bob, cx + arm + 2, y - 30 - bob, SKIN * 0.8)
    # collar + head in profile
    put(a, cx - 6, y - 59 - bob, cx + 1, y - 52 - bob, COAT * 1.05)
    put(a, cx - 2, y - 63 - bob, cx + 6, y - 55 - bob, SKIN)
    put(a, cx - 2, y - 63 - bob, cx + 1, y - 56 - bob, m.C("#2a201c"))   # hair at the back
    dot(a, cx + 6, y - 60 - bob, SKIN)                                    # nose
    dot(a, cx + 4, y - 61 - bob, SKIN * 0.3)                              # eye
    put(a, cx + 1, y - 57 - bob, cx + 6, y - 55 - bob, SKIN * 0.65)
    put(a, cx - 5, y - 65 - bob, cx + 10, y - 63 - bob, HAT)              # brim, longer in front
    put(a, cx - 3, y - 70 - bob, cx + 6, y - 65 - bob, HAT)
    put(a, cx - 2, y - 71 - bob, cx + 5, y - 70 - bob, HAT)
    put(a, cx + 1, y - 71 - bob, cx + 3, y - 69 - bob, HAT * 0.5)
    put(a, cx - 3, y - 67 - bob, cx + 6, y - 65 - bob, m.C("#7a1a2a"))
    put(a, cx - 5, y - 65 - bob, cx + 10, y - 64 - bob, HAT * 2.2)
    neon_light(a)
    return a


def frame_back(step):
    """Seen from behind, walking away (into a doorway). step 0/1 alternates the feet."""
    a = sprite_canvas(FW, FH)
    x, y = 5, FH - 2
    lift = (3, 0) if step == 0 else (0, 3)
    put(a, x + 4, y - 3 - lift[0], x + 10, y - lift[0], SHOE)
    put(a, x + 12, y - 3 - lift[1], x + 19, y - lift[1], SHOE)
    put(a, x + 5, y - 14, x + 9, y - 3 - lift[0], TROUSER)
    put(a, x + 13, y - 14, x + 17, y - 3 - lift[1], TROUSER)
    for k in range(26):
        fl = k // 6
        put(a, x + 3 - fl, y - 14 - k, x + 19 + fl, y - 13 - k, COAT)
    put(a, x + 2, y - 52, x + 20, y - 38, COAT)
    put(a, x + 1, y - 50, x + 21, y - 44, COAT)
    put(a, x + 3, y - 34, x + 19, y - 32, COAT_D)                   # back belt
    put(a, x + 11, y - 30, x + 12, y - 14, COAT_D)                  # back vent
    for k in range(10):
        dot(a, x + 7, y - 48 + k, COAT * 0.8)                      # shoulder yoke seams
        dot(a, x + 15, y - 48 + k, COAT * 0.8)
    put(a, x + 1, y - 46, x + 4, y - 24, COAT * 0.88)
    put(a, x + 18, y - 46, x + 21, y - 24, COAT * 0.88)
    put(a, x + 4, y - 57, x + 18, y - 50, COAT * 1.05)              # collar up, from behind
    put(a, x + 7, y - 60, x + 15, y - 56, m.C("#2a201c"))           # back of the head
    put(a, x + 3, y - 63, x + 20, y - 60, HAT)
    put(a, x + 6, y - 68, x + 17, y - 63, HAT)
    put(a, x + 7, y - 69, x + 16, y - 68, HAT)
    put(a, x + 6, y - 65, x + 17, y - 63, m.C("#7a1a2a"))
    put(a, x + 3, y - 63, x + 20, y - 62, HAT * 2.2)
    neon_light(a)
    return a


def sprite_sheet():
    frames = ([frame_front(0), frame_front(1)] + [frame_side(i) for i in range(6)]
              + [frame_back(0), frame_back(1)] + [frame_front(0, p) for p in SMOKE_POSES])
    sheet = np.concatenate(frames, axis=1)
    return np.clip(sheet, 0, 255).astype(np.uint8)


# ------------------------------------------------------------------ pedestrians
PW, PH = 44, 92
LOOKS = [
    dict(coat="#2c3a4a", trousers="#1c1c22", skin="#d0a080", head="fedora", hat="#1a1a1e", umbrella=None, tall=0),
    dict(coat="#6a2a36", trousers="#1a1418", skin="#e0b090", head="hair_long", hair="#2a1a14", umbrella="#141418", tall=-3, skirt=True),
    dict(coat="#4a4a3a", trousers="#22221c", skin="#8a5a40", head="cap", hat="#30302a", umbrella=None, tall=1),
    dict(coat="#20262e", trousers="#141418", skin="#c89070", head="bare", hair="#141010", umbrella="#7a1430", tall=2),
    dict(coat="#5a4a3a", trousers="#2a2420", skin="#f0c8a8", head="hair_bun", hair="#8a5a2a", umbrella="#1a3a5a", tall=-4, skirt=True),
    dict(coat="#3a2a4a", trousers="#1a1620", skin="#a06a50", head="hood", hat="#3a2a4a", umbrella=None, tall=0),
]


def ped_frame(phase, look):
    a = sprite_canvas(PW, PH)
    t = phase / 6 * 2 * np.pi
    stride = np.sin(t)
    bob = int(round(abs(np.cos(t))))
    y = PH - 2
    cx = PW // 2
    coat, trou, skin = m.C(look["coat"]), m.C(look["trousers"]), m.C(look["skin"])
    tall = look.get("tall", 0)
    for sgn, shade in ((-1, 0.65), (1, 1.0)):
        off = sgn * stride * 5
        swinging = sgn * np.cos(t) > 0
        lift = 3 if swinging and abs(off) < 3.5 else 0
        hip = (cx, y - 22 - bob)
        foot = (cx + off, y - 1 - lift)
        knee = ((hip[0] + foot[0]) / 2 + 2 + lift, (hip[1] + foot[1]) / 2)
        for (p0, p1) in ((hip, knee), (knee, foot)):
            for k in range(12):
                px = p0[0] + (p1[0] - p0[0]) * k / 11
                py = p0[1] + (p1[1] - p0[1]) * k / 11
                put(a, round(px) - 1, round(py), round(px) + 2, round(py) + 1,
                    (skin * 0.8 if look.get("skirt") else trou) * shade)
        fx, fy = int(round(foot[0])), int(round(foot[1]))
        put(a, fx - 2, fy - 2, fx + 4, fy + 1, SHOE * (shade + 0.3))
    hem = 21 if not look.get("skirt") else 19
    sway = int(round(-stride * 1.5))
    top = 52 + tall
    for k in range(top - hem):
        yy = y - hem - k - bob
        half = 5 + max(0, (10 - k)) // 4 + (1 if look.get("skirt") and k < 8 else 0)
        put(a, cx - half + sway * (k < 10), yy, cx + half + 1 + sway * (k < 10), yy + 1, coat)
    put(a, cx - 5, y - top - 3 - bob, cx + 6, y - top + 2 - bob, coat)
    for k in range(top - hem - 4):
        dot(a, cx + 5, y - top + k - bob, coat * 0.6)
    arm = int(round(-stride * 4))
    if look.get("umbrella"):
        arm = 2
    for k in range(17):
        px = int(round(cx + arm * k / 16))
        put(a, px - 1, y - top + k - bob, px + 2, y - top + 1 + k - bob, coat * 0.8)
    put(a, cx + arm - 1, y - top + 16 - bob, cx + arm + 2, y - top + 19 - bob, skin * 0.8)
    hy = y - top - 3 - bob          # neck line
    put(a, cx - 2, hy - 8, cx + 5, hy, skin)
    dot(a, cx + 5, hy - 5, skin)
    dot(a, cx + 3, hy - 6, skin * 0.3)
    head = look["head"]
    if head == "fedora":
        put(a, cx - 4, hy - 10, cx + 9, hy - 8, m.C(look["hat"]))
        put(a, cx - 2, hy - 15, cx + 5, hy - 10, m.C(look["hat"]))
    elif head == "cap":
        put(a, cx - 3, hy - 12, cx + 5, hy - 8, m.C(look["hat"]))
        put(a, cx + 4, hy - 9, cx + 9, hy - 8, m.C(look["hat"]))
    elif head == "hood":
        put(a, cx - 4, hy - 12, cx + 4, hy + 1, m.C(look["hat"]))
        put(a, cx - 4, hy - 12, cx + 5, hy - 10, m.C(look["hat"]))
        put(a, cx + 1, hy - 9, cx + 5, hy - 1, skin * 0.75)      # face in the hood's shadow
        dot(a, cx + 5, hy - 5, skin * 0.75)
        dot(a, cx + 3, hy - 6, skin * 0.25)
    else:
        hair = m.C(look["hair"])
        put(a, cx - 3, hy - 11, cx + 5, hy - 8, hair)
        put(a, cx - 3, hy - 9, cx, hy - 3, hair)
        if head == "hair_long":
            put(a, cx - 4, hy - 8, cx, hy + 5, hair)
        if head == "hair_bun":
            put(a, cx - 5, hy - 12, cx - 2, hy - 8, hair)
    if look.get("umbrella"):
        uc = m.C(look["umbrella"])
        uy = hy - 18
        for i in range(-16, 17):
            arc = int(7 - (i / 16) ** 2 * 7)
            put(a, cx + 2 + i, uy - arc, cx + 3 + i, uy + 1, uc * (0.75 + 0.25 * ((i + 16) % 8 < 4)))
        put(a, cx + 2, uy - 9, cx + 3, uy - 7, uc)
        put(a, cx + 2, uy, cx + 3, y - top + 17 - bob, m.C("#202020"))
    neon_light(a)
    return a


def ped_sheet():
    rows = [np.concatenate([ped_frame(i, look) for i in range(6)], axis=1) for look in LOOKS]
    return np.clip(np.concatenate(rows, axis=0), 0, 255).astype(np.uint8)


def car_sprite(seed):
    set_width(140)
    rng = np.random.default_rng(seed)
    cv = m.Canvas(rng)
    cv.alb[:] = -1000
    P = palette()
    m.car(cv, 10, dict(car_col="#2a1a34"), P)
    mask = (cv.alb[..., 0] > -500) | (cv.emi.max(axis=2) > 0)
    col = np.clip(cv.alb, 0, None) * (m.C("#6a5a8a") / 255) + cv.emi
    # neon rim along the roof and the top of the body
    top = mask & ~np.roll(mask, 1, axis=0)
    col[top] = col[top] * 0.4 + PINK * 0.6
    ys, xs = np.nonzero(mask)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    rgba = np.dstack([np.clip(col, 0, 255), mask * 255.0])[y0:y1, x0:x1]
    return rgba.astype(np.uint8), int(m.H - y1), int(10 - x0)


def main(out):
    os.makedirs(out, exist_ok=True)
    Image.fromarray(render_far(61)).save(os.path.join(out, "far.png"))
    near, front, meta = render_near(66)
    Image.fromarray(near, "RGBA").save(os.path.join(out, "near.png"))
    Image.fromarray(front, "RGBA").save(os.path.join(out, "front.png"))
    Image.fromarray(sprite_sheet(), "RGBA").save(os.path.join(out, "detective.png"))
    Image.fromarray(ped_sheet(), "RGBA").save(os.path.join(out, "pedestrians.png"))
    car, gap_below, _ = car_sprite(7)
    Image.fromarray(car, "RGBA").save(os.path.join(out, "car.png"))
    bus, front_door, rear_door = v.bus_sprite()
    Image.fromarray(bus, "RGBA").save(os.path.join(out, "bus.png"))
    meta.update(bus_w=bus.shape[1] // 2, bus_h=bus.shape[0], bus_front_door=front_door, bus_rear_door=rear_door)
    meta.update(smoke_frame=10, smoke_tips=[list(SMOKE_TIPS[p]) if SMOKE_TIPS[p] else [-1, -1] for p in SMOKE_POSES])
    meta.update(sprite_w=FW, sprite_h=FH, idle_frames=2, walk_frames=6, back_frame=8, ped_w=PW, ped_h=PH, ped_looks=len(LOOKS), ped_frames=6, car_bottom_y=m.H - gap_below)
    with open(os.path.join(out, "scene.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print("assets written to", out, meta)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "app/src/main/assets")
