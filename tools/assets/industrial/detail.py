import sys, inspect, textwrap
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import projects2 as p2
g, v, m, C = p2.g, p2.v, p2.m, p2.C
W = m.WALK_TOP

# ------------------------------------------------------------------ small things that make a street feel lived in
def pot_plant(cv, rng, x, kind, h=30):
    """Terracotta pot with a plant. x is the pot's centre; it stands on the sidewalk by the wall."""
    y = W + 22                                           # feet on the walkway
    terra = C("#8a4428")
    pw_, ph = 9 + h // 8, 9 + h // 7
    for k in range(ph):
        half = pw_ - (k * 2) // 5 if False else pw_ - int(k * 0.22)
        for xx in range(-half, half + 1):
            lit = 1.35 if xx < -half + 2 else 0.7 if xx > half - 3 else 1.0
            cv.p(x + xx, y - ph + k, terra * lit)
    cv.r(x - pw_ - 1, y - ph - 2, x + pw_ + 2, y - ph + 1, terra * 1.25)                 # rim
    cv.r(x - pw_ - 1, y - ph + 1, x + pw_ + 2, y - ph + 2, terra * 0.5)
    top = y - ph - 2
    greens = [C("#1f5a40"), C("#2f7a58"), C("#4aa078"), C("#9ad8c0")]
    def leaf(lx, ly, rr):
        for yy in range(-rr, rr + 1):
            for xx in range(-rr, rr + 1):
                if xx * xx + yy * yy <= rr * rr + 1:
                    t = (xx + rr) / (2 * rr + 1) * 0.5 + (yy + rr) / (2 * rr + 1) * 0.5
                    cv.p(lx + xx, ly + yy, greens[0] if t > 0.66 else greens[1] if t > 0.3 else greens[2])
    if kind == "bush":
        for _ in range(h // 2):
            leaf(x + int(rng.integers(-pw_, pw_ + 1)), top - int(rng.integers(0, h - 6)), int(rng.integers(2, 5)))
        for _ in range(5):
            cv.p(x + int(rng.integers(-pw_, pw_)), top - int(rng.integers(2, h - 8)), greens[3])
    elif kind == "tall":                                 # snake plant, blades pointing up
        for k in range(7):
            bx = x - 8 + k * 3
            bh = h - 4 - abs(k - 3) * 3 + int(rng.integers(-2, 3))
            for t in range(bh):
                cv.r(bx + (t * (k - 3)) // 14, top - t, bx + 2 + (t * (k - 3)) // 14, top - t + 1, greens[1 if t % 7 else 0])
                cv.p(bx + (t * (k - 3)) // 14, top - t, greens[2])
    elif kind == "flower":
        for _ in range(h // 3):
            leaf(x + int(rng.integers(-pw_, pw_ + 1)), top - int(rng.integers(0, h - 12)), 3)
        for _ in range(7):
            fx, fy = x + int(rng.integers(-pw_ - 1, pw_ + 2)), top - int(rng.integers(6, h - 4))
            col = C(["#ff3fa0", "#ffe05a", "#ff7a3a"][int(rng.integers(0, 3))])
            cv.r(fx, fy, fx + 3, fy + 3, col); cv.r(fx, fy, fx + 3, fy + 3, col * 0.35, layer="emi")
    elif kind == "palm":                                 # arching fronds
        for k in range(8):
            ang = -2.8 + k * 0.34
            for t in range(h - 4):
                px_ = x + int(np.cos(ang) * t * 0.55); py_ = top - int(t * 0.9) + int(np.sin(ang + 1.6) ** 2 * t * 0.35) - 2
                cv.r(px_, py_, px_ + 2, py_ + 1, greens[1 if t < h * 0.6 else 0])
    cv.r(x - pw_, y - 1, x + pw_ + 1, y, (0, 0, 0), 0.4)
    cv.occ[top - h:y, x - pw_ - 8:x + pw_ + 9] = True

def cafe_set(cv, rng, x, glow="#ffb060"):
    """A small round table with two chairs and a candle."""
    y = W + 24
    wood = C("#5a3a22"); iron = (34, 34, 40)
    for cx_, face in ((x - 22, 1), (x + 22, -1)):
        cv.r(cx_ - 7, y - 20, cx_ + 7, y - 17, wood)                                        # seat
        cv.r(cx_ - 6, y - 17, cx_ - 4, y, iron); cv.r(cx_ + 4, y - 17, cx_ + 6, y, iron)
        back = cx_ - 7 if face == 1 else cx_ + 5
        cv.r(back, y - 40, back + 2, y - 19, wood * 0.8)
        for ry in range(y - 38, y - 24, 5):
            cv.r(back - (0 if face == 1 else 4), ry, back + 2 + (4 if face == 1 else 0), ry + 1, wood * 0.9)
    cv.r(x - 13, y - 29, x + 14, y - 26, wood * 1.4); cv.r(x - 13, y - 26, x + 14, y - 25, wood * 0.5)   # top
    cv.r(x - 1, y - 25, x + 2, y - 2, iron); cv.r(x - 8, y - 2, x + 9, y, iron)
    cv.r(x - 1, y - 34, x + 2, y - 29, C("#d8c8a0"))                                         # candle in a jar
    v.E(cv, x, y - 36, x + 1, y - 34, glow, 3.0)
    cv.light(x, y - 32, glow, 34, 0.7)
    cv.r(x - 20, y, x + 20, y + 1, (0, 0, 0), 0.35)
    cv.occ[y - 40:y, x - 30:x + 31] = True

def bench(cv, x):
    y = W + 24; wood = C("#4a3020"); iron = (30, 30, 36)
    for k in range(3):
        cv.r(x - 26, y - 22 - k * 5, x + 27, y - 19 - k * 5, wood * (1.1 - k * 0.1))         # back slats
    cv.r(x - 26, y - 14, x + 27, y - 11, wood * 1.2)
    for lx in (x - 24, x + 22):
        cv.r(lx, y - 36, lx + 3, y, iron); cv.r(lx - 2, y - 14, lx + 6, y - 11, iron)
    cv.r(x - 28, y, x + 29, y + 1, (0, 0, 0), 0.35)
    cv.occ[y - 36:y, x - 28:x + 30] = True

def wall_lamp(cv, x, y, col="#ffb868", pool=True):
    """A bracket lamp on the wall that throws a cone down the brick and a pool onto the sidewalk."""
    iron = (24, 24, 28)
    cv.r(x - 1, y, x + 2, y + 3, iron); cv.r(x - 6, y + 3, x + 7, y + 5, iron)
    cv.r(x - 5, y + 5, x + 6, y + 10, iron); cv.r(x - 4, y + 6, x + 5, y + 9, C(col) * 1.6, layer="emi")
    cv.r(x - 3, y + 10, x + 4, y + 11, iron)
    L = C(col)
    for dy in range(11, 70):                                 # light fanning out down the wall
        half = 6 + int(dy * 0.55); a = max(0.0, 0.75 * (1 - dy / 70) ** 1.3)
        for xx in range(-half, half + 1):
            fall = 1 - (abs(xx) / half) ** 2
            cv.emi[y + dy, x + xx, :3] += L * a * fall * 0.55 if 0 <= x + xx < cv.emi.shape[1] else 0
    cv.light(x, y + 8, col, 70, 0.8)
    if pool:
        cv.light(x, W + 14, col, 64, 0.8)

def lanterns(cv, rng, xa, xb, ya, sag=16):
    """A string of paper lanterns swagged between two points."""
    n = max(3, (xb - xa) // 15)
    for k in range(xb - xa):
        yy = ya + int(sag * 4 * (k / (xb - xa)) * (1 - k / (xb - xa)))
        cv.p(xa + k, yy, (30, 28, 32))
    for i in range(1, n):
        f = i / n; lx = xa + int((xb - xa) * f); ly = ya + int(sag * 4 * f * (1 - f)) + 2
        col = ["#ff2a3a", "#ff8a2a", "#ff3fa0"][i % 3]
        for yy in range(-5, 6):
            for xx in range(-4, 5):
                if (xx / 4.2) ** 2 + (yy / 5.4) ** 2 <= 1:
                    k_ = 1.3 - (xx + 4) / 9.0 * 0.6
                    cv.p(lx + xx, ly + 4 + yy, C(col) * 0.7 * k_); cv.p(lx + xx, ly + 4 + yy, C(col) * k_ * 0.9, layer="emi")
        cv.r(lx - 2, ly - 1, lx + 3, ly + 0, (30, 26, 20)); cv.r(lx - 2, ly + 9, lx + 3, ly + 10, (30, 26, 20))
        cv.light(lx, ly + 4, col, 34, 0.55)

def ivy(cv, rng, x0, x1, ytop, drop=36):
    """Vines hanging off the belt course, the way they do in the reference."""
    for xx in range(x0, x1, 2):
        if rng.random() < 0.4:
            d = int(rng.integers(6, drop))
            for t in range(d):
                cv.p(xx + int(np.sin(t * 0.5 + xx) * 1.2), ytop + t, C("#1f5a40") * (0.7 + 0.4 * rng.random()))
            for t in range(2, d, 4):
                lx = xx + int(np.sin(t * 0.5 + xx) * 1.2)
                cv.r(lx - 1, ytop + t, lx + 3, ytop + t + 2, C("#2a6a48") * (0.7 + 0.3 * rng.random()))
                pass

def poster(cv, rng, x, y, w=14, h=20):
    col = C(["#e8d8a8", "#f0f0e8", "#ffb0c8", "#a8d8f0"][int(rng.integers(0, 4))])
    cv.r(x, y, x + w, y + h, col * 0.8); cv.r(x, y, x + w, y + 1, col)
    for k in range(4, h - 3, 3):
        cv.r(x + 2, y + k, x + w - 2 - int(rng.integers(0, 6)), y + k + 1, (30, 28, 30))
    cv.r(x + 2, y + 2, x + w - 2, y + 6, C(["#c02838", "#2a5a9a", "#2a2a2a"][int(rng.integers(0, 3))]))
    cv.p(x + w - 1, y, col * 0.5)

def ac_unit(cv, x, y):
    cv.r(x, y, x + 22, y + 14, (60, 64, 70)); cv.r(x, y, x + 22, y + 2, (96, 100, 108)); cv.r(x, y + 12, x + 22, y + 14, (30, 32, 36))
    for k in range(3, 20, 3):
        cv.r(x + k, y + 3, x + k + 1, y + 11, (28, 30, 34))
    cv.r(x + 3, y + 14, x + 5, y + 20, (40, 44, 50), 0.7)

def awning_cafe(cv, x0, x1, y, col):
    c = C(col)
    for k in range(9):
        for xx in range(x0 - k // 3, x1 + k // 3):
            cv.p(xx, y + k, c * (0.55 + 0.45 * (((xx - x0) // 6) % 2)) * (1.05 - k * 0.05))
    for xx in range(x0 - 3, x1 + 3, 6):
        cv.r(xx, y + 9, xx + 4, y + 11, c * 0.5)
    cv.r(x0 - 3, y + 11, x1 + 3, y + 14, (0, 0, 0), 0.4)

def decor(cv, rng, P, lots, lamps):
    doors = [d for d in cv.doors if 0 <= d["x"] < g.WORLD_W]
    for i, d in enumerate(doors):
        cx = d["x"] + d["w"] // 2
        wall_lamp(cv, cx + (d["w"] // 2 + 14 if i % 2 else -(d["w"] // 2 + 14)), d["y"] - 22, "#ffc070" if i % 3 else "#ff9ad0")
        for side in (-1, 1):
            if rng.random() < 0.75:
                px_ = cx + side * (d["w"] // 2 + 8 + int(rng.integers(0, 10)))
                pot_plant(cv, rng, px_, ["bush", "tall", "flower", "palm"][int(rng.integers(0, 4))], int(rng.integers(32, 52)))
    for (x0, x1, gf_top, base, top, fh, cfg_b, shop) in lots:
        if rng.random() < 0.6:
            ivy(cv, rng, x0 + 6, x1 - 6, gf_top - 52, drop=34)
        if rng.random() < 0.7:
            ac_unit(cv, x0 + 10 + int(rng.integers(0, max(1, x1 - x0 - 46))), gf_top - 34 - int(rng.integers(0, 80)))
        if rng.random() < 0.6:
            poster(cv, rng, x1 - 20, gf_top + 60 + int(rng.integers(0, 10)))
    for a_, b_ in zip(lamps[:-1], lamps[1:]):
        if rng.random() < 0.8 and b_ - a_ < 260:
            lanterns(cv, rng, a_ + 4, b_ - 4, 292 + int(rng.integers(0, 20)), sag=int(rng.integers(12, 22)))

def render(seed, cafe_xs, bench_xs):
    src = inspect.getsource(g.render_near)
    # keep the game's own street (buildings, shops, alley, bus stop), add a detail pass after the street is painted
    src = src.replace("    m.paint_street(cv, cfg, P)\n", "    m.paint_street(cv, cfg, P)\n    decor(cv, rng, P, lots, lamps)\n")
    a = src.index("    for k, px in enumerate(range(120")
    b = src.index("    v.bus_stop_front")
    src = src[:a] + """    for kind, px in PROPS:
        (v.hydrant if kind == 'hydrant' else v.trash_can if kind == 'trash' else (lambda c, x: cafe_set(c, rng, x)) if kind == 'cafe' else (lambda c, x: bench(c, x)))(cv, px)
""" + src[b:]
    ns = dict(g.__dict__)
    ns.update(decor=decor, cafe_set=cafe_set, bench=bench,
              PROPS=[("trash", 30), ("hydrant", 118)] + [("cafe", x) for x in cafe_xs] + [("bench", x) for x in bench_xs] + [("trash", 640), ("hydrant", 1030)])
    exec(textwrap.dedent(src), ns)
    return ns["render_near"](seed)

if __name__ == "__main__":
    seed, out = int(sys.argv[1]), sys.argv[2]
    near, front, meta = render(seed, [260, 520], [1000])
    far = g.render_far(seed + 3)
    far = np.array(Image.fromarray(far).resize((g.WORLD_W, g.H), Image.NEAREST))
    bg = Image.fromarray(far).convert("RGBA")
    bg.alpha_composite(Image.fromarray(near, "RGBA")); bg.alpha_composite(Image.fromarray(front, "RGBA"))
    car, gap_below, _ = g.car_sprite(7)
    print("car", car.shape, gap_below)
    cim = Image.fromarray(car, "RGBA")
    for cx_ in (430,):
        bg.alpha_composite(cim, (cx_, g.H - gap_below - car.shape[0]))
    bg.convert("RGB").resize((2160, 1200), Image.NEAREST).save(out); print(meta["lamps"], meta["bus_stop"])
