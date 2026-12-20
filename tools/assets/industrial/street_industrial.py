import sys, inspect, textwrap
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import projects2 as p2
import detail as d
g, v, m, C = p2.g, p2.v, p2.m, p2.C
W = m.WALK_TOP
tag = p2.tag

LAMPS = [22, 212, 462, 630, 846, 1072]

def stencil(cv, x, y, word, col, scale=2, k=0.75):
    mk = v.glyph_mask(word, p2.FONT_X)
    v.stamp(cv, mk, x, y, col, scale=scale, k=k)

def dock_light(cv, x, y, col="#ffb860", reach=70):
    cv.r(x - 4, y, x + 5, y + 2, (24, 24, 28)); cv.r(x - 3, y + 2, x + 4, y + 7, (40, 40, 46))
    cv.r(x - 2, y + 3, x + 3, y + 6, C(col) * 1.8, layer="emi")
    for k in range(-3, 4, 2):
        cv.r(x + k, y + 2, x + k + 1, y + 7, (24, 24, 28))                      # cage
    L = C(col)
    for dy in range(8, reach):                                                  # cone on the wall and dock
        half = 5 + int(dy * 0.6); a = 0.8 * (1 - dy / reach) ** 1.3
        for xx in range(-half, half + 1):
            if 0 <= x + xx < cv.emi.shape[1] and y + dy < W:
                cv.emi[y + dy, x + xx, :3] += L * a * (1 - (abs(xx) / half) ** 2) * 0.4
    cv.light(x, y + 6, col, 80, 0.9)

def warehouse(cv, rng, P, x0, x1, top, col, idx, doors):
    base = C(col)
    cv.emi[top:W, max(0, x0):x1] = 0                              # nothing may glow through the wall
    for xx in range(x0, x1):                                                    # corrugated sheet
        cv.r(xx, top, xx + 1, W, base * (1.0 if xx % 6 < 3 else 0.85))
    for _ in range((x1 - x0) // 14):                                            # rust streaks
        sx = int(rng.integers(x0 + 2, x1 - 2)); ln = int(rng.integers(30, 120))
        cv.r(sx, top + 6, sx + 2, top + 6 + ln, C("#5a3426"), 0.35)
    cv.occ[top:W, x0:x1] = True
    cv.r(x0 - 2, top - 6, x1 + 2, top, base * 1.5); cv.r(x0 - 2, top - 1, x1 + 2, top + 1, base * 0.4)
    for vx in [q for q in range(x0 + 20, x1 - 20, 46) if all(abs(q + 7 - lp) > 44 for lp in LAMPS)]:   # rooftop vents / whirlybirds
        cv.r(vx, top - 14, vx + 14, top - 6, (50, 54, 60)); cv.r(vx + 3, top - 20, vx + 11, top - 14, (80, 84, 92))
    for wx in range(x0 + 14, x1 - 20, 28):                                      # high caged windows
        cv.r(wx, top + 22, wx + 18, top + 32, (10, 10, 14))
        if rng.random() < 0.22:
            v.E(cv, wx + 1, top + 23, wx + 17, top + 31, "#ffc070", 0.55)
        for gx_ in range(wx, wx + 19, 4):
            cv.r(gx_, top + 22, gx_ + 1, top + 32, (60, 62, 68))
        cv.r(wx, top + 27, wx + 18, top + 28, (60, 62, 68))
    for py in (top + 52,):                                                      # pipe run along the wall
        cv.r(x0, py, x1, py + 5, (66, 70, 78)); cv.r(x0, py, x1, py + 1, (118, 124, 134)); cv.r(x0, py + 4, x1, py + 5, (30, 32, 36))
        for bx in range(x0 + 10, x1, 36):
            cv.r(bx, py - 1, bx + 3, py + 7, (30, 32, 36))
    word = ["LOADING", "DOCKS", "STORAGE", "FREIGHT"][idx % 4]
    stencil(cv, x1 - 38, top + 62, str(idx + 3) if False else "NO", "#d8d0b8", 2) if False else None
    # loading dock: platform, bumpers, roll-up doors, caged lights
    pf = W - 14
    cv.r(x0, pf, x1, W, C("#4a4c52")); cv.r(x0, pf, x1, pf + 2, C("#7a7c84"))
    for sx in range(x0, x1, 8):
        cv.r(sx, pf + 2, sx + 4, pf + 5, C("#d8b020") * 0.85)                    # hazard edge
    n = max(1, (x1 - x0 - 24) // 70)
    gap = (x1 - x0 - n * 56) // (n + 1)
    for i in range(n):
        dx = x0 + gap + i * (56 + gap)
        top_d = pf - 96
        cv.r(dx - 4, top_d - 6, dx + 60, pf, base * 0.55)                       # frame
        cv.r(dx - 4, top_d - 6, dx + 60, top_d - 4, base * 1.3)
        opn = rng.random() < 0.4
        door_bot = pf - 44 if opn else pf
        for yy in range(top_d, door_bot, 4):                                    # roll-up slats
            cv.r(dx, yy, dx + 56, yy + 3, C("#6a7280") * (0.9 + 0.1 * ((yy // 4) % 2)))
            cv.r(dx, yy + 3, dx + 56, yy + 4, (20, 22, 26))
        if opn:                                                                 # lit interior under a half-raised door
            cv.r(dx, door_bot, dx + 56, pf, (12, 10, 12))
            v.E(cv, dx + 2, door_bot + 2, dx + 54, pf - 1, "#ffb860", 0.55)
            cv.r(dx + 8, pf - 20, dx + 26, pf, C("#7a5a30")); cv.r(dx + 8, pf - 20, dx + 26, pf - 18, C("#a07a44"))   # crates
            cv.r(dx + 30, pf - 14, dx + 46, pf, C("#6a4a28"))
            cv.light(dx + 28, pf - 10, "#ffb860", 90, 0.8)
            cv.r(dx, door_bot - 3, dx + 56, door_bot, (30, 32, 38))
        cv.r(dx + 20, top_d + 10, dx + 36, top_d + 20, (14, 14, 18)) if not opn else None
        for bx in (dx - 3, dx + 58):                                            # rubber bumpers
            cv.r(bx, pf - 14, bx + 3, pf, (16, 16, 18))
        for k in range(top_d - 4, top_d + 2):                                   # warning chevrons on the lintel
            pass
        cv.r(dx - 4, top_d - 12, dx + 60, top_d - 6, C("#d8b020") * 0.7)
        for cx_ in range(dx - 4, dx + 60, 8):
            cv.r(cx_, top_d - 12, cx_ + 4, top_d - 6, (12, 12, 14))
        text_n = str(i + 1)
        dock_light(cv, dx + 28, top_d - 28 if False else top_d - 26, "#ffb860" if (i + idx) % 3 else "#ff9ad0")
        stencil(cv, dx + 24, top_d - 4 + 14 + 40, text_n, "#d8d0b8", 2) if False else None
        doors.append(dict(x=int(dx), y=int(top_d), w=56, h=int(pf - top_d), lit=opn, color=[255, 184, 96]))
    # a pedestrian door at one end with a lamp
    ex = x1 - 30
    cv.r(ex - 2, W - 64, ex + 20, W, base * 0.5); cv.r(ex, W - 62, ex + 18, W - 14, (22, 24, 28))
    cv.r(ex + 12, W - 40, ex + 14, W - 38, (190, 170, 90))
    cv.r(ex + 2, W - 58, ex + 16, W - 48, (10, 10, 14)); v.E(cv, ex + 3, W - 57, ex + 15, W - 49, "#ffd890", 0.3) if idx % 2 else None
    doors.append(dict(x=int(ex), y=int(W - 62), w=18, h=48, lit=False, color=[255, 200, 140]))

def chimney(cv, rng, x, top, wd=24, light=True):
    brick = C("#8a4a3c")
    cv.emi[top:W, max(0, x - 4):x + wd + 5, :] = 0                       # nothing glows through the stack
    for yy in range(top, W):
        taper = int((yy - top) * 0.012)
        cv.r(x - taper, yy, x + wd + taper, yy + 1, brick * (0.8 + 0.2 * ((yy // 4) % 2)))
        cv.r(x - taper, yy, x - taper + 3, yy + 1, brick * 1.4); cv.r(x + wd + taper - 2, yy, x + wd + taper, yy + 1, brick * 0.45)
    for by in range(top + 8, W - 40, 56):                                       # white bands
        cv.r(x - 2, by, x + wd + 2, by + 6, C("#d8d0c0") * 0.8)
    cv.r(x - 3, top, x + wd + 3, top + 4, brick * 1.5)
    cv.occ[top:W, x - 4:x + wd + 5] = True
    if light:
        v.E(cv, x + wd // 2 - 2, top - 6, x + wd // 2 + 2, top - 2, "#ff2020", 3.0); cv.light(x + wd / 2, top - 4, "#ff3030", 46, 0.8)
    for k in range(14):                                                         # smoke plume, lit pink from below
        px_ = x + wd // 2 + int(k * 7 + np.sin(k * 0.8) * 6); py_ = top - 10 - k * 14; rr = 8 + k * 3
        for yy in range(-rr, rr + 1):
            for xx in range(-rr, rr + 1):
                if xx * xx + yy * yy <= rr * rr and (xx * 3 + yy * 7 + k) % 5:
                    a = 0.85 * (1 - k / 15)
                    cv.p(px_ + xx, py_ + yy, (120, 92, 140), a); cv.p(px_ + xx, py_ + yy, C("#7a3a8a"), a * 0.9, layer="emi")

def crane(cv, rng, cx, base_y, top_y):
    """A tower crane standing behind the right-hand warehouse: lattice mast, jib, counter-jib, cab and hook."""
    steel = C("#4a5260"); dark = C("#1c1e26")
    w = 16
    before = np.concatenate([cv.alb, cv.emi], axis=2).copy()
    n_lights = len(cv.lights)
    for y in range(top_y, base_y):                                          # lattice mast
        for px in (cx - w // 2, cx + w // 2 - 2):
            cv.r(px, y, px + 2, y + 1, steel * (1.0 if px == cx - w // 2 else 0.7))
        k = (y - top_y) % 16
        ddx = int(k * (w - 2) / 16) if ((y - top_y) // 16) % 2 == 0 else int((16 - k) * (w - 2) / 16)
        cv.r(cx - w // 2 + ddx, y, cx - w // 2 + ddx + 2, y + 1, steel * 0.8)
    for y in range(top_y, base_y, 16):
        cv.r(cx - w // 2, y, cx + w // 2, y + 2, steel * 0.9)
    cv.r(cx - w // 2 - 3, top_y - 6, cx + w // 2 + 3, top_y + 6, dark)         # slewing unit
    cv.r(cx - 12, top_y - 22, cx + 14, top_y - 6, C("#c8a020") * 0.85)         # cab, hazard yellow
    cv.r(cx - 10, top_y - 20, cx + 2, top_y - 12, (16, 22, 30)); v.E(cv, cx - 10, top_y - 20, cx + 2, top_y - 12, "#ffd890", 0.35)
    jt = top_y - 26
    for x in range(cx - 70, cx + 150):                                          # jib and counter-jib: triangular truss
        a = 0 if x > cx else 0
        cv.r(x, jt, x + 1, jt + 2, steel); cv.r(x, jt + 9, x + 1, jt + 10, steel * 0.7)
        if (x // 8) % 2 == 0:
            for k in range(9):
                cv.p(x + k // 2 if (x // 8) % 4 == 0 else x + 4 - k // 2, jt + k, steel * 0.8)
    cv.r(cx + 6, jt - 16, cx + 9, jt, steel); cv.r(cx - 26, jt - 8, cx + 6, jt - 6, steel * 0.7)   # A-frame + pendants
    for x in range(cx + 8, cx + 150, 2):
        cv.p(x, jt - 16 + (x - cx - 8) * 16 // 142, steel * 0.7)
    for x in range(cx - 50, cx + 6, 2):
        cv.p(x, jt - 8 + (cx - x) // 9, steel * 0.7)
    cv.r(cx - 72, jt - 2, cx - 40, jt + 12, C("#2a2e38")); cv.r(cx - 72, jt - 2, cx - 40, jt, C("#5a6070"))  # counterweights
    for k in range(4):
        cv.r(cx - 70 + k * 8, jt, cx - 66 + k * 8, jt + 12, C("#14161c"))
    tx = cx + 98                                                                 # trolley, cable and hook
    cv.r(tx - 5, jt + 10, tx + 6, jt + 15, dark)
    for y in range(jt + 15, jt + 110):
        cv.p(tx, y, (60, 64, 72))
    cv.r(tx - 4, jt + 110, tx + 5, jt + 118, C("#d8b020")); cv.r(tx - 1, jt + 118, tx + 2, jt + 123, (70, 74, 82))
    for lx, ly in ((cx + 148, jt - 2), (cx, top_y - 28), (cx - 70, jt - 4)):     # red warning lights
        v.E(cv, lx - 2, ly - 3, lx + 2, ly + 1, "#ff2020", 3.2); cv.light(lx, ly - 1, "#ff3030", 46, 0.7)
    after = np.concatenate([cv.alb, cv.emi], axis=2)
    h = 170
    a_, b_ = cx - h, cx + h + 1                                                 # flip about the mast so the long jib points left
    ch = (np.abs(after - before).max(axis=2) > 0.5)
    reg_ch = ch[:, a_:b_][:, ::-1]
    reg_after = after[:, a_:b_][:, ::-1]
    merged = before.copy()
    merged[:, a_:b_][reg_ch] = reg_after[reg_ch]
    merged[:, a_:b_][ch[:, a_:b_] & ~reg_ch] = before[:, a_:b_][ch[:, a_:b_] & ~reg_ch]
    cv.alb[:] = merged[..., :3]; cv.emi[:] = merged[..., 3:]
    full = np.zeros_like(ch); full[:, a_:b_] = reg_ch
    cv.occ |= full
    cv.lights[n_lights:] = [(2 * cx - lx, ly, lc, lr, ls) for (lx, ly, lc, lr, ls) in cv.lights[n_lights:]]

def factory(cv, rng, P, x0, x1, top, col, doors):
    cfg = dict(g.THEME, texture="brick")
    base = C(col)
    cv.emi[top:W, max(0, x0):x1] = 0
    ann = x1 - 92                                                              # the boiler house on the right carries the stacks
    m.facade_texture(cv, cfg, P, x0, ann, top, base)
    m.facade_texture(cv, cfg, P, ann, x1, top - 40, base * 0.72)
    cv.occ[top:W, x0:ann] = True; cv.occ[top - 40:W, ann:x1] = True
    n = (ann - x0) // 44                                                       # sawtooth roof with lit skylights
    _b = np.concatenate([cv.alb, cv.emi], axis=2).copy()
    for t in range(n + 1):
        tx = x0 + t * 44
        for k in range(30):
            cv.r(tx, top - k, min(ann, tx + 44 - int(k * 44 / 30)), top - k + 1, base * (0.6 + k * 0.004))
        cv.r(tx + 2, top - 24, min(ann, tx + 6), top - 8, (14, 16, 22)); v.E(cv, tx + 2, top - 24, min(ann, tx + 6), top - 8, "#6a8ab0", 0.3)
    _m = (np.abs(cv.alb - _b[..., :3]).max(axis=2) > 0.5)
    cv.emi[_m] = 0                                                             # the roof is solid: no sky glow through it
    for t in range(n + 1):
        tx = x0 + t * 44
        v.E(cv, tx + 2, top - 24, min(ann, tx + 6), top - 8, "#6a8ab0", 0.3)
    cv.occ |= (np.abs(np.concatenate([cv.alb, cv.emi], axis=2) - _b).max(axis=2) > 0.5) | _m
    cv.r(x0, top, ann, top + 4, base * 1.7); cv.r(x0, top + 4, ann, top + 6, base * 0.4)         # cornice
    cv.r(ann, top - 42, x1, top - 38, base * 1.5)
    # furnace windows, three, in the main hall
    ww_ = (ann - x0 - 28) // 3 - 14
    for k in range(3):
        wx = x0 + 14 + k * (ww_ + 14)
        for yy in range(top + 30, top + 100):
            cv.r(wx, yy, wx + ww_, yy + 1, (10, 8, 8))
        for yy in range(top + 22, top + 30):
            cv.r(wx + (8 - (yy - top - 22)), yy, wx + ww_ - (8 - (yy - top - 22)), yy + 1, (10, 8, 8))
        cv.r(wx - 2, top + 20, wx + ww_ + 2, top + 22, base * 1.7); cv.r(wx - 2, top + 100, wx + ww_ + 2, top + 103, base * 1.7)   # stone sill and lintel
        glow = ["#ff7a30", "#ffa040", "#ff5a28"][k % 3]
        v.E(cv, wx + 2, top + 32, wx + ww_ - 2, top + 98, glow, 0.42)
        for gy_ in range(top + 32, top + 98, 8):
            cv.r(wx, gy_, wx + ww_, gy_ + 1, (24, 20, 20))
        for gx_ in range(wx, wx + ww_, 7):
            cv.r(gx_, top + 30, gx_ + 1, top + 99, (24, 20, 20))
        cv.light(wx + ww_ / 2, top + 66, glow, 100, 0.8)
    for py in (top + 118, top + 128):                                           # pipes across the facade, into the boiler house
        cv.r(x0, py, x1, py + 4, (70, 74, 82)); cv.r(x0, py, x1, py + 1, (130, 136, 146)); cv.r(x0, py + 3, x1, py + 4, (28, 30, 34))
    for vx in (x0 + 22, ann - 18):
        cv.r(vx, top + 118, vx + 5, W - 50, (60, 64, 72)); cv.r(vx, top + 118, vx + 1, W - 50, (120, 126, 136))
        for k in range(top + 140, W - 56, 36):
            cv.r(vx - 1, k, vx + 6, k + 3, (30, 32, 36))
    gx_g = x0 + (ann - x0) // 2 - 22
    gx_sign0, gx_sign1 = gx_g - 26, gx_g + 96
    # lower row of barred windows with a dim work light behind them
    for k in range(4):
        wx = x0 + 34 + k * 40
        if wx + 24 > ann - 24: continue
        if wx + 28 > gx_sign0 and wx - 2 < gx_sign1: continue
        cv.r(wx - 2, top + 150, wx + 26, top + 176, base * 1.5); cv.r(wx, top + 152, wx + 24, top + 174, (10, 10, 14))
        if k % 2 == 0:
            v.E(cv, wx + 1, top + 153, wx + 23, top + 173, "#ffc070", 0.32)
        for gx_ in range(wx + 3, wx + 24, 5):
            cv.r(gx_, top + 152, gx_ + 1, top + 174, (50, 52, 58))
    cv.r(x0, W - 60, ann, W, base * 0.75)
    # main gate with a lit transom and a proper sign board above it
    gx = x0 + (ann - x0) // 2 - 22
    cv.r(gx - 6, W - 64, gx + 50, W, base * 1.5)
    cv.r(gx, W - 58, gx + 44, W, (12, 12, 16)); cv.r(gx + 21, W - 58, gx + 23, W, (60, 62, 68))
    for k in range(W - 54, W, 6):
        cv.r(gx + 2, k, gx + 20, k + 1, (30, 32, 38)); cv.r(gx + 24, k, gx + 42, k + 1, (30, 32, 38))
    v.E(cv, gx + 3, W - 56, gx + 41, W - 50, "#ffc070", 0.4)
    sx0 = gx - 22
    plate = C("#2e343c")
    cv.r(sx0 - 2, W - 128, sx0 + 90, W - 84, (18, 18, 22)); cv.r(sx0, W - 126, sx0 + 88, W - 86, plate)     # steel plate, dark frame
    cv.r(sx0, W - 126, sx0 + 88, W - 124, plate * 1.7); cv.r(sx0, W - 88, sx0 + 88, W - 86, plate * 0.5)
    for rx_, ry_ in ((sx0 + 3, W - 123), (sx0 + 83, W - 123), (sx0 + 3, W - 90), (sx0 + 83, W - 90)):          # rivets
        cv.r(rx_, ry_, rx_ + 2, ry_ + 2, plate * 2.0)
    for k in range(6):                                                                                    # weathering streaks
        cv.r(sx0 + 10 + k * 14, W - 124, sx0 + 11 + k * 14, W - 124 + int(rng.integers(10, 36)), C("#1a1c20"), 0.6)
    mk = v.glyph_mask("STEEL", p2.FONT_X)
    v.stamp(cv, mk, sx0 + 15, W - 120, "#1a1a1e", scale=2)                                                    # shadow
    v.stamp(cv, mk, sx0 + 14, W - 121, "#d8d0b8", scale=2, k=0.95)                                            # painted letters
    for yy, xx in zip(*np.nonzero(mk)):                                                                       # flaked paint
        if rng.random() < 0.13:
            cv.r(sx0 + 14 + xx * 2, W - 121 + yy * 2, sx0 + 16 + xx * 2, W - 119 + yy * 2, plate * 1.2)
    mk2 = v.glyph_mask("WORKS", p2.FONT_X)
    v.stamp(cv, mk2, sx0 + 28, W - 104, "#b06a50", scale=1, k=0.9)
    cv.r(sx0 + 12, W - 107, sx0 + 76, W - 106, C("#b06a50") * 0.8)
    dock_light(cv, gx + 22, W - 140, "#ffb860", 62)                                                           # a caged lamp above the plate does the lighting
    doors.append(dict(x=int(gx), y=int(W - 58), w=44, h=57, lit=False, color=[255, 184, 96]))
    # boiler house: a roller door, vents, and two brick stacks standing on it
    cv.r(ann + 10, W - 46, ann + 40, W, (14, 14, 18))
    for k in range(W - 44, W, 4):
        cv.r(ann + 10, k, ann + 40, k + 1, C("#5a6270"))
    chimney(cv, rng, ann + 8, 40, 26)
    chimney(cv, rng, ann + 52, 80, 22)


def mark_painted(cv, fn, *args):
    """Run a painter and make only the pixels it actually changed solid, so empty gaps keep showing the far skyline."""
    before = np.concatenate([cv.alb, cv.emi], axis=2).copy()
    out = fn(*args)
    after = np.concatenate([cv.alb, cv.emi], axis=2)
    cv.occ |= (np.abs(after - before).max(axis=2) > 0.5)
    return out

def tanks(cv, rng, x0, x1, col):
    steel = C(col)
    for tx, wd, hh in ((x0 + 6, 52, 220), (x0 + 66, 44, 180), (x0 + 118, 38, 150)):
        if tx + wd > x1: continue
        top = W - hh
        cv.emi[top:W, tx:tx + wd] = 0
        for xx in range(wd):
            f = np.sin(xx / wd * np.pi)
            lit = 0.55 + 0.9 * (1 - abs(xx / wd - 0.3) * 1.6)
            cv.r(tx + xx, top, tx + xx + 1, W - 4, steel * max(0.35, lit))
        for k in range(8):                                                       # dome
            wk = int(wd / 2 * np.sqrt(max(0, 1 - ((k - 8) / 8.0) ** 2)))
            cv.r(tx + wd // 2 - wk, top - 8 + k, tx + wd // 2 + wk, top - 7 + k, steel * 1.1)
        for by in range(top + 18, W - 8, 40):                                    # seams
            cv.r(tx, by, tx + wd, by + 2, steel * 0.45)
        cv.r(tx + wd - 8, top, tx + wd - 5, W - 4, (30, 32, 38))                  # ladder
        for ry in range(top + 4, W - 6, 6):
            cv.r(tx + wd - 8, ry, tx + wd - 5, ry + 1, (120, 124, 134))
        cv.r(tx + wd // 2 - 1, top - 14, tx + wd // 2 + 1, top - 8, (60, 62, 68))
        v.E(cv, tx + wd // 2 - 1, top - 16, tx + wd // 2 + 2, top - 13, "#ff2020", 2.5)
        cv.light(tx + wd / 2, top - 14, "#ff3030", 40, 0.5)
    cv.r(x0 + 56, W - 150, x0 + 70, W - 146, (80, 84, 92))                       # catwalk between tanks
    cv.r(x0 + 56, W - 158, x0 + 70, W - 156, (50, 52, 58))
    cv.r(x0, W - 6, x1, W, (30, 32, 36))

def container_yard(cv, rng, x0, x1, doors):
    cols = ["#a02a1e", "#1e5aa0", "#c88a1e", "#2a7a4a", "#7a7a82", "#7a2a6a"]
    cv.r(x0, W - 150, x1, W, (14, 12, 18), 0.0)
    for row in range(3):
        xx = x0 + 6 - (row * 7) % 18
        while xx < x1 - 20:
            cw = 56
            col = C(cols[int(rng.integers(0, len(cols)))])
            y1 = W - 8 - row * 28; y0 = y1 - 26
            cv.emi[y0:y1, xx:min(x1, xx + cw)] = 0
            cv.r(xx, y0, min(x1, xx + cw), y1, col * 0.6)
            for rx in range(xx, min(x1, xx + cw), 4):
                cv.r(rx, y0 + 2, rx + 2, y1 - 2, col * 0.85)
            cv.r(xx, y0, min(x1, xx + cw), y0 + 2, col * 1.2); cv.r(xx, y1 - 2, min(x1, xx + cw), y1, col * 0.4)
            cv.r(xx + 3, y0 + 7, xx + 3 + int(rng.integers(10, 22)), y0 + 9, (220, 220, 220), 0.5)    # stencilled line
            xx += cw + 2
    for gap in (x0 + 74, x1 - 70):                                              # floodlight pole
        cv.r(gap, W - 190, gap + 3, W, (34, 36, 42)); cv.r(gap - 7, W - 196, gap + 11, W - 190, (60, 62, 70))
        v.E(cv, gap - 5, W - 190, gap + 9, W - 187, "#e8f0ff", 2.4); cv.light(gap + 2, W - 186, "#a0b8ff", 150, 0.9)
    steel = (96, 100, 110); ft = W - 70
    for yy in range(ft, W):
        for xx in range(x0 + 2, x1 - 2):
            if (xx + yy) % 5 == 0 or (xx - yy) % 5 == 0:
                cv.r(xx, yy, xx + 1, yy + 1, steel, 0.5)
    cv.r(x0 + 2, ft, x1 - 2, ft + 2, steel)
    for post in range(x0 + 2, x1, 40):
        cv.r(post, ft - 3, post + 3, W, (70, 74, 82)); cv.r(post, ft - 3, post + 1, W, (140, 144, 154))
    for xx in range(x0 + 2, x1 - 2, 3):
        cv.r(xx, ft - 6 - (xx // 3 % 2) * 2, xx + 2, ft - 5 - (xx // 3 % 2) * 2, (120, 120, 126))
    # hazard sign on the fence
    sx = x0 + 100
    cv.r(sx, ft + 10, sx + 22, ft + 32, C("#d8b020")); cv.r(sx + 2, ft + 12, sx + 20, ft + 30, (14, 12, 14))
    cv.r(sx + 9, ft + 16, sx + 13, ft + 26, C("#d8b020"))
    doors.append(dict(x=int(x0 + 70), y=int(ft), w=34, h=70, lit=False, color=[160, 190, 255]))

# ---- street props
def oil_drum(cv, x, col):
    c = C(col); y = W + 24
    for k in range(26):
        for xx in range(-7, 8):
            lit = 1.4 if xx < -4 else 0.65 if xx > 4 else 1.0
            cv.p(x + xx, y - k, c * lit * (0.7 if k in (6, 13, 20) else 1.0))
    cv.r(x - 8, y - 27, x + 9, y - 25, c * 1.4); cv.r(x - 8, y - 1, x + 9, y + 1, c * 0.4)
    cv.r(x - 4, y - 18, x + 5, y - 14, (200, 190, 150), 0.7)                      # label
    cv.r(x - 7, y, x + 8, y + 1, (0, 0, 0), 0.35)
    cv.occ[y - 27:y, x - 9:x + 10] = True

def pallets(cv, x, n=3):
    y = W + 24; wood = C("#6a4a2a")
    for k in range(n):
        yy = y - k * 8
        cv.r(x - 18, yy - 8, x + 19, yy - 5, wood * 1.1)
        for px in (x - 18, x - 2, x + 16):
            cv.r(px, yy - 5, px + 4, yy, wood * 0.7)
        cv.r(x - 18, yy - 1, x + 19, yy, wood * 0.5)
    cv.r(x - 14, y - n * 8 - 14, x + 15, y - n * 8 + 0, C("#8a7a58")); cv.r(x - 14, y - n * 8 - 14, x + 15, y - n * 8 - 12, C("#b0a078"))   # wrapped load
    cv.occ[y - n * 8 - 14:y, x - 20:x + 21] = True

def cone(cv, x):
    """A traffic cone: narrow at the tip, wide at the base, on a square foot, with two reflective bands."""
    y = W + 24
    for k in range(18):                                   # k = 0 is the tip
        half = 1 + int(k * 0.30)
        band = (k in (6, 7, 8, 12, 13, 14))
        for xx in range(-half, half + 1):
            lit = 1.25 if xx < -half + 1 else 0.7 if xx > half - 1 else 1.0
            col = (235, 235, 225) if band else (232, 92, 26)
            cv.p(x + xx, y - 20 + k, tuple(min(255, c * lit) for c in col))
    cv.r(x - 8, y - 2, x + 9, y, (232, 92, 26)); cv.r(x - 8, y - 2, x + 9, y - 1, (255, 130, 60))
    cv.r(x - 8, y, x + 9, y + 1, (30, 20, 16))
    cv.occ[y - 20:y + 1, x - 9:x + 10] = True

def cable_spool(cv, x):
    y = W + 24; wood = C("#7a5230")
    for xx in range(-16, 17):
        h = int(np.sqrt(max(0, 1 - (xx / 16.0) ** 2)) * 16)
        cv.r(x + xx, y - 16 - h + 16 - 2 * 0, x + xx + 1, y, wood * (1.2 if xx < -6 else 0.7 if xx > 8 else 1.0)) if False else None
    cv.r(x - 15, y - 34, x + 16, y, wood * 0.9); cv.r(x - 15, y - 34, x - 12, y, wood * 1.3); cv.r(x + 13, y - 34, x + 16, y, wood * 0.6)
    cv.r(x - 12, y - 28, x + 13, y - 6, C("#202228"))
    for k in range(y - 28, y - 6, 3):
        cv.r(x - 12, k, x + 13, k + 1, C("#3a3e48"))
    cv.occ[y - 34:y, x - 16:x + 17] = True

def steam_vent(cv, rng, x):
    cv.r(x - 12, W + 22, x + 13, W + 25, (24, 24, 28))
    for gx_ in range(x - 10, x + 11, 4):
        cv.r(gx_, W + 22, gx_ + 1, W + 25, (60, 60, 66))

def bollard(cv, x):
    """A steel bollard standing on the kerb edge."""
    y = m.CURB_TOP - 3
    cv.r(x - 3, y - 22, x + 4, y, (30, 32, 36)); cv.r(x - 3, y - 22, x - 2, y, (62, 66, 74))
    for k in range(y - 20, y - 8, 6):
        cv.r(x - 3, k, x + 4, k + 3, C("#d8b020"))
    cv.r(x - 4, y - 24, x + 5, y - 22, (46, 48, 54))
    cv.r(x - 5, y, x + 6, y + 1, (0, 0, 0), 0.35)
    cv.occ[y - 24:y + 1, x - 5:x + 6] = True

def industrial_lamp(cv, x, P, cfg, k):
    """A steel street light with a swan-neck arm and a cobra-head lamp. They alternate which way the arm reaches."""
    iron = C("#1c1e24"); hi = C("#4a505c")
    base_y = cfg.get("lamp_base", m.CURB_TOP - 6)
    dirn = 1 if k % 2 == 0 else -1
    top = 252
    cv.r(x - 6, base_y - 8, x + 7, base_y, iron * 1.2); cv.r(x - 6, base_y - 8, x + 7, base_y - 7, hi)        # plinth
    for bx in (x - 5, x + 5):
        cv.p(bx, base_y - 4, hi)
    cv.r(x - 4, base_y - 22, x + 5, base_y - 8, iron * 1.1)                                                    # swollen base
    cv.r(x - 2, top, x + 3, base_y - 22, iron); cv.r(x - 2, top, x - 1, base_y - 22, hi); cv.r(x + 2, top, x + 3, base_y - 22, iron * 0.6)
    for cy_ in (top + 70, top + 130):                                                                          # collars
        cv.r(x - 3, cy_, x + 4, cy_ + 3, iron * 1.4)
    cv.r(x - 3, top + 40, x + 4, top + 52, C("#d8b020") * 0.8)                                                 # hazard band
    cv.r(x - 3, top + 44, x + 4, top + 46, (12, 12, 14))
    for q in range(10):                                                                                        # swan neck curving over
        cv.r(x + dirn * (q // 2) - 2 + (1 if dirn < 0 else 0), top - q, x + dirn * (q // 2) + 3, top - q + 1, iron)
    ax = x + dirn * 5
    ex = x + dirn * 24
    cv.r(min(ax, ex), top - 10, max(ax, ex) + 1, top - 7, iron); cv.r(min(ax, ex), top - 10, max(ax, ex) + 1, top - 9, hi)
    # cobra head
    hx0, hx1 = (ex - 6, ex + 8) if dirn > 0 else (ex - 8, ex + 6)
    cv.r(hx0, top - 8, hx1, top - 3, iron * 1.3); cv.r(hx0, top - 8, hx1, top - 7, hi)
    cv.r(hx0 + 1, top - 3, hx1 - 1, top - 1, iron)
    lamp = P["lamp"]
    cv.r(hx0 + 2, top - 3, hx1 - 2, top - 1, lamp * 2.0, layer="emi")
    lx = (hx0 + hx1) // 2
    cv.occ[top - 12:base_y, min(x - 6, hx0):max(x + 7, hx1 + 1)] = True
    cv.light(lx, top, lamp, 230, 1.5)
    cv.light(lx, m.CURB_TOP - 10, lamp, 80, 0.9)
    cv.cones.append((lx, top + 6, m.H, 0.55, lamp, 0.35))

def industrial_block(cv, rng, P, lamps):
    doors = []
    crane(cv, rng, 950, W - 40, 80)
    plan = [("warehouse", 230, W - 170, "#3a4452"),
            ("factory", 238, W - 290, "#6a3a34"),
            ("tanks", 168, 0, "#3e4650"),
            ("yard", 206, 0, ""),
            ("warehouse", 236, W - 150, "#3a2e44")]
    x, i = 0, 0
    lots = []
    for kind, wd, top, col in plan:
        x1 = x + wd
        if kind == "warehouse":
            warehouse(cv, rng, P, x, x1, top, col, i, doors)
        elif kind == "factory":
            factory(cv, rng, P, x, x1, top, col, doors)
        elif kind == "tanks":
            mark_painted(cv, tanks, cv, rng, x, x1, col)
        else:
            mark_painted(cv, container_yard, cv, rng, x, x1, doors)
        lots.append((x, x1, kind)); x = x1; i += 1
    cv.doors = doors
    cv.office_door = 0
    return lots


def compose_wet(cv, cfg, P):
    """m.compose, with the long light streaks on the road limited to real light sources near the street."""
    src_code = inspect.getsource(m.compose)
    a_ = src_code.index("    # long vertical light streaks")
    b_ = src_code.index("    return img")
    streak = """    # long vertical light streaks on wet asphalt, only under lamps and lit signs close to the street
    bright = np.clip(src.max(axis=2) - 215, 0, None) / 40
    bright[:ROAD_TOP - 300] = 0                                   # nothing high up (beacons, crane, stacks) reflects as a long bar
    redish = (src[..., 0] > 1.6 * src[..., 1]) & (src[..., 0] > 1.6 * src[..., 2])
    bright[redish] = 0
    cols = bright[:ROAD_TOP].sum(axis=0)
    for x in np.nonzero(cols > 8)[0]:
        ys = np.nonzero(bright[:ROAD_TOP, x] > 0.3)[0]
        if len(ys) == 0:
            continue
        colr = src[ys, x].mean(axis=0)
        k = np.arange(ROAD_TOP, H)
        a = 0.07 * np.clip(1 - (k - ROAD_TOP) / 55.0, 0, 1) * min(1.0, cols[x] / 14)
        img[ROAD_TOP:, x] += colr * (a * cv.wet[ROAD_TOP:, x])[:, None]
"""
    code = src_code[:a_] + streak + src_code[b_:]
    ns = dict(m.__dict__)
    exec(textwrap.dedent(code), ns)
    return ns["compose"](cv, cfg, P)

def render(seed):
    src = inspect.getsource(g.render_near)
    a = src.index("    styles = list(v.STYLES)")
    b = src.index("    m.paint_street(cv, cfg, P)\n")
    src = src[:a] + "    lots_i = industrial_block(cv, rng, P, lamps)\n    alley_meta = None\n    signs = []\n" + src[b:]
    src = src.replace("    v.bus_stop_back(cv, v.BUS_STOP_X)\n", "")
    src = src.replace("    v.bus_stop_front(cv, v.BUS_STOP_X)\n", "")
    c0 = src.index("    for k, px in enumerate(range(120")
    c1 = src.index("    # lamp posts and kerb props are drawn again")
    src = src[:c0] + "    props_i(cv, rng)\n" + src[c1:]
    src = src.replace("lamps = list(range(60, WORLD_W, 175))", "lamps = [22, 212, 462, 630, 846, 1072]")
    src = src.replace("    for lx in lamps:\n        m.street_lamp(cv, lx, P, cfg)", "    for lk, lx in enumerate(lamps):\n        industrial_lamp(cv, lx, P, cfg, lk)")
    src = src.replace("manholes = [190, 520, 880]", "manholes = [130, 640, 1000]")
    src = src.replace("cfg = dict(THEME,", "cfg = dict(THEME, lit=0.2,")
    src = src.replace("bld_cols = [", "bld_cols = [")
    ns = dict(g.__dict__)
    ns.update(industrial_block=industrial_block, props_i=props_i, industrial_lamp=industrial_lamp)
    src = src.replace('img = m.compose(cv, cfg, P)', 'img = compose_wet(cv, cfg, P)')
    ns['compose_wet'] = compose_wet
    exec(textwrap.dedent(src), ns)
    return ns["render_near"](seed)

PLAN = [("drum", 56, "#2a5a8a", 9), ("drum", 76, "#8a2a22", 9), ("drum", 96, "#2a2e34", 9), ("pallet", 152, 3, 20),
        ("vent", 272, None, 13), ("spool", 332, None, 16), ("cone", 402, None, 8), ("cone", 426, None, 8),
        ("bollard", 504, None, 4), ("bollard", 546, None, 4), ("bollard", 588, None, 4),
        ("drum", 586, "#2a2e34", 9), ("drum", 606, "#8a2a22", 9), ("pallet", 702, 2, 20), ("vent", 782, None, 13),
        ("trash", 812, None, 13), ("cone", 892, None, 8), ("drum", 932, "#2a5a8a", 9), ("drum", 952, "#2a5a8a", 9),
        ("pallet", 1010, 3, 20), ("cone", 1042, None, 8)]

def check_plan():
    boxes = [(x - 7, x + 7, "lamp") for x in LAMPS] + [(x - hw, x + hw, k) for (k, x, _, hw) in PLAN]
    boxes = [b for b in boxes if b[2] != "bollard"] + [b for b in boxes if b[2] == "bollard"]   # bollards stand on the kerb, a different depth from the wall props
    bad = [(a[2], b[2]) for i, a in enumerate(boxes) for b in boxes[i + 1:] if a[0] < b[1] + 2 and b[0] < a[1] + 2 and not (a[2] == 'bollard' and b[2] not in ('lamp', 'bollard')) and not (b[2] == 'bollard' and a[2] not in ('lamp', 'bollard'))]
    return bad

def props_i(cv, rng):
    for kind, x, arg, hw in PLAN:
        if kind == "drum": oil_drum(cv, x, arg)
        elif kind == "pallet": pallets(cv, x, arg)
        elif kind == "vent": steam_vent(cv, rng, x)
        elif kind == "spool": cable_spool(cv, x)
        elif kind == "cone": cone(cv, x)
        elif kind == "bollard": bollard(cv, x)
        elif kind == "trash": v.trash_can(cv, x)

if __name__ == "__main__":
    seed, out = int(sys.argv[1]), sys.argv[2]
    print("overlaps:", check_plan())
    near, front, meta = render(seed)
    far = g.render_far(seed + 3)
    far = np.array(Image.fromarray(far).resize((g.WORLD_W, g.H), Image.NEAREST))
    bg = Image.fromarray(far).convert("RGBA")
    bg.alpha_composite(Image.fromarray(near, "RGBA")); bg.alpha_composite(Image.fromarray(front, "RGBA"))
    bg.convert("RGB").resize((2160, 1200), Image.NEAREST).save(out); print("ok")
