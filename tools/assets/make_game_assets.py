"""Builds the in-game art for the Neon Chinatown theme (concept 6).

    python3 tools/assets/make_game_assets.py app/src/main/assets

Writes:
  near.png       the walkable street, 1080x600 game pixels (4 phone screens wide), transparent sky
  far.png        sky + distant skyline for parallax, 540x600
  detective.png  sprite sheet, 8 frames of 32x80: 2 idle (facing camera) + 6 walk (facing right)
  car.png        a car driving left, with its headlight on the left edge
  scene.json     positions the game needs (sidewalk line, lamps, manholes...)
"""
import json
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "concepts"))
import make_phone_concepts as m  # noqa: E402

H = m.H
WORLD_W = 1080
FAR_W = 540
THEME = dict(m.CONCEPTS[5])          # 6. Neon Chinatown
THEME.update(rain=0, steam=[], car=None, vignette=False)
NEONS = ["#ff2aa0", "#2ae0ff", "#ffe02a", "#ff2aa0", "#9a5cff", "#2ae0ff", "#ff5a2a"]
BOARDS = ["#ffe02a", "#ff2aa0", "#2ae0ff", None, "#ff5a2a", None, "#ffe02a", "#9a5cff"]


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
    cfg = dict(THEME, drains=[30, 330, 700, 980], manholes=manholes)
    m.paint_sky(cv, cfg, P)
    m.paint_far_city(cv, cfg, P)
    cv.occ[:] = False                      # from here on, everything belongs to the near layer
    bld_cols = ["#40303e", "#2e3240", "#3a2a30", "#30303a", "#44323a", "#2a2e3a"]
    x, i = -6, 0
    lots = []
    while x < WORLD_W:
        bw = int(rng.integers(110, 165))
        top = m.WALK_TOP - int(rng.integers(250, 390))
        cfg_b = dict(cfg, board_neon=BOARDS[i % len(BOARDS)])
        gf_top, cols, sx, ww, fh = m.paint_building(cv, cfg_b, P, x, x + bw, top, bld_cols[i % len(bld_cols)])
        lots.append((x, x + bw, gf_top, m.C(bld_cols[i % len(bld_cols)]), top, fh, cfg_b))
        x += bw + (int(rng.integers(8, 18)) if rng.random() < 0.25 else 0)   # sometimes an alley
        i += 1
    for (x0, x1, gf_top, base, top, fh, cfg_b) in lots:
        if rng.random() < 0.5:
            m.fire_escape(cv, max(x0 + 6, (x0 + x1) // 2 - 20), top + 14 + fh - 2, gf_top - 10, fh, P)
    for (x0, x1, gf_top, base, top, fh, cfg_b) in lots:
        m.storefront(cv, cfg_b, P, x0, x1, gf_top, base)
    signs = []
    for k, (x0, x1, gf_top, base, top, fh, cfg_b) in enumerate(lots):
        if rng.random() < 0.8:
            h = int(rng.integers(40, 70))
            sx = x1 - 4 if k % 2 == 0 else x0 + 6
            sy = gf_top - h - 30 - int(rng.integers(0, 80))
            m.blade_sign(cv, sx, sy, h, NEONS[k % len(NEONS)], P)
            if sx + 10 <= WORLD_W:
                signs.append([int(sx), int(sy), 10, int(h)])
    m.paint_street(cv, cfg, P)
    for lx in lamps:
        m.street_lamp(cv, lx, P, cfg)
    for k, px in enumerate(range(120, WORLD_W - 20, 140)):
        px += int(rng.integers(-20, 20))
        if all(abs(px - lx) > 14 for lx in lamps):
            (m.hydrant if k % 3 == 0 else m.trash_can)(cv, px)
    img = m.compose(cv, cfg, P)
    img = m.post(img, cfg, P, rng)
    alpha = cv.occ.copy()
    alpha[m.WALK_TOP - 2:] = True
    # keep the thin bloom halo around near things so edges don't look cut out
    rgba = np.dstack([img, (alpha * 255).astype(np.uint8)])[:, :WORLD_W]
    meta = dict(world_w=WORLD_W, height=H, walk_top=m.WALK_TOP, curb_top=m.CURB_TOP, road_top=m.ROAD_TOP,
                feet_y=m.CURB_TOP - 14, lamps=lamps, signs=signs, manholes=manholes, manhole_y=584, far_w=FAR_W)
    return rgba, meta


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


def frame_front(breath):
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
    put(a, x + 1, y - 46 + b, x + 4, y - 26, COAT * 0.88)
    put(a, x + 18, y - 46 + b, x + 21, y - 26, COAT * 0.88)
    put(a, x + 2, y - 28, x + 5, y - 25, COAT_D)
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
    dot(a, x + 15, y - 55 + b, m.C("#ff8c40"))          # cigarette
    dot(a, x + 16, y - 55 + b, m.C("#e0d8c8"))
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


def sprite_sheet():
    frames = [frame_front(0), frame_front(1)] + [frame_side(i) for i in range(6)]
    sheet = np.concatenate(frames, axis=1)
    return np.clip(sheet, 0, 255).astype(np.uint8)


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
    near, meta = render_near(66)
    Image.fromarray(near, "RGBA").save(os.path.join(out, "near.png"))
    Image.fromarray(sprite_sheet(), "RGBA").save(os.path.join(out, "detective.png"))
    car, gap_below, _ = car_sprite(7)
    Image.fromarray(car, "RGBA").save(os.path.join(out, "car.png"))
    meta.update(sprite_w=FW, sprite_h=FH, idle_frames=2, walk_frames=6, car_bottom_y=m.H - gap_below)
    with open(os.path.join(out, "scene.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print("assets written to", out, meta)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "app/src/main/assets")
