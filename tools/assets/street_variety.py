"""More kinds of buildings, rooftops, windows and shops for the street.

Each building gets a style (tenement, art deco, loft, brownstone, sixties block) with its own
window shape and roofline, every lit window shows a different room, and every shop is a
different kind of business. Used by make_game_assets.py.
"""
import math

import numpy as np

import make_phone_concepts as m

C = m.C
INK = (8, 8, 10)

STYLES = ["tenement", "deco", "loft", "brownstone", "sixties"]
SHOPS = ["diner", "pawn", "laundromat", "bar", "noodle", "deli", "shuttered", "barber", "records"]

ROOM_COLS = ["#ffbe78", "#ff9ad0", "#ffd890", "#9ad8ff", "#ffb090", "#c8ff9a", "#ff8070", "#e0c0ff"]


def solid(cv, x0, y0, x1, y1, col, a=1.0):
    """A rectangle that also counts as building (blocks the sky)."""
    cv.r(x0, y0, x1, y1, col, a)
    x0, x1 = max(0, int(round(x0))), min(m.W, int(round(x1)))
    y0, y1 = max(0, int(round(y0))), min(m.H, int(round(y1)))
    if x1 > x0 and y1 > y0:
        cv.occ[y0:y1, x0:x1] = True


def E(cv, x0, y0, x1, y1, col, k=1.0):
    cv.r(x0, y0, x1, y1, C(col) * k, layer="emi")


# ------------------------------------------------------------------ people, as backlit figures
# Each pose is a list of soft shapes in body units: x across (+ is the way they face), y up from the
# feet, 1.0 = their height. They are rendered at 4x and averaged down, so a 25 px figure still has a
# real head, shoulders and arms instead of a block of doubled pixels.
def _pose(kind):
    S = []                                     # ("e", cx, cy, rx, ry) or ("c", [(x, y), ...], r)
    def stand_body(coat=0.45, arms=True):
        S.append(("e", 0.0, 0.925, 0.060, 0.072))                   # head
        S.append(("c", [(0, 0.86), (0, 0.83)], 0.030))              # neck
        S.append(("c", [(-0.105, 0.79), (0.105, 0.79)], 0.040))      # shoulders
        S.append(("c", [(0, 0.76), (0, 0.58)], 0.105))              # chest
        S.append(("c", [(0, 0.58), (0, coat)], 0.095))              # coat / hips
        S.append(("c", [(-0.045, 0.47), (-0.05, 0.03)], 0.042))     # legs
        S.append(("c", [(0.045, 0.47), (0.05, 0.03)], 0.042))
        if arms:
            S.append(("c", [(-0.14, 0.78), (-0.165, 0.62), (-0.16, 0.47)], 0.034))
            S.append(("c", [(0.14, 0.78), (0.165, 0.62), (0.16, 0.47)], 0.034))
    if kind == "stand":
        stand_body()
    elif kind == "hat":
        stand_body(coat=0.30)
        S.append(("c", [(0, 0.56), (0, 0.30)], 0.11))               # long coat
        S.append(("e", 0.0, 0.962, 0.125, 0.016))                    # brim
        S.append(("e", 0.0, 0.99, 0.068, 0.038))                     # crown
    elif kind == "lean":                       # one arm up on the frame, the other hand at the mouth
        stand_body(arms=False)
        S.append(("c", [(0.14, 0.78), (0.21, 0.88), (0.24, 1.0)], 0.032))
        S.append(("c", [(-0.14, 0.78), (-0.15, 0.66), (0.02, 0.87)], 0.032))
    elif kind in ("back", "back_hat"):         # seated, seen from behind: head and shoulders over a chair
        if kind == "back_hat":
            S.append(("e", 0.0, 0.705, 0.12, 0.015))
            S.append(("e", 0.0, 0.73, 0.066, 0.034))
        S.append(("e", 0.0, 0.66, 0.064, 0.074))
        S.append(("c", [(-0.12, 0.565), (0.12, 0.565)], 0.048))
        S.append(("c", [(0, 0.55), (0, 0.30)], 0.12))
        S.append(("c", [(-0.15, 0.55), (-0.17, 0.40)], 0.038))
        S.append(("c", [(0.15, 0.55), (0.17, 0.40)], 0.038))
    elif kind == "sit":                        # side-on at a table, facing +x
        S.append(("e", 0.03, 0.665, 0.058, 0.070))
        S.append(("c", [(0, 0.58), (-0.03, 0.30)], 0.085))           # back
        S.append(("c", [(-0.02, 0.28), (0.20, 0.28)], 0.055))        # thigh
        S.append(("c", [(0.21, 0.27), (0.22, 0.02)], 0.040))         # shin
        S.append(("c", [(0.0, 0.55), (0.10, 0.43), (0.25, 0.44)], 0.032))  # forearm on the table
        S.append(("c", [(0.24, 0.425), (0.55, 0.425)], 0.014))       # table top
        S.append(("c", [(0.46, 0.42), (0.46, 0.0)], 0.016))          # table leg
        S.append(("c", [(-0.10, 0.50), (-0.10, 0.0)], 0.014))        # chair back leg
    return S


POSE_W = {"back_hat": 0.42, "stand": 0.40, "hat": 0.30, "lean": 0.62, "back": 0.42, "sit": 0.80}


def _seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = np.clip(((px - ax) * dx + (py - ay) * dy) / max(1e-9, dx * dx + dy * dy), 0, 1)
    return np.hypot(px - ax - t * dx, py - ay - t * dy)


SHOW_PEOPLE = False       # people behind the glass are switched off for now; flip to bring them back


def person(cv, cx, foot_y, kind="stand", height=26, clip=None, face=1, tint=None, rim=None):
    """A backlit figure, feet on foot_y, centred on cx, `height` pixels tall, cut to clip (x0, y0, x1, y1).
    tint is the figure's colour (dark, a little of the room in it); rim lights its edge.
    Returns where the mouth is, for a cigarette."""
    if not SHOW_PEOPLE:
        return None
    SS = 4
    hgt = float(height)
    half = 0.65 * hgt
    x0, x1 = int(math.floor(cx - half)), int(math.ceil(cx + half))
    y0, y1 = int(math.floor(foot_y - 1.05 * hgt)), int(math.ceil(foot_y + 1))
    if clip:
        x0, y0 = max(x0, int(clip[0])), max(y0, int(clip[1]))
        x1, y1 = min(x1, int(clip[2])), min(y1, int(clip[3]))
    x0, y0 = max(x0, 0), max(y0, 0)
    x1, y1 = min(x1, cv.emi.shape[1]), min(y1, cv.emi.shape[0])
    if x1 <= x0 or y1 <= y0:
        return None
    xs = (np.arange((x1 - x0) * SS) + 0.5) / SS + x0
    ys = (np.arange((y1 - y0) * SS) + 0.5) / SS + y0
    X, Y = np.meshgrid(xs, ys)
    U = (X - cx) / hgt * face                     # body units
    V = (foot_y - Y) / hgt
    inside = np.zeros_like(U, bool)
    for s in _pose(kind):
        if s[0] == "e":
            _, ex, ey, rx, ry = s
            inside |= ((U - ex) / rx) ** 2 + ((V - ey) / ry) ** 2 <= 1
        else:
            _, pts, r = s
            for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
                inside |= _seg_dist(U, V, ax, ay, bx, by) <= r
    a = inside.reshape(y1 - y0, SS, x1 - x0, SS).mean(axis=(1, 3))[..., None]
    if not a.any():
        return None
    body = np.array(tint if tint is not None else (10, 9, 12), float)
    reg = cv.emi[y0:y1, x0:x1]
    if rim is not None:                              # the room light catching the edge of the figure
        edge = a * (1 - a) * 4
        reg += np.array(rim, float) * 0.35 * edge
    cv.emi[y0:y1, x0:x1] = reg * (1 - a) + body * a
    cv.alb[y0:y1, x0:x1] *= (1 - a)
    mx = cx + face * 0.04 * hgt
    return int(round(mx)), int(round(foot_y - 0.89 * hgt))


def pw(kind, height):
    return POSE_W[kind] * height


def shade_of(wc, k=0.10):
    """Figure colour: nearly black, with a little of the room light in it."""
    return np.array(wc, float) * k + 6


# ------------------------------------------------------------------ what's inside a lit window
def room(cv, rng, gx0, gy0, gx1, gy1, wc):
    """Paints a room seen through the glass: back wall, floor, and something going on."""
    w, h = gx1 - gx0, gy1 - gy0
    g = np.linspace(1.0, 0.7, h)[:, None, None]
    cv.emi[gy0:gy1, gx0:gx1] = wc * g * (0.7 + 0.25 * rng.random())
    cv.alb[gy0:gy1, gx0:gx1] = 0
    floor = gy1 - max(2, h // 5)
    E(cv, gx0, floor, gx1, gy1, wc, 0.35)                       # floor, darker
    kind = rng.choice(["picture", "lamp", "sit", "two", "tv", "shelf", "kitchen", "laundry", "stand", "empty"],
                      p=[0.1, 0.12, 0.12, 0.08, 0.12, 0.1, 0.08, 0.06, 0.1, 0.12])
    cx = gx0 + w // 2
    ph = max(18, int(round(h * 1.15)))                          # a grown-up, for this window
    tint, rim = shade_of(wc), np.array(wc, float)
    clip = (gx0, gy0, gx1, gy1)
    if kind == "picture":
        px = gx0 + rng.integers(1, max(2, w - 7))
        E(cv, px, gy0 + 4, px + 6, gy0 + 9, wc, 0.4)
        E(cv, px + 1, gy0 + 5, px + 5, gy0 + 8, rng.choice(ROOM_COLS), 0.5)
    elif kind == "lamp":                                         # bare bulb on a cord
        lx = gx0 + rng.integers(2, max(3, w - 3))
        E(cv, lx, gy0, lx + 1, gy0 + h // 3, INK)
        E(cv, lx - 1, gy0 + h // 3, lx + 2, gy0 + h // 3 + 2, "#fff0c0", 1.6)
    elif kind == "sit":                                          # someone at a table
        fy = gy1 + int(h * 0.2)
        if w >= pw("sit", ph) * 0.8:
            face = 1 if rng.random() < 0.5 else -1
            sx = gx0 + w * rng.uniform(0.3, 0.45) if face > 0 else gx1 - w * rng.uniform(0.3, 0.45)
            person(cv, sx, fy, "sit", ph, clip, face, tint, rim)
            tx = sx + face * 0.42 * ph                                 # a cup on the table
            ty = fy - 0.425 * ph
            if SHOW_PEOPLE:
                E(cv, int(tx) - 1, int(ty) - 3, int(tx) + 2, int(ty) - 1, "#ffe8c0", 0.9)
        else:
            person(cv, cx, gy1 + int(h * 0.25), "back", ph, clip, 1, tint, rim)
    elif kind == "two":                                          # two people talking
        fy = gy1 + int(h * 0.45)
        person(cv, gx0 + w * 0.22, fy, "stand", ph, clip, 1, tint, rim)
        person(cv, gx1 - w * 0.22, fy, "hat", int(ph * 1.04), clip, -1, tint, rim)
    elif kind == "tv":                                           # blue flicker from a set in the corner
        cv.emi[gy0:gy1, gx0:gx1] *= 0.35
        tx = gx0 + 1 if rng.random() < 0.5 else gx1 - 6
        E(cv, tx, floor - 5, tx + 5, floor, "#a0c8ff", 1.6)
        for y in range(gy0, gy1):
            cv.emi[y, gx0:gx1] += C("#4070c0") * 0.25 * (1 - abs(y - floor) / h)
        E(cv, gx0 + 1, floor - 4, gx1 - 1, floor, INK)                # couch back
        person(cv, cx, gy1 + int(h * 0.3), "back", ph, clip, 1, (6, 8, 14), C("#80a8ff"))
    elif kind == "shelf":
        for y in range(gy0 + 3, floor - 1, 5):
            E(cv, gx0, y, gx1, y + 1, wc, 0.3)
            for x in range(gx0 + 1, gx1 - 1, 2):
                if rng.random() < 0.6:
                    E(cv, x, y - rng.integers(2, 4), x + 1, y, rng.choice(ROOM_COLS), 0.45)
    elif kind == "kitchen":
        E(cv, gx0, gy0 + 2, gx1, gy0 + 6, wc, 0.35)                   # cupboards
        for x in range(gx0 + 2, gx1, 5):
            E(cv, x, gy0 + 2, x + 1, gy0 + 6, wc, 0.2)
        E(cv, gx0, floor - 6, gx1, floor, wc, 0.4)                    # counter
        E(cv, cx - 2, gy0 + 7, cx + 2, gy0 + 9, INK)                  # hanging pot
    elif kind == "laundry":
        E(cv, gx0, gy0 + 3, gx1, gy0 + 4, INK)
        for x in range(gx0 + 1, gx1 - 2, 4):
            E(cv, x, gy0 + 4, x + 3, gy0 + 4 + rng.integers(4, 9), rng.choice(["#f0f0f0", "#c04040", "#4060c0", "#e0c060"]), 0.6)
    elif kind == "stand":                                        # someone at the window, looking down at the street
        k = "lean" if rng.random() < 0.5 else ("hat" if rng.random() < 0.4 else "stand")
        face = 1 if rng.random() < 0.5 else -1
        sx = gx0 + w * rng.uniform(0.3, 0.7)
        mouth = person(cv, sx, gy1 + int(h * 0.45), k, ph, clip, face, tint, rim)
        if k == "lean" and mouth and gx0 <= mouth[0] < gx1 and gy0 <= mouth[1] < gy1:   # cigarette ember
            cv.p(mouth[0] + face, mouth[1] + 1, (255, 140, 60), layer="emi")
    # dressing on top: curtains, blinds or a half-pulled shade
    dress = rng.random()
    if dress < 0.3:
        cc = C(rng.choice(["#c03040", "#e0c080", "#40a080", "#a060c0", "#f0e0d0"]))
        cw = max(2, w // 4)
        for side in (gx0, gx1 - cw):
            for xx in range(side, side + cw):
                fold = 0.3 + 0.18 * ((xx - side) % 2)
                cv.r(xx, gy0, xx + 1, gy1, cc * fold, layer="emi")
    elif dress < 0.5:
        down = gy0 + int(h * rng.uniform(0.3, 1.0))
        for by in range(gy0, down, 2):
            cv.r(gx0, by, gx1, by + 1, wc * 0.4, layer="emi")
    elif dress < 0.62:
        down = gy0 + int(h * rng.uniform(0.2, 0.6))
        E(cv, gx0, gy0, gx1, down, "#e8d8b0", 0.55)
        E(cv, cx - 1, down, cx + 1, down + 2, INK)


def dark_window(cv, rng, P, gx0, gy0, gx1, gy1, base):
    kind = rng.random()
    if kind < 0.12:                                              # boarded up
        cv.r(gx0, gy0, gx1, gy1, (14, 10, 10))
        for y in range(gy0 + 1, gy1 - 2, 5):
            cv.r(gx0 - 1, y, gx1 + 1, y + 4, C("#5a4630") * (0.8 + 0.3 * rng.random()))
        return
    if kind < 0.3:                                               # shade drawn, faint light behind
        E(cv, gx0, gy0, gx1, gy1, "#c8b080", 0.18)
        cv.alb[gy0:gy1, gx0:gx1] = 0
        return
    cv.r(gx0, gy0, gx1, gy1, P["win_off"])
    for k in range(min(gx1 - gx0, (gy1 - gy0) // 2)):           # sky sheen
        cv.p(gx0 + k, gy0 + k * 2, P["sky_low"] * 0.8, 0.5, layer="emi")
        cv.p(gx0 + k + 1, gy0 + k * 2, P["sky_low"] * 0.5, 0.4, layer="emi")
    if kind > 0.92:                                              # cracked pane
        x, y = gx0 + (gx1 - gx0) // 2, gy0 + (gy1 - gy0) // 3
        for k in range(6):
            cv.p(x + k, y + k // 2, (150, 150, 170), 0.6, layer="emi")
            cv.p(x - k // 2, y + k, (150, 150, 170), 0.6, layer="emi")
    cv.wet[gy0:gy1, gx0:gx1] = 0.3


def window(cv, P, x, y, ww, wh, base, lit, style, rng):
    trim = base * (0.7 if style == "deco" else 1.35)
    gx0, gy0, gx1, gy1 = x, y + 1, x + ww, y + wh - 1
    if style == "brownstone":                                    # arched top + keystone
        cv.r(x - 2, y - 2, x + ww + 2, y + wh, trim)
        for k in range(ww // 2 + 2):
            hgt = int(math.sqrt(max(0, (ww / 2 + 2) ** 2 - (k - ww / 2 - 1) ** 2)) * 0.5)
            cv.r(x - 2 + k, y - 2 - hgt, x - 1 + k, y - 2, base * 1.35)
            cv.r(x + ww + 1 - k, y - 2 - hgt, x + ww + 2 - k, y - 2, base * 1.35)
        cv.r(x + ww // 2 - 2, y - 2 - ww // 4 - 2, x + ww // 2 + 2, y - 1, base * 1.7)
    elif style == "deco":
        cv.r(x - 1, y - 1, x + ww + 1, y + wh + 1, trim)
    elif style == "sixties":
        cv.r(x - 1, y - 1, x + ww + 1, y + wh + 1, (28, 30, 34))
    else:
        cv.r(x - 2, y - 4, x + ww + 2, y - 1, base * 1.25)          # lintel
        cv.r(x - 1, y, x + ww + 1, y + wh, trim)
    if style not in ("sixties", "deco"):
        cv.r(x - 3, y + wh, x + ww + 3, y + wh + 2, base * 1.45)      # sill
        cv.r(x - 3, y + wh + 2, x + ww + 3, y + wh + 3, base * 0.45)
    if lit:
        wc = C(rng.choice(ROOM_COLS)) if rng.random() < 0.6 else (P["win"] if rng.random() < 0.6 else P.get("win2", P["win"]))
        room(cv, rng, gx0, gy0, gx1, gy1, wc)
        cv.light(x + ww / 2, y + wh + 4, wc, 24, 0.35)
    else:
        dark_window(cv, rng, P, gx0, gy0, gx1, gy1, base)
    # glazing bars, per style
    if style == "loft":                                          # factory sash: a few slim muntins
        for xx in range(gx0 + ww // 3, gx1 - 1, ww // 3):
            cv.r(xx, gy0, xx + 1, gy1, trim * 0.8)
            cv.emi[gy0:gy1, xx] *= 0.35
        mid = gy0 + (gy1 - gy0) // 2
        cv.r(gx0, mid, gx1, mid + 1, trim * 0.8)
        cv.emi[mid, gx0:gx1] *= 0.35
    elif style == "sixties":
        for xx in range(gx0 + 11, gx1, 12):
            cv.r(xx, gy0, xx + 1, gy1, (40, 42, 46))
            cv.emi[gy0:gy1, xx] *= 0.1
    elif style == "deco":
        for yy in range(gy0 + 9, gy1, 10):
            cv.r(gx0, yy, gx1, yy + 1, trim)
            cv.emi[yy, gx0:gx1] *= 0.1
    else:                                                        # two-over-two sash
        mid = gy0 + (gy1 - gy0) // 2
        cv.r(gx0, mid, gx1, mid + 1, trim)
        cv.emi[mid, gx0:gx1] *= 0.12
        cv.r(gx0 + ww // 2, gy0, gx0 + ww // 2 + 1, gy1, trim)
        cv.emi[gy0:gy1, gx0 + ww // 2] *= 0.12
    # on the sill: AC unit, flower box, or a cat
    roll = rng.random()
    if style in ("tenement", "brownstone") and roll < 0.12:
        cv.r(x + 2, y + wh - 9, x + ww - 2, y + wh, (70, 72, 74))
        for g in range(y + wh - 8, y + wh, 2):
            cv.r(x + 3, g, x + ww - 3, g + 1, (40, 42, 44))
    elif roll < 0.2 and style != "sixties":
        cv.r(x - 1, y + wh - 4, x + ww + 1, y + wh, (60, 36, 24))
        for k in range(ww + 2):
            if rng.random() < 0.7:
                cv.p(x - 1 + k, y + wh - 5 - rng.integers(0, 3), (40, 70, 36) if rng.random() < 0.8 else (200, 60, 80))
    elif roll < 0.25 and lit:
        cx = x + rng.integers(2, max(3, ww - 6))
        E(cv, cx, y + wh - 5, cx + 5, y + wh - 1, INK)
        E(cv, cx + 3, y + wh - 7, cx + 6, y + wh - 4, INK)
        cv.p(cx + 3, y + wh - 8, INK, layer="emi")
        cv.p(cx + 5, y + wh - 8, INK, layer="emi")
        E(cv, cx - 1, y + wh - 3, cx, y + wh - 1, INK)


def office_floor(cv, P, x, y, ww, wh, lit, rng):
    """A ribbon of office glass: one floor, lit by fluorescent tubes or dark after hours."""
    gx0, gy0, gx1, gy1 = x, y, x + ww, y + wh
    cv.r(x - 1, y - 1, x + ww + 1, y + wh + 1, (28, 30, 34))
    if lit:
        wc = C("#cfe8f0")
        cv.emi[gy0:gy1, gx0:gx1] = wc * np.linspace(0.75, 0.55, wh)[:, None, None]
        cv.alb[gy0:gy1, gx0:gx1] = 0
        for tx in range(gx0 + 3, gx1 - 8, 16):                  # ceiling tubes
            E(cv, tx, gy0, tx + 8, gy0 + 1, "#ffffff", 1.4)
        for dx in range(gx0 + 2, gx1 - 10, 20):                 # desks with screens, a late worker or two
            E(cv, dx, gy1 - 5, dx + 12, gy1 - 4, wc, 0.3)
            E(cv, dx + 7, gy1 - 9, dx + 11, gy1 - 6, "#304050")
            if rng.random() < 0.25:
                person(cv, dx + 4, gy1 + int(wh * 0.25), "back", int(wh * 1.1), (gx0, gy0, gx1, gy1), 1, shade_of(wc), wc)
        cv.light(x + ww / 2, y + wh + 4, wc, 40, 0.3)
    else:
        cv.r(gx0, gy0, gx1, gy1, P["win_off"])
        for k in range(0, ww, 3):
            cv.p(gx0 + k, gy0 + (k // 3) % wh, P["sky_low"] * 0.6, 0.4, layer="emi")
        if rng.random() < 0.5:                                   # exit sign glowing in the dark
            ex = gx0 + rng.integers(2, max(3, ww - 6))
            E(cv, ex, gy0 + 2, ex + 4, gy0 + 4, "#30ff60", 1.0)
        cv.wet[gy0:gy1, gx0:gx1] = 0.3
    for xx in range(gx0 + 23, gx1, 24):                           # mullions
        cv.r(xx, gy0, xx + 1, gy1, (40, 42, 46))
        cv.emi[gy0:gy1, xx] *= 0.1


# ------------------------------------------------------------------ rooftops
def roof(cv, rng, P, x0, x1, top, base, style):
    if style == "tenement":
        cv.r(x0 - 3, top - 5, x1 + 3, top - 1, base * 1.3)
        cv.r(x0 - 3, top - 6, x1 + 3, top - 5, base * 1.6)
        for dx in range(x0 - 2, x1 + 2, 3):
            cv.r(dx, top - 1, dx + 2, top + 2, base * 1.15)
        cv.occ[max(0, top - 6):top + 2, max(0, x0 - 3):min(m.W, x1 + 3)] = True
        if rng.random() < 0.6:                                   # water tower
            tx = x0 + rng.integers(8, max(9, x1 - x0 - 36))
            wood = C("#3a2c22")
            solid(cv, tx, top - 34, tx + 26, top - 14, wood)
            for k in range(tx, tx + 26, 3):
                cv.r(k, top - 34, k + 1, top - 14, wood * 0.7)
            for k in (top - 30, top - 22):
                cv.r(tx, k, tx + 26, k + 1, (30, 30, 32))
            for k in range(14):
                solid(cv, tx + 13 - k, top - 48 + k, tx + 13 + k, top - 47 + k, wood * 0.8)
            for lx in (tx + 2, tx + 12, tx + 22):
                solid(cv, lx, top - 14, lx + 2, top - 6, (28, 28, 30))
        for k in range(rng.integers(1, 3)):                      # chimneys
            cx = x0 + rng.integers(4, max(5, x1 - x0 - 10))
            solid(cv, cx, top - 16, cx + 7, top - 6, base * 0.9)
            solid(cv, cx - 1, top - 18, cx + 8, top - 16, base * 1.2)
        ax = x1 - rng.integers(8, 30)                            # TV aerial
        solid(cv, ax, top - 40, ax + 1, top - 6, (30, 30, 34))
        for k, w in ((top - 38, 7), (top - 32, 5), (top - 27, 9)):
            solid(cv, ax - w, k, ax + w + 1, k + 1, (30, 30, 34))
    elif style == "deco":                                        # stepped crown + spire with an aircraft light
        cv.r(x0 - 2, top - 3, x1 + 2, top, base * 1.5)
        cv.occ[max(0, top - 3):top, max(0, x0 - 2):min(m.W, x1 + 2)] = True
        w = x1 - x0
        for k, (inset, hgt) in enumerate(((w * 0.15, 18), (w * 0.3, 16), (w * 0.42, 14))):
            y1 = top - 3 - sum(h for _, h in ((0, 18), (0, 16), (0, 14))[:k])
            solid(cv, x0 + inset, y1 - hgt, x1 - inset, y1, base * (1.0 + 0.08 * k))
            for xx in range(int(x0 + inset) + 3, int(x1 - inset) - 2, 5):
                cv.r(xx, y1 - hgt + 3, xx + 2, y1 - 2, base * 0.6)
            cv.r(x0 + inset, y1 - hgt, x1 - inset, y1 - hgt + 1, base * 1.6)
        cx = (x0 + x1) // 2
        spire_top = top - 3 - 48 - 40
        solid(cv, cx - 1, spire_top, cx + 1, top - 51, (60, 58, 66))
        E(cv, cx - 1, spire_top - 2, cx + 1, spire_top, "#ff2020", 2.0)
        cv.light(cx, spire_top, "#ff2020", 14, 0.5)
    elif style == "loft":                                        # parapet + rooftop billboard
        solid(cv, x0 - 1, top - 6, x1 + 1, top, base * 1.1)
        cv.r(x0 - 1, top - 6, x1 + 1, top - 5, base * 1.5)
        bx0, bx1 = x0 + 6, x1 - 6
        hgt = min(36, max(16, top - 34))                          # keep the board on screen on tall lofts
        by0, by1 = top - 22 - hgt, top - 22
        for lx in range(bx0 + 4, bx1 - 2, 14):                   # scaffold legs + braces
            solid(cv, lx, by1, lx + 2, top - 6, (34, 32, 36))
            for k in range(by1, top - 6):
                cv.p(lx + (k - by1) // 2, k, (34, 32, 36))
                cv.occ[k, min(m.W - 1, max(0, lx + (k - by1) // 2))] = True
        solid(cv, bx0, by0, bx1, by1, (30, 26, 30))
        ad = C(rng.choice(["#d0402a", "#2a80c0", "#e0b030", "#30a070"]))
        cv.r(bx0 + 2, by0 + 2, bx1 - 2, by1 - 2, ad * 0.55)        # faded ad
        cv.r(bx0 + 4, by0 + 6, bx0 + (bx1 - bx0) // 2, by0 + 14, C("#f0e8d0") * 0.6)
        cv.r(bx0 + 4, by0 + 17, bx0 + (bx1 - bx0) // 3, by0 + 21, C("#f0e8d0") * 0.5)
        cv.r(bx1 - 22, by0 + 5, bx1 - 6, by1 - 5, C("#f0d0b0") * 0.55)  # a face, more or less
        cv.r(bx1 - 18, by0 + 12, bx1 - 15, by0 + 14, (30, 20, 20))
        for k in range(bx0 + 2, bx1 - 2):                        # peeling
            if rng.random() < 0.25:
                cv.r(k, by0 + 2, k + 1, by0 + 2 + rng.integers(1, 8), (30, 26, 30))
        for lx in range(bx0 + 8, bx1, 22):                       # gooseneck lamps lighting it from below
            solid(cv, lx, by1, lx + 1, by1 + 6, (30, 30, 34))
            E(cv, lx - 1, by1 + 1, lx + 2, by1 + 2, "#ffe0a0", 1.5)
            cv.cones.append((lx, by1, by0, -0.0 + 0.0001, C("#ffe0a0"), 0.0))
            cv.light(lx, by1 - 10, "#ffe0a0", 22, 0.6)
    elif style == "brownstone":                                  # slate mansard with dormers
        cv.r(x0 - 3, top - 4, x1 + 3, top, base * 1.4)
        cv.occ[max(0, top - 4):top, max(0, x0 - 3):min(m.W, x1 + 3)] = True
        slate = C("#2a2a36")
        hgt = 30
        for k in range(hgt):
            inset = k // 3
            solid(cv, x0 - 1 + inset, top - 4 - k - 1, x1 + 1 - inset, top - 4 - k, slate * (0.85 + 0.2 * ((k // 3) % 2)))
        for xx in range(x0 + 2, x1 - 2, 4):
            cv.r(xx, top - 4 - hgt, xx + 1, top - 4, slate * 0.7)
        solid(cv, x0 + 9, top - 6 - hgt, x1 - 9, top - 4 - hgt, slate * 1.4)
        for dx in range(x0 + 14, x1 - 20, 30):                   # dormers
            solid(cv, dx, top - 26, dx + 14, top - 6, base * 1.2)
            for k in range(8):
                solid(cv, dx + 7 - k - 1, top - 34 + k, dx + 7 + k + 1, top - 33 + k, slate * 1.2)
            if rng.random() < 0.5:
                room(cv, rng, dx + 3, top - 22, dx + 11, top - 9, C(rng.choice(ROOM_COLS)))
            else:
                cv.r(dx + 3, top - 22, dx + 11, top - 9, P["win_off"])
        solid(cv, x1 - 18, top - 46, x1 - 12, top - 30, base * 0.9)  # chimney
    else:                                                        # sixties block: AC boxes, mast, rooftop letters
        solid(cv, x0 - 1, top - 4, x1 + 1, top, (70, 72, 78))
        for k in range(rng.integers(2, 4)):
            ax = x0 + rng.integers(4, max(5, x1 - x0 - 22))
            solid(cv, ax, top - 14, ax + 18, top - 4, (60, 62, 66))
            for g in range(ax + 2, ax + 16, 3):
                cv.r(g, top - 12, g + 1, top - 6, (36, 38, 40))
            solid(cv, ax + 5, top - 17, ax + 13, top - 14, (50, 52, 56))
        mx = x0 + 6
        solid(cv, mx, top - 60, mx + 2, top - 4, (40, 40, 46))
        for k in range(top - 60, top - 4, 6):
            cv.r(mx - 1, k, mx + 3, k + 1, (40, 40, 46))
        E(cv, mx, top - 63, mx + 2, top - 60, "#ff2020", 2.0)
        cv.light(mx + 1, top - 62, "#ff2020", 12, 0.5)
        word = rng.choice(["HOTEL", "ROOMS", "BAR", "CAFE"])
        neon = C(rng.choice(["#ff2aa0", "#2ae0ff", "#ffe02a", "#ff5a2a"]))
        lw = 9
        lx = x1 - 6 - len(word) * (lw + 2)
        for i, ch in enumerate(word):                            # blocky neon letters on a frame
            x = lx + i * (lw + 2)
            solid(cv, x, top - 24, x + lw, top - 4, (26, 24, 30))
            letter(cv, x + 1, top - 23, lw - 2, 18, ch, neon)
        cv.light(lx + len(word) * (lw + 2) / 2, top - 14, neon, 60, 0.9)


FONT = {  # 3x5 glyphs, row-major
    "H": ["101", "101", "111", "101", "101"], "O": ["111", "101", "101", "101", "111"],
    "T": ["111", "010", "010", "010", "010"], "E": ["111", "100", "110", "100", "111"],
    "L": ["100", "100", "100", "100", "111"], "R": ["110", "101", "110", "101", "101"],
    "M": ["101", "111", "111", "101", "101"], "S": ["111", "100", "111", "001", "111"],
    "B": ["110", "101", "110", "101", "110"], "A": ["010", "101", "111", "101", "101"],
    "C": ["111", "100", "100", "100", "111"], "F": ["111", "100", "110", "100", "100"],
    "P": ["110", "101", "110", "100", "100"], "W": ["101", "101", "111", "111", "101"],
    "N": ["101", "111", "111", "111", "101"], "D": ["110", "101", "101", "101", "110"],
    "I": ["111", "010", "010", "010", "111"], "U": ["101", "101", "101", "101", "111"],
    "G": ["111", "100", "101", "101", "111"], "K": ["101", "101", "110", "101", "101"],
    "Y": ["101", "101", "010", "010", "010"], "$": ["111", "110", "111", "011", "111"],
    "1": ["010", "110", "010", "010", "111"], "2": ["111", "001", "111", "100", "111"],
}


def letter(cv, x, y, w, h, ch, col):
    g = FONT.get(ch)
    if not g:
        return
    sx, sy = w / 3, h / 5
    for r, row in enumerate(g):
        for c, v in enumerate(row):
            if v == "1":
                E(cv, x + c * sx, y + r * sy, x + (c + 1) * sx, y + (r + 1) * sy, col, 1.3)


def text(cv, x, y, s, col, size=1):
    for i, ch in enumerate(s):
        letter(cv, x + i * 4 * size, y, 3 * size, 5 * size, ch, col)


# ------------------------------------------------------------------ buildings
STYLE_CFG = dict(
    tenement=dict(texture="brick", win=(16, 30), gap=12, row=44),
    deco=dict(texture="stone", win=(11, 42), gap=9, row=54),
    loft=dict(texture="brick", win=(32, 30), gap=10, row=44),
    brownstone=dict(texture="stone", win=(18, 32), gap=13, row=48),
    sixties=dict(texture="plain", win=None, gap=0, row=34),
)


def paint_building(cv, cfg, P, x0, x1, top, base, style):
    rng = cv.rng
    base = C(base)
    sc = STYLE_CFG[style]
    m.facade_texture(cv, dict(cfg, texture=sc["texture"]), P, x0, x1, top, base)
    roof(cv, rng, P, x0, x1, top, base, style)
    gf_top = m.WALK_TOP - cfg.get("gf_h", 52)
    lit_p = cfg.get("lit", 0.3) + 0.12
    if style == "sixties":                                       # continuous ribbon windows
        y = top + 12
        ww, fh = x1 - x0 - 12, sc["row"]
        while y + 18 < gf_top - 10:
            cv.r(x0, y - 4, x1, y - 1, (90, 92, 98))
            office_floor(cv, P, x0 + 6, y, ww, 18, rng.random() < 0.4, rng)
            y += fh
        cols, sx, w_ = 1, x0 + 6, ww
    else:
        ww, wh = sc["win"]
        gap = sc["gap"]
        cols = max(1, (x1 - x0 - 12) // (ww + gap))
        span = cols * ww + (cols - 1) * gap
        sx = x0 + (x1 - x0 - span) // 2
        fh = sc["row"]
        if style == "deco":                                      # vertical piers between window strips
            for c in range(cols + 1):
                px = sx - gap // 2 - 2 + c * (ww + gap)
                cv.r(px, top, px + 4, gf_top - 8, base * 1.25)
                cv.r(px, top, px + 1, gf_top - 8, base * 1.5)
        y = top + 16
        while y + wh < gf_top - 8:
            for c in range(cols):
                window(cv, P, sx + c * (ww + gap), y, ww, wh, base, rng.random() < lit_p, style, rng)
                if style in ("tenement", "brownstone") and y > top + 30 and rng.random() < 0.16:
                    balcony(cv, sx + c * (ww + gap), y + wh, ww)
            if style == "deco":                                  # spandrel panels
                for c in range(cols):
                    xx = sx + c * (ww + gap)
                    cv.r(xx, y + wh + 1, xx + ww, y + fh - 1, base * 0.55)
                    cv.r(xx + 2, y + wh + 3, xx + ww - 2, y + wh + 4, base * 0.9)
            y += fh
        w_ = ww
    if style == "loft" and rng.random() < 0.8:                   # ghost sign painted on the brick
        gy = top + 4
        word = rng.choice(["COFFEE", "SPICES", "PAPER", "STEEL", "MILLS"])
        for i, ch in enumerate(word):
            g = FONT.get(ch)
            if g is None:
                continue
            for r, row in enumerate(g):
                for c, v in enumerate(row):
                    if v == "1":
                        cv.r(x0 + 10 + i * 9 + c * 2, gy + r * 2, x0 + 12 + i * 9 + c * 2, gy + r * 2 + 2, C("#e0d8c0") * 0.45, 0.6)
    cv.r(x0, gf_top - 6, x1, gf_top - 2, base * 1.3)            # belt course
    cv.r(x0, gf_top - 2, x1, gf_top, base * 0.45)
    px = x1 - 4 if rng.random() < 0.5 else x0 + 2                # drainpipe
    cv.r(px, top + 2, px + 2, m.WALK_TOP, (38, 40, 42))
    cv.r(px, top + 2, px + 1, m.WALK_TOP, (70, 72, 76))
    for by in range(top + 10, m.WALK_TOP, 30):
        cv.r(px - 1, by, px + 3, by + 2, (28, 28, 30))
    cv.wet[top:m.WALK_TOP, px:px + 2] = 0.6
    return gf_top, cols, sx, w_, fh


# ------------------------------------------------------------------ shops
SHOP = dict(  # light colour, sign word
    diner=("#ffd8a0", "DINER"), pawn=("#e8c070", "PAWN"), laundromat=("#c8ecff", "WASH"),
    bar=("#c02838", "BAR"), noodle=("#ff8040", "NOODLES"), deli=("#fff0c0", "DELI"),
    shuttered=("#000000", "SHOES"), barber=("#e8f4ff", "BARBER"), records=("#ff9ad0", "RECORDS"),
)


def display(cv, rng, P, kind, a, b, gy0, gy1, sc):
    w, h = b - a, gy1 - gy0
    if kind == "shuttered":                                      # rolled-down steel shutter with graffiti
        for y in range(gy0, gy1):
            cv.r(a, y, b, y + 1, C("#5a5c62") * (0.75 + 0.25 * (y % 3 == 0)))
        for _ in range(3):
            gx, gy = a + rng.integers(0, max(1, w - 14)), gy0 + rng.integers(8, max(9, h - 14))
            col = C(rng.choice(["#e03080", "#30c0e0", "#e0e040", "#f0f0f0"]))
            for k in range(rng.integers(8, 16)):
                cv.r(gx + k, gy + int(3 * math.sin(k * 0.9)), gx + k + 2, gy + int(3 * math.sin(k * 0.9)) + 3, col * 0.6)
        cv.r(a + w // 2 - 2, gy1 - 6, a + w // 2 + 2, gy1 - 2, (150, 140, 90))     # padlock
        cv.wet[gy0:gy1, a:b] = 0.3
        return False
    g = np.linspace(0.8, 1.0, h)[:, None, None]
    base_k = 0.45 if kind == "bar" else 0.85
    cv.emi[gy0:gy1, a:b] = sc * g * base_k
    cv.alb[gy0:gy1, a:b] = 0
    floor = gy1 - 8
    if kind == "diner":
        E(cv, a, floor - 14, b, floor - 11, "#e8e0d0", 0.9)            # counter top
        E(cv, a, floor - 11, b, floor, sc, 0.45)
        for x in range(a + 2, b - 14, 16):                            # stools, customers seen from behind
            E(cv, x + 3, floor - 4, x + 11, floor - 3, INK)
            E(cv, x + 6, floor - 3, x + 8, gy1, INK)
            if rng.random() < 0.6:
                person(cv, x + 7, floor + 16, "back_hat" if rng.random() < 0.5 else "back", 60,
                       (a, gy0, b, gy1), 1, shade_of(sc), sc)
        for x in range(a + 6, b - 4, 14):                             # pendant lamps
            E(cv, x, gy0, x + 1, gy0 + 10, INK)
            E(cv, x - 2, gy0 + 10, x + 3, gy0 + 13, "#fff4d0", 1.5)
        E(cv, a + 2, gy0 + 16, b - 2, gy0 + 18, "#ff3040", 1.2)        # menu strip
    elif kind == "pawn":
        for x in range(a + 2, b - 6, 10):                             # guitars hanging
            E(cv, x + 2, gy0 + 4, x + 3, gy0 + 18, "#6a3a18")
            E(cv, x, gy0 + 18, x + 6, gy0 + 28, "#a06028")
            E(cv, x + 2, gy0 + 21, x + 4, gy0 + 23, INK)
        for x in range(a + 4, b - 6, 12):                             # clocks, radios, a trumpet
            E(cv, x, floor - 20, x + 7, floor - 13, "#d0c090", 0.8)
            E(cv, x + 3, floor - 18, x + 4, floor - 15, INK)
            E(cv, x + 1, floor - 9, x + 9, floor - 3, "#4a3a2a")
        text(cv, a + 3, gy0 + 34, "$", C("#ffe060"), 2)
        for x in range(a, b, 4):                                     # security bars
            cv.r(x, gy0, x + 1, gy1, (20, 20, 22))
            cv.emi[gy0:gy1, x] *= 0.05
    elif kind == "laundromat":
        for x in range(a + 1, b - 20, 22):                            # a row of washers, round doors
            E(cv, x, floor - 28, x + 20, floor + 6, "#e8f0f4", 0.9)
            E(cv, x, floor - 28, x + 20, floor - 23, "#c8d4dc", 0.9)
            E(cv, x + 2, floor - 27, x + 5, floor - 25, "#30e060", 1.4)
            for yy in range(-8, 9):
                for xx in range(-8, 9):
                    d = (xx * xx + yy * yy) ** 0.5
                    if d <= 8:
                        cv.p(x + 10 + xx, floor - 8 + yy, C("#203040") if d > 6 else C("#4a88b8") * (0.8 + 0.3 * ((xx + yy) % 3 == 0)), layer="emi")
        for x in range(a + 3, b - 6, 16):                             # tube lights
            E(cv, x, gy0 + 1, x + 10, gy0 + 2, "#ffffff", 1.6)
        sx = a + 14 + rng.integers(0, max(1, w - 44))                 # someone standing, folding laundry
        person(cv, sx, gy1 + 12, "stand", 66, (a, gy0, b, gy1), 1, shade_of(C("#cfe8f0"), 0.12), C("#e8f4ff"))
        bx = a + 3 if sx > a + w // 2 else b - 19                      # a laundry basket on a machine
        E(cv, bx, floor - 36, bx + 16, floor - 28, "#c8a060", 0.7)
        for k in range(bx + 1, bx + 15, 3):
            E(cv, k, floor - 38, k + 2, floor - 35, rng.choice(["#f0f0f0", "#c04040", "#4060c0"]), 0.7)
    elif kind == "bar":
        for x in range(a + 2, b - 6, 9):                              # bottles on the back bar
            E(cv, x, gy0 + 10, x + 2, gy0 + 18, rng.choice(["#60a040", "#c08030", "#c0c0d0"]), 0.6)
        E(cv, a, gy0 + 19, b, gy0 + 20, "#40101a")
        E(cv, a, floor - 12, b, floor - 9, "#3a1810", 0.9)
        for x in range(a + 2, b - 14, 18):
            if rng.random() < 0.7:
                person(cv, x + 7, floor + 14, "back_hat" if rng.random() < 0.4 else "back", 60,
                       (a, gy0, b, gy1), 1, shade_of(sc, 0.06), sc)
        # neon beer signs hanging in the glass
        nx = a + w // 2 - 8
        ring = C("#2ae0ff")
        for k in range(24):
            t = k / 24 * 2 * math.pi
            cv.p(nx + 8 + 7 * math.cos(t), gy0 + 34 + 7 * math.sin(t), ring * 1.6, layer="emi")
        text(cv, nx + 3, gy0 + 32, "BAR", C("#ffe02a"))
        cv.light(nx + 8, gy0 + 34, ring, 40, 0.6)
    elif kind == "noodle":
        for x in range(a + 4, b - 4, 12):                             # red paper lanterns
            E(cv, x + 2, gy0, x + 3, gy0 + 4, INK)
            E(cv, x, gy0 + 4, x + 6, gy0 + 13, "#ff3020", 1.5)
            E(cv, x, gy0 + 7, x + 6, gy0 + 8, "#ffc040", 1.2)
        E(cv, a, floor - 12, b, floor - 9, "#5a2a14", 0.9)            # counter with bowls
        for x in range(a + 3, b - 4, 7):
            E(cv, x, floor - 15, x + 4, floor - 12, "#f0e8e0", 0.9)
        cx = a + w // 2                                               # cook in white
        E(cv, cx - 3, floor - 34, cx + 4, floor - 12, "#e8e8f0", 0.6)
        E(cv, cx - 2, floor - 40, cx + 3, floor - 34, INK)
        E(cv, cx - 3, floor - 44, cx + 4, floor - 40, "#ffffff", 0.9)
        for k in range(14):                                           # steam
            cv.p(cx + 8 + int(2 * math.sin(k * 0.7)), floor - 16 - k * 2, C("#ffffff") * 0.4, 0.6, layer="emi")
    elif kind == "deli":
        for shelf in range(gy0 + 8, floor - 10, 9):
            E(cv, a + 1, shelf, b - 1, shelf + 1, sc, 0.3)
            for k in range(a + 2, b - 2, 3):
                if rng.random() < 0.7:
                    hh = rng.integers(2, 7)
                    E(cv, k, shelf - hh, k + 2, shelf, rng.choice(["#e04030", "#e0c030", "#30a050", "#3060c0", "#f0f0f0"]), 0.55)
        for x in range(a + 3, b - 3, 4):                              # salami hanging in the top of the glass
            if rng.random() < 0.6:
                E(cv, x, gy0, x + 2, gy0 + rng.integers(4, 9), "#8a2a1a", 0.9)
        for x in range(a, b - 8, 10):                                 # fruit crates on the bulkhead
            E(cv, x + 1, floor - 6, x + 9, floor, "#6a4a2a", 0.9)
            col = rng.choice(["#ff4020", "#ffa020", "#60c030", "#e0e040"])
            for k in range(x + 2, x + 8, 2):
                E(cv, k, floor - 8, k + 2, floor - 6, col, 1.1)
    elif kind == "barber":
        E(cv, a + 3, gy0 + 6, b - 3, gy0 + 26, "#b0c8d8", 0.7)        # mirror
        for x in range(a + 4, b - 10, 16):                            # chairs
            E(cv, x, floor - 18, x + 9, floor - 10, "#a02030", 1.0)
            E(cv, x + 1, floor - 26, x + 8, floor - 18, "#a02030", 0.9)
            E(cv, x + 4, floor - 10, x + 5, floor, INK)
        sx = a + w // 2
        E(cv, sx, floor - 36, sx + 5, floor - 12, "#f0f0f0", 0.5)
        E(cv, sx + 1, floor - 41, sx + 4, floor - 36, INK)
    elif kind == "records":
        for row_y in range(gy0 + 8, floor - 6, 14):                   # sleeves in racks
            for x in range(a + 2, b - 6, 7):
                E(cv, x, row_y, x + 6, row_y + 10, rng.choice(ROOM_COLS + ["#202020", "#f0f0f0"]), 0.8)
                if rng.random() < 0.3:
                    E(cv, x + 2, row_y + 3, x + 4, row_y + 5, INK)
        cx = a + w // 2                                               # a record spinning in the window
        for k in range(30):
            t = k / 30 * 2 * math.pi
            for r_ in (5, 7):
                cv.p(cx + r_ * math.cos(t), floor - 10 + r_ * math.sin(t) * 0.5, INK, layer="emi")
    return True


CLOSED_AT_NIGHT = {"pawn", "barber", "records"}


def stair_door(cv, P, x, gf_top, base, door_w):
    """The building's own street door: a stairwell up to the apartments (and the detective's office)."""
    top = gf_top + 4
    stone = base * 1.5
    cv.r(x - 5, top - 4, x + door_w + 5, m.WALK_TOP, stone * 0.8)               # stone surround
    cv.r(x - 5, top - 4, x + door_w + 5, top - 1, stone)
    cv.r(x - 6, top - 6, x + door_w + 6, top - 4, stone * 1.15)                  # little cornice
    cv.r(x - 1, top, x + door_w + 1, m.WALK_TOP, (16, 12, 10))
    E(cv, x + 2, top + 1, x + door_w - 2, top + 9, "#ffd8a0", 0.55)              # lit transom over the door
    for k in range(x + 4, x + door_w - 3, 4):
        cv.r(k, top + 1, k + 1, top + 9, (30, 22, 16))
    text(cv, x + door_w // 2 - 5, top + 2, "21", C("#402a10"))
    gy0 = top + 11
    dcol = C("#3a2418")
    cv.r(x, gy0, x + door_w, m.WALK_TOP - 1, dcol)
    cv.r(x + 3, gy0 + 3, x + door_w - 3, gy0 + 30, (10, 8, 8))                   # glass, stair light behind
    E(cv, x + 4, gy0 + 4, x + door_w - 4, gy0 + 29, "#ffc890", 0.35)
    for k in range(gy0 + 12, gy0 + 29, 4):                                       # the stairs, seen through it
        E(cv, x + 4 + (k - gy0 - 12) // 2, k, x + door_w - 4, k + 1, "#ffc890", 0.15)
    cv.r(x + 3, gy0 + 34, x + door_w - 3, m.WALK_TOP - 5, dcol * 1.3)            # panel
    cv.r(x + 4, gy0 + 35, x + door_w - 4, m.WALK_TOP - 6, dcol * 0.85)
    cv.r(x + door_w - 6, gy0 + 32, x + door_w - 4, gy0 + 34, (200, 170, 90))     # knob
    cv.r(x + door_w + 2, gy0 + 6, x + door_w + 4, gy0 + 18, (150, 140, 110))     # buzzer panel
    for k in range(gy0 + 7, gy0 + 18, 3):
        cv.p(x + door_w + 3, k, (60, 40, 30))
    E(cv, x + door_w // 2 - 1, top - 10, x + door_w // 2 + 2, top - 7, "#ffe0a0", 1.6)   # lamp over the door
    cv.light(x + door_w / 2, top - 6, "#ffd090", 34, 0.9)
    cv.r(x - 6, m.WALK_TOP - 3, x + door_w + 6, m.WALK_TOP, stone * 0.9)        # step
    cv.office_door = len(getattr(cv, "doors", []))
    cv.doors = getattr(cv, "doors", []) + [dict(x=int(x), y=int(gy0), w=int(door_w), h=int(m.WALK_TOP - 1 - gy0),
                                                lit=True, color=[255, 200, 140])]


def closed_for_the_night(cv, rng, kind, a, b, gy0, gy1):
    """Lights off: the shop dims to a night light, the pawn shop pulls its gate across."""
    cv.emi[gy0:gy1, a:b] *= 0.12
    cv.emi[gy0:gy1, a:b] += C("#203048") * 0.25                    # a little street light on the glass
    nx = a + (b - a) // 2
    if kind == "pawn":                                           # folding steel gate
        for x in range(a, b, 6):
            for y in range(gy0, gy1):
                d = (y - gy0) % 12
                k = d if d < 6 else 12 - d
                cv.p(x + k, y, (90, 92, 100))
                cv.p(x + 6 - k, y, (70, 72, 80))
        cv.r(a, gy0, b, gy0 + 2, (110, 112, 120))
        cv.r(a, gy1 - 2, b, gy1, (110, 112, 120))
    else:
        cx = a + 4
        cv.r(cx, gy0 + 20, cx + 16, gy0 + 28, (190, 180, 150))      # sorry, we're closed
        text(cv, cx + 1, gy0 + 22, "SHUT", C("#601010") * 0 + C("#000000"))
        for k in range(cx + 2, cx + 15, 2):
            cv.p(k, gy0 + 24, (110, 20, 20))
    cv.wet[gy0:gy1, a:b] = 0.35


# 5x7 letters for the shop signs, so each sign can have its own lettering
FONT57 = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "N": ["10001", "11001", "10101", "10101", "10011", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "W": ["10001", "10001", "10001", "10101", "10101", "10101", "01010"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    " ": ["00000"] * 7,
}


def glyph_mask(word, font, slant=0):
    """Stamps a word into a boolean mask; slant shifts upper rows right (italics)."""
    g0 = font[word[0]] if word[0] in font else font[" "]
    gh, gw = len(g0), len(g0[0])
    w = len(word) * (gw + 1) - 1 + slant
    mk = np.zeros((gh, w), bool)
    for i, ch in enumerate(word):
        g = font.get(ch, font.get(" "))
        for r, row in enumerate(g):
            off = int(round(slant * (gh - 1 - r) / max(1, gh - 1)))
            for c, v in enumerate(row):
                if v == "1":
                    mk[r, i * (gw + 1) + c + off] = True
    return mk


def stamp(cv, mk, x, y, col, layer="alb", k=1.0, scale=1):
    ys, xs = np.nonzero(mk)
    for yy, xx in zip(ys, xs):
        cv.r(x + xx * scale, y + yy * scale, x + (xx + 1) * scale, y + (yy + 1) * scale, C(col) * k, layer=layer)


def grow(mk):
    out = mk.copy()
    out[1:] |= mk[:-1]; out[:-1] |= mk[1:]; out[:, 1:] |= mk[:, :-1]; out[:, :-1] |= mk[:, 1:]
    return out


SIGN_STYLE = dict(   # board colour, lettering, letter colour, lit?
    diner=("#2a0e10", "neon_italic", "#ff3a3a"),
    pawn=("#0e0c08", "gold", "#e8c060"),
    laundromat=("#2a6a88", "bubbly", "#ffffff"),
    bar=("#1e1208", "neon", "#ffb040"),
    noodle=("#7a1010", "painted", "#fff0d8"),
    deli=("#1e4a2a", "serif", "#f0e4c0"),
    shuttered=("#2a2a2a", "paper", "#b8b0a0"),
    barber=("#e0e0e0", "painted", "#16306a"),
    records=("#1a0a24", "neon_outline", "#ff60d0"),
)


def shop_sign(cv, rng, kind, word, l, r, sb0, sb1, lit):
    """Each shop's board gets its own colours, lettering and a little emblem."""
    board, style, col = SIGN_STYLE.get(kind, ("#202020", "neon", "#ffe02a"))
    cx = (l + r) // 2
    bh = sb1 - sb0
    cv.r(l, sb0, r, sb1, C(board))
    cv.r(l, sb0, r, sb0 + 1, C(board) * 1.6 + 10)                    # top edge catching light
    cv.r(l, sb1 - 1, r, sb1, C(board) * 0.5)
    if kind == "shuttered":                                          # a dead sign and a paper notice
        mk = glyph_mask(word, FONT57)
        stamp(cv, mk, cx - mk.shape[1] // 2, sb0 + 3, "#3a3a3a")
        cv.r(cx - 14, sb1 + 6, cx + 14, sb1 + 16, (200, 192, 172))
        stamp(cv, glyph_mask("FOR", FONT), cx - 12, sb1 + 8, "#802020")
        stamp(cv, glyph_mask("LEASE", FONT), cx - 9, sb1 + 8, "#802020")
        return
    mk = glyph_mask(word, FONT57, slant=2 if style == "neon_italic" else 0)
    if style in ("gold", "serif", "painted", "bubbly"):                 # bold strokes for painted letters
        mk = np.pad(mk, ((0, 0), (0, 1)))
        mk = mk | np.roll(mk, 1, 1)
    tw = mk.shape[1]
    emblem_w = 12
    tx = cx - (tw + emblem_w) // 2 + emblem_w
    ty = sb0 + (bh - 7) // 2
    ex = tx - emblem_w                                               # emblem to the left of the word
    on = lit
    if style in ("neon", "neon_italic", "neon_outline"):
        if style == "neon_outline":
            mk = grow(mk) & ~mk
            mk = np.pad(mk, ((0, 0), (0, 0)))
        if on:
            stamp(cv, grow(mk), tx, ty, col, "emi", 0.35)                # halo
            stamp(cv, mk, tx, ty, col, "emi", 2.0)
            stamp(cv, mk, tx, ty, "#ffffff", "emi", 0.6)                 # hot white core
            cv.light(cx, sb1, col, 40, 0.6)
        else:
            stamp(cv, mk, tx, ty, col, "alb", 0.35)                      # cold glass tubes
    elif style == "gold":
        stamp(cv, mk, tx + 1, ty + 1, "#000000")
        stamp(cv, mk, tx, ty, col)
        stamp(cv, mk & ~np.roll(mk, 1, 0), tx, ty, "#fff0b0")           # gilt highlight on top edges
    elif style == "bubbly":
        stamp(cv, grow(mk), tx, ty, "#0a3a58")
        stamp(cv, mk, tx, ty, col)
        for k in range(5):                                           # soap bubbles drifting off the word
            bx, by = r - 6 - k * 4, sb0 + 2 + (k * 3) % (bh - 3)
            cv.p(bx, by, C("#80c8f0")); cv.p(bx + 1, by, C("#ffffff"))
        if on:
            cv.light(cx, sb1, "#c8ecff", 36, 0.5)
    elif style == "serif":
        stamp(cv, mk, tx, ty, col)
        mk2 = mk & ~np.roll(mk, -1, 1)                               # little serifs: thicken right edges
        stamp(cv, mk2, tx + 1, ty, col, k=0.8)
        for x in range(l + 1, r - 1, 4):                             # striped trim
            cv.r(x, sb1 - 2, x + 2, sb1 - 1, C("#a02020"))
    else:                                                            # painted
        stamp(cv, mk, tx + 1, ty + 1, "#000000", k=0.6)
        stamp(cv, mk, tx, ty, col)
    # emblems
    ey = sb0 + 2
    if kind == "diner":                                              # a steaming coffee cup in neon
        stamp(cv, np.array([[1, 0, 0, 0, 0, 1, 0], [1, 0, 0, 0, 0, 1, 1], [1, 0, 0, 0, 0, 1, 1], [0, 1, 1, 1, 1, 0, 0]], bool),
              ex + 1, ey + 3, "#ffffff" if on else "#606060", "emi" if on else "alb", 1.0 if on else 1)
        for k in range(3):
            cv.p(ex + 2 + k * 2, ey + 1 - (k % 2), C("#f0e8e0") * (0.9 if on else 0.3), layer="emi" if on else "alb")
        for x in range(l + 1, r - 1, 3):                             # marquee bulbs along the edge
            cv.p(x, sb0 + 1, C("#ffe080") * (1.5 if on else 0.3), layer="emi" if on else "alb")
            cv.p(x, sb1 - 2, C("#ffe080") * (1.5 if on else 0.3), layer="emi" if on else "alb")
    elif kind == "pawn":                                             # the three gold balls, hanging below
        for k, (bx, by) in enumerate(((cx - 6, sb1 + 5), (cx + 6, sb1 + 5), (cx, sb1 + 11))):
            cv.r(cx, sb1, cx + 1, sb1 + 3, (40, 36, 30))
            for yy in range(-2, 3):
                for xx in range(-2, 3):
                    if xx * xx + yy * yy <= 5:
                        cv.p(bx + xx, by + yy, C("#c8a040") * (1.3 if (xx < 0 and yy < 0) else 0.9))
        cv.r(cx - 7, sb1 + 2, cx + 8, sb1 + 3, (60, 50, 30))
    elif kind == "laundromat":
        for yy in range(-3, 4):                                      # a round washer door as the logo
            for xx in range(-3, 4):
                d = xx * xx + yy * yy
                if d <= 12:
                    cv.p(ex + 5 + xx, ey + 4 + yy, C("#1890d0") if d > 6 else C("#80c8f0"))
    elif kind == "bar":                                              # pink martini glass
        glass = np.array([[1, 1, 1, 1, 1, 1, 1], [0, 1, 0, 0, 0, 1, 0], [0, 0, 1, 0, 1, 0, 0], [0, 0, 0, 1, 0, 0, 0],
                          [0, 0, 0, 1, 0, 0, 0], [0, 0, 1, 1, 1, 0, 0]], bool)
        stamp(cv, glass, ex + 2, ey + 1, "#ff40a0", "emi" if on else "alb", 1.4 if on else 0.4)
        if on:
            cv.p(ex + 6, ey + 2, C("#60ff60") * 1.4, layer="emi")
    elif kind == "noodle":                                           # bowl and chopsticks, paper lanterns
        cv.r(ex + 1, ey + 5, ex + 10, ey + 7, C("#fff0d8"))
        cv.r(ex + 2, ey + 7, ex + 9, ey + 8, C("#fff0d8") * 0.8)
        for k in range(4):
            cv.p(ex + 4 + k, ey + 4 - k, C("#c89040"))
        for lx in (l + 3, r - 7):
            cv.r(lx + 1, sb1, lx + 2, sb1 + 3, (30, 20, 20))
            cv.r(lx - 1, sb1 + 3, lx + 4, sb1 + 10, C("#ff4020") * 0.9, layer="alb")
            if on:
                E(cv, lx, sb1 + 4, lx + 3, sb1 + 9, "#ff6030", 1.0)
                cv.light(lx + 1, sb1 + 7, "#ff6030", 14, 0.5)
    elif kind == "deli":                                             # a fat sandwich
        cv.r(ex + 1, ey + 3, ex + 10, ey + 4, C("#d8a860"))
        cv.r(ex + 1, ey + 4, ex + 10, ey + 5, C("#60a040"))
        cv.r(ex + 1, ey + 5, ex + 10, ey + 6, C("#c04040"))
        cv.r(ex + 1, ey + 6, ex + 10, ey + 7, C("#d8a860"))
    elif kind == "barber":                                           # red and blue stripes on the ends
        for x in (l + 1, r - 4):
            for yy in range(sb0 + 1, sb1 - 1):
                cv.r(x, yy, x + 3, yy + 1, C("#c02020") if (yy + x) % 4 < 2 else C("#2040a0"))
    elif kind == "records":                                          # a vinyl disc
        for yy in range(-4, 5):
            for xx in range(-4, 5):
                d = xx * xx + yy * yy
                if d <= 18:
                    cv.p(ex + 5 + xx, ey + 4 + yy, C("#101010") if d > 2 else C("#ff60d0"))
                    if d in (9, 10) and xx < 0:
                        cv.p(ex + 5 + xx, ey + 4 + yy, C("#606060"))


def storefront(cv, cfg, P, x0, x1, gf_top, base, kind, stairs=False):
    rng = cv.rng
    base = C(base)
    inner_l, inner_r = x0 + 6, x1 - 6
    door_w = cfg.get("door_w", 16)
    if stairs:                                                   # the building's own door first, then the shop
        stair_door(cv, P, inner_l + 6, gf_top, base, door_w)
        inner_l += door_w + 16
        door_x = inner_r - door_w - 4
    else:
        door_x = inner_l + 4 if rng.random() < 0.5 else inner_r - door_w - 4
    light, word = SHOP[kind]
    sc = C(light)
    closed = kind in CLOSED_AT_NIGHT
    sb0, sb1 = gf_top + 2, gf_top + 14
    shop_sign(cv, rng, kind, word, inner_l, inner_r, sb0, sb1, lit=not closed)
    gy0, gy1 = sb1 + 4, m.WALK_TOP - 6
    lit = True
    for a, b in [(inner_l, door_x - 3), (door_x + door_w + 3, inner_r)]:
        if b - a < 8:
            continue
        cv.r(a - 1, gy0 - 1, b + 1, gy1 + 1, (24, 22, 22))
        lit = display(cv, rng, P, kind, a, b, gy0, gy1, sc)
        if closed:
            closed_for_the_night(cv, rng, kind, a, b, gy0, gy1)
            lit = False
        if lit:
            cv.light((a + b) / 2, m.WALK_TOP + 4, sc, 46, 0.8 if kind != "bar" else 0.5)
        cv.r(a, gy1, b, gy1 + 6, base * 0.7)                         # bulkhead
        cv.r(a, gy1, b, gy1 + 1, base * 1.2)
    # recessed door
    cv.r(door_x - 2, gy0 - 2, door_x + door_w + 2, m.WALK_TOP, (18, 14, 12))
    dcol = C(rng.choice(["#2a1e16", "#1e2a24", "#3a1a1a", "#1a1e2e"]))
    cv.r(door_x, gy0, door_x + door_w, m.WALK_TOP - 1, dcol)
    door_h = m.WALK_TOP - gy0
    if lit:
        cv.r(door_x + 3, gy0 + 3, door_x + door_w - 3, gy0 + int(door_h * 0.45), sc * 0.5, layer="emi")
        if kind in ("diner", "laundromat", "deli", "noodle"):
            text(cv, door_x + 4, gy0 + 6, "OPEN", C("#ff3050"))
    elif closed:
        cv.r(door_x + 3, gy0 + 3, door_x + door_w - 3, gy0 + int(door_h * 0.45), (10, 10, 14))
        cv.r(door_x + 5, gy0 + 8, door_x + door_w - 5, gy0 + 16, (200, 190, 160))      # CLOSED card
        for k in range(door_x + 7, door_x + door_w - 7, 2):
            cv.p(k, gy0 + 12, (120, 20, 20))
    else:
        cv.r(door_x + 3, gy0 + 3, door_x + door_w - 3, gy0 + int(door_h * 0.45), P["win_off"])
    cv.r(door_x + door_w - 5, gy0 + int(door_h * 0.6), door_x + door_w - 3, gy0 + int(door_h * 0.6) + 2, (190, 160, 90))
    if door_h > 50:
        cv.r(door_x + 3, gy0 + int(door_h * 0.52), door_x + door_w - 3, m.WALK_TOP - 5, dcol * 1.3)
        cv.r(door_x + 4, gy0 + int(door_h * 0.52) + 1, door_x + door_w - 4, m.WALK_TOP - 6, dcol * 0.85)
    cv.doors = getattr(cv, "doors", []) + [dict(x=int(door_x), y=int(gy0), w=int(door_w), h=int(m.WALK_TOP - 1 - gy0),
                                                lit=bool(lit), color=[int(v) for v in np.clip(sc if lit else C("#ffbe78"), 0, 255)])]
    cv.r(door_x - 3, m.WALK_TOP - 2, door_x + door_w + 3, m.WALK_TOP, base * 0.9)
    if kind == "barber":                                         # striped pole by the door (switched off)
        px = door_x - 8 if door_x - 8 > inner_l else door_x + door_w + 4
        for y in range(gy0 + 10, gy0 + 40):
            for xx in range(px, px + 4):
                stripe = ((y + xx) // 3) % 3
                cv.p(xx, y, C(["#ff3030", "#f0f0f0", "#3050ff"][stripe]) * (0.45 if closed else 1), layer="alb" if closed else "emi")
        cv.r(px - 1, gy0 + 8, px + 5, gy0 + 10, (180, 180, 190))
        cv.r(px - 1, gy0 + 40, px + 5, gy0 + 42, (180, 180, 190))
    # awning on some shops
    awn = P.get("awning")
    if awn is not None and kind in ("diner", "deli", "noodle", "barber") and rng.random() < 0.8:
        awn = C({"diner": "#a01050", "deli": "#1a6040", "noodle": "#b02010", "barber": "#203a8a"}[kind])
        a0, a1 = inner_l - 3, inner_r + 3
        ay = gf_top + 15
        for k in range(10):
            for xx in range(a0 - k // 3, a1 + k // 3):
                stripe = ((xx - a0) // 5) % 2
                cv.p(xx, ay + k, awn * (0.55 + 0.45 * stripe) * (1.05 - k * 0.04))
        for xx in range(a0 - 3, a1 + 3):
            cv.p(xx, ay + 10 + (xx % 4 == 0), awn * 0.4)
        cv.r(a0 - 3, ay + 11, a1 + 3, ay + 14, (0, 0, 0), 0.4)
        cv.wet[ay:ay + 10, max(0, a0):min(m.W, a1)] = 0.5
    return None


# ------------------------------------------------------------------ balconies, alley, manholes
def balcony(cv, x, y, ww):
    """Wrought-iron balcony under a window (y = the sill line)."""
    iron, hi = C("#1a1a1e"), C("#3a3a42")
    x0, x1 = x - 6, x + ww + 6
    solid(cv, x0, y + 2, x1, y + 4, iron)
    cv.r(x0, y + 2, x1, y + 3, hi)
    solid(cv, x0, y - 9, x1, y - 8, iron)                       # top rail
    for k in range(x0, x1 + 1, 3):
        solid(cv, k, y - 8, k + 1, y + 2, iron)
    for k in range(x0 + 1, x1 - 1, 6):                           # scrollwork
        cv.p(k + 1, y - 4, hi)
        cv.p(k + 2, y - 5, hi)
    for k in (x0 + 1, x1 - 3):                                   # brackets
        for j in range(5):
            cv.p(k + (j if k == x0 + 1 else -j) // 2, y + 4 + j, iron)


def line(cv, xa, ya, xb, yb, col, layer="alb", occ=True):
    n = int(max(abs(xb - xa), abs(yb - ya))) + 1
    for k in range(n + 1):
        t = k / max(1, n)
        x, y = int(round(xa + (xb - xa) * t)), int(round(ya + (yb - ya) * t))
        cv.p(x, y, col, layer=layer)
        if occ and 0 <= x < m.W and 0 <= y < m.H:
            cv.occ[y, x] = True


def alley(cv, P, x0, x1, top_l, top_r):
    """A wide alley running away from us, one-point perspective, out onto the next street."""
    rng = cv.rng
    cx = (x0 + x1) / 2
    vy = m.WALK_TOP - 92                     # eye height: the vanishing point
    S = 0.30                                 # how small the far end is
    def P_(x, y, s):                         # a point at mouth position (x, y) pushed back to scale s
        return cx + (x - cx) * s, vy + (y - vy) * s
    fx0, fy = P_(x0, m.WALK_TOP, S)
    fx1, _ = P_(x1, m.WALK_TOP, S)
    brick = C("#4e3a3e")
    # ---- the next street, seen through the far end
    sfar = S * 0.64
    gy = vy + (m.WALK_TOP - vy) * sfar        # far street's sidewalk line
    face_top = vy + (m.WALK_TOP - 420 - vy) * sfar
    for y in range(int(face_top), int(gy)):
        for x in range(int(fx0), int(fx1) + 1):
            v = 0.55 if (y % 2 == 0 or (x + (y // 2) * 2) % 5 == 0) else 0.7
            cv.p(x, y, C("#3a3040") * v)
    for wy in range(int(face_top) + 4, int(gy) - 14, 9):        # its windows, small and far
        for wx in range(int(fx0) + 2, int(fx1) - 3, 6):
            if rng.random() < 0.45:
                E(cv, wx, wy, wx + 3, wy + 5, rng.choice(ROOM_COLS), 0.6)
            else:
                cv.r(wx, wy, wx + 3, wy + 5, P["win_off"])
    sx = int(fx0) + 4                                           # a late shop at street level, lights low
    for x in range(sx, int(fx1) - 4):
        k = 0.12 if (x - sx) % 7 == 6 else 0.32                   # glass panes with dark mullions
        E(cv, x, gy - 11, x + 1, gy - 3, "#ffb060", k)
    E(cv, sx + 2, gy - 14, int(fx1) - 6, gy - 13, "#2ae0ff", 0.55)
    cv.light((fx0 + fx1) / 2, gy - 6, "#ffb060", 22, 0.3)
    # the next street: far sidewalk, kerb, asphalt with a dashed centre line, near kerb, then our side
    road0, road1 = int(gy) + 2, int(fy) - 2
    for y in range(int(gy), int(fy)):
        for x in range(int(fx0), int(fx1) + 1):
            if y < road0 or y >= road1:                            # sidewalks: pale concrete slabs
                col = C("#6a6676") * (0.75 + 0.1 * ((x // 4 + y) % 2))
            else:                                                  # asphalt, much darker and glossy
                col = C("#121218") * (0.85 + 0.15 * ((x + y) % 2))
            cv.p(x, y, col)
        if road0 <= y < road1:
            cv.wet[y, max(0, int(fx0)):int(fx1) + 1] = 1.0
    for x in range(int(fx0), int(fx1) + 1):                        # kerb edges
        cv.p(x, road0 - 1, C("#9a96a6"))
        cv.p(x, road1, C("#9a96a6"))
    my = (road0 + road1) // 2
    for x in range(int(fx0) + 1, int(fx1), 6):                     # centre line
        cv.r(x, my, x + 3, my + 1, C("#d8b040"))
    # a car going by over there: lights smeared on the wet asphalt
    E(cv, int(fx0) + 5, road1 - 3, int(fx0) + 7, road1 - 1, "#ff3040", 1.4)
    cv.light(int(fx0) + 6, road1 - 1, "#ff3040", 10, 0.6)
    lx = int(fx1) - 8                                           # a street lamp over there
    line(cv, lx, gy, lx, gy - 28, (40, 40, 48))
    E(cv, lx - 2, gy - 30, lx + 2, gy - 28, "#60e0ff", 1.5)
    cv.light(lx, gy - 26, "#60e0ff", 26, 0.9)
    cv.occ[max(0, int(face_top)):int(fy) + 1, max(0, int(fx0)):int(fx1) + 1] = True
    # ---- side walls (the sides of the two buildings), bricks in perspective
    for side, xe, fxe, tp in ((0, x0, fx0, top_l), (1, x1, fx1, top_r)):
        for x in range(int(min(xe, fxe)), int(max(xe, fxe)) + 1):
            t = (x - xe) / (fxe - xe) if fxe != xe else 1
            sc = 1 / (1 + t * (1 / S - 1))                       # depth scale along the wall
            sc = 1 - t * (1 - S)
            ytop = vy + (tp - vy) * sc
            ybot = vy + (m.WALK_TOP - vy) * sc
            depth = 1 / sc
            for y in range(int(ytop), int(ybot) + 1):
                hm = vy + (y - vy) / sc                         # height on the wall at the mouth
                row = int((m.WALK_TOP - hm) // 6)
                joint = int((depth * 22 + (row % 2) * 0.5 * 22 / 2) * 1) % 22 == 0
                mortar = (int(m.WALK_TOP - hm) % 6 == 0) or joint
                shade = (0.62 if side == 0 else 0.48) * (0.55 + 0.45 * sc)
                cv.p(x, y, brick * (0.6 if mortar else 1.0) * shade)
                cv.occ[y, x] = True if 0 <= x < m.W and 0 <= y < m.H else False
    # ---- the alley floor: wet cobbles running away, a gutter down the middle
    for y in range(int(fy), m.WALK_TOP):
        sc = (y - vy) / (m.WALK_TOP - vy)
        a_ = cx + (x0 - cx) * sc
        b_ = cx + (x1 - cx) * sc
        depth = 1 / sc
        for x in range(int(a_), int(b_) + 1):
            xm = cx + (x - cx) / sc
            cob = ((int(xm) // 7) + int(depth * 9)) % 2
            v = 0.55 + 0.2 * cob
            if abs(xm - cx) < 3:
                v = 0.35
            cv.p(x, y, C("#4a4656") * v * (0.6 + 0.4 * sc))
            if 0 <= x < m.W:
                cv.occ[y, x] = True
        cv.wet[y, max(0, int(a_)):min(m.W, int(b_) + 1)] = 0.85
    # ---- things along the walls
    def wall_pt(side, s, hm):
        xe = x0 if side == 0 else x1
        return cx + (xe - cx) * s, vy + (hm - vy) * s
    iron = C("#1a1a20")
    # fire escape on the left wall: landings, railings, ladders
    for hm in (m.WALK_TOP - 150, m.WALK_TOP - 230, m.WALK_TOP - 310):
        for s0, s1 in ((0.85, 0.5),):
            a0 = wall_pt(0, s0, hm); a1 = wall_pt(0, s1, hm)
            o0 = (a0[0] + 16 * s0, a0[1]); o1 = (a1[0] + 16 * s1, a1[1])
            line(cv, *a0, *a1, iron); line(cv, *o0, *o1, iron); line(cv, *a0, *o0, iron); line(cv, *a1, *o1, iron)
            r0 = (o0[0], o0[1] - 14 * s0); r1 = (o1[0], o1[1] - 14 * s1)
            line(cv, *r0, *r1, iron)
            for k in range(6):
                t = k / 5
                xa, ya = o0[0] + (o1[0] - o0[0]) * t, o0[1] + (o1[1] - o0[1]) * t
                line(cv, xa, ya, xa, ya - 14 * (s0 + (s1 - s0) * t), iron)
            b0 = wall_pt(0, 0.62, hm + 80)
            line(cv, a1[0] + 4, a1[1], b0[0] + 6, b0[1], iron)       # ladder down
    # a back door on the right wall under a bare bulb
    d0 = wall_pt(1, 0.72, m.WALK_TOP); d1 = wall_pt(1, 0.6, m.WALK_TOP)
    t0 = wall_pt(1, 0.72, m.WALK_TOP - 80); t1 = wall_pt(1, 0.6, m.WALK_TOP - 80)
    for x in range(int(min(d0[0], d1[0])), int(max(d0[0], d1[0])) + 1):
        t = (x - d0[0]) / (d1[0] - d0[0]) if d1[0] != d0[0] else 0
        ya = t0[1] + (t1[1] - t0[1]) * t
        yb = d0[1] + (d1[1] - d0[1]) * t
        cv.r(x, ya, x + 1, yb, (34, 26, 22))
    bx, by = wall_pt(1, 0.66, m.WALK_TOP - 96)
    E(cv, bx - 1, by - 1, bx + 2, by + 2, "#ffe0a0", 1.8)
    cv.light(bx, by + 4, "#ffd090", 70, 1.5)
    cv.cones.append((bx, by, m.WALK_TOP, 0.5, C("#ffd090"), 0.45))
    # pipes running along the right wall
    for hm in (m.WALK_TOP - 120, m.WALK_TOP - 128):
        line(cv, *wall_pt(1, 1.0, hm), *wall_pt(1, S, hm), (60, 62, 70))
    # dumpster and bags near the mouth, a cat on the lid
    # clotheslines and wires across the gap
    for k_, hm in enumerate((m.WALK_TOP - 200, m.WALK_TOP - 270)):
        s_ = 0.7 - 0.15 * k_
        a = wall_pt(0, s_, hm); b = wall_pt(1, s_, hm)
        n = int(b[0] - a[0])
        for k in range(n):
            sag = 5 * s_ * math.sin(math.pi * k / max(1, n))
            cv.p(a[0] + k, a[1] + sag, (24, 24, 30))
            if k_ == 0 and k % 9 == 4 and 4 < k < n - 6:
                cv.r(a[0] + k, a[1] + sag + 1, a[0] + k + 5, a[1] + sag + 9,
                     rng.choice(["#c0c0c8", "#902030", "#304a80", "#c8a040"]))
    # ---- graffiti sprayed on both walls, mapped onto the bricks in perspective
    K = 60.0                                                     # texture pixels per unit of depth (1/s - 1)
    def spray(side, word, u0, hm_base, size, fill, edge):
        tw = len(word) * 4 * size + 4
        th = 5 * size + 4 + 8
        fillm = np.zeros((th, tw), bool)
        for i, ch in enumerate(word):
            g = FONT.get(ch, [])
            for r_, row in enumerate(g):
                for c_, v_ in enumerate(row):
                    if v_ == "1":
                        ox = 2 + i * 4 * size + c_ * size + int(rng.integers(-1, 2) * (r_ == 0))
                        oy = 2 + r_ * size + (i % 2)                 # letters bob up and down
                        fillm[oy:oy + size, ox:ox + size] = True
        out_m = np.zeros_like(fillm)                              # outline: the fill grown by one pixel
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                out_m |= np.roll(np.roll(fillm, dy, 0), dx, 1)
        for x in rng.integers(2, tw - 2, 4):                      # drips
            ys = np.nonzero(fillm[:, x])[0]
            if len(ys):
                out_m[ys[-1]:ys[-1] + int(rng.integers(3, 8)), x] = True
        xe = x0 if side == 0 else x1
        lo, hi = sorted((xe, cx + (xe - cx) * S))
        for x in range(int(lo), int(hi) + 1):
            s = (x - cx) / (xe - cx)
            if not (S <= s <= 1):
                continue
            u = int((1 / s - 1) * K - u0)
            if not 0 <= u < tw:
                continue
            if side == 1:                                         # right wall reads from the far end toward us
                u = tw - 1 - u
            for v in range(th):
                if not out_m[v, u]:
                    continue
                hm = hm_base - (th - v)
                y = int(round(vy + (hm - vy) * s))
                col = fill if fillm[v, u] else edge
                cv.p(x, y, C(col) * (0.55 + 0.45 * s), 0.85)
    spray(0, "NOIR", 6, m.WALK_TOP - 70, 6, "#e83a8a", "#101018")   # high and big, clear of the dumpster
    spray(1, "KING", 4, m.WALK_TOP - 14, 3, "#f0c030", "#2a1a40")
    spray(1, "SOUL", 72, m.WALK_TOP - 8, 2, "#d0d0e0", "#c02040")

    # ---- junk along the alley, drawn far to near so the near things overlap
    def at(xm, s):                                              # floor point under mouth position xm, depth s
        return cx + (xm - cx) * s, vy + (m.WALK_TOP - vy) * s
    def box(xm, s, w, h, col, lid=None):
        x_, y_ = at(xm, s)
        w_, h_ = w * s, h * s
        cv.r(x_, y_ - h_, x_ + w_, y_, C(col) * 0.85)
        cv.r(x_, y_ - h_, x_ + w_, y_ - h_ + max(1, h_ * 0.12), C(lid or col) * 1.2)   # lit top edge
        cv.r(x_ + w_ - max(1, w_ * 0.15), y_ - h_, x_ + w_, y_, C(col) * 0.55)         # shaded side
        return x_, y_, w_, h_
    box(x1 - 60, 0.42, 52, 40, "#284a78", "#3a5e90")               # a blue dumpster at the far end
    x_, y_ = at(x0 + 6, 0.55)                                   # an old fridge dumped against the left wall
    cv.r(x_, y_ - 40 * 0.55, x_ + 9, y_, (150, 140, 120))
    cv.r(x_ + 1, y_ - 40 * 0.55 + 7, x_ + 8, y_ - 40 * 0.55 + 8, (96, 90, 78))
    cv.r(x_ + 7, y_ - 40 * 0.55 + 2, x_ + 8, y_ - 40 * 0.55 + 6, (80, 76, 66))
    cv.r(x_ + 7, y_ - 40 * 0.55 + 10, x_ + 8, y_ - 40 * 0.55 + 16, (80, 76, 66))
    # the dumpster stands at the mouth, in front of everything else in the alley
    dx0 = x0 + 8                                                # a big green dumpster, lid half open
    G = (50, 96, 66)
    cv.r(dx0, m.WALK_TOP - 46, dx0 + 56, m.WALK_TOP - 6, G)
    for k in range(dx0 + 6, dx0 + 54, 10):                     # pressed ribs
        cv.r(k, m.WALK_TOP - 44, k + 2, m.WALK_TOP - 8, (40, 78, 54))
    cv.r(dx0, m.WALK_TOP - 46, dx0 + 3, m.WALK_TOP - 6, (74, 128, 92))
    cv.r(dx0 - 2, m.WALK_TOP - 51, dx0 + 58, m.WALK_TOP - 46, (40, 74, 52))      # lid
    cv.r(dx0 + 30, m.WALK_TOP - 60, dx0 + 58, m.WALK_TOP - 51, (34, 64, 46))     # the open half, propped up
    cv.r(dx0 + 4, m.WALK_TOP - 30, dx0 + 22, m.WALK_TOP - 22, (220, 210, 190))  # a faded hauler's plate
    cv.r(dx0 + 6, m.WALK_TOP - 28, dx0 + 20, m.WALK_TOP - 27, (60, 60, 60))
    cv.r(dx0 + 32, m.WALK_TOP - 54, dx0 + 42, m.WALK_TOP - 50, (18, 18, 24))     # a bag poking out
    for k in (dx0 + 3, dx0 + 49):
        cv.r(k, m.WALK_TOP - 6, k + 5, m.WALK_TOP - 1, (20, 20, 20))           # castors
    cv.r(dx0 + 12, m.WALK_TOP - 57, dx0 + 20, m.WALK_TOP - 51, INK)             # the cat on the lid
    cv.r(dx0 + 17, m.WALK_TOP - 61, dx0 + 21, m.WALK_TOP - 56, INK)
    cv.r(dx0 + 11, m.WALK_TOP - 53, dx0 + 12, m.WALK_TOP - 49, INK)
    cv.p(dx0 + 19, m.WALK_TOP - 59, (200, 230, 80), layer="emi")
    return dict(x0=int(x0), x1=int(x1), far_x0=int(fx0), far_x1=int(fx1), far_y=int(fy))


def manhole(cv, mx, my, road):
    """A solid cast-iron cover, dark and wet, with a faint raised pattern and a few small vent holes."""
    for y in range(-6, 7):
        for x in range(-18, 19):
            d = (x / 18) ** 2 + (y / 6) ** 2
            if d <= 1:
                if d > 0.78:
                    col = C("#46464f")                               # rim, a touch lighter than the lid
                elif (x + 2 * y) % 6 == 0 and (x - 2 * y) % 6 == 0:
                    col = C("#383842")                               # little raised studs
                else:
                    col = C("#2a2a32")                               # the lid itself, solid iron
                cv.p(mx + x, my + y, col)
                k = 0.22 if d > 0.78 else (0.15 if col[0] > 50 else 0.10)   # the night sky sheen on wet iron
                cv.p(mx + x, my + y, C("#9080b8") * k, layer="emi")
                cv.wet[my + y, mx + x] = 0.35
    for x in (-7, -1, 5):                                        # vent holes, a faint warm glow from below
        cv.r(mx + x, my - 1, mx + x + 2, my + 1, (0, 0, 0))
        cv.r(mx + x, my - 1, mx + x + 2, my + 1, (70, 34, 20), layer="emi")
    cv.r(mx - 12, my - 6, mx + 12, my - 5, (92, 92, 104))          # far edge catches a little light
    cv.light(mx, my - 4, "#ff9060", 14, 0.2)


# ------------------------------------------------------------------ kerb props, at true size
def hydrant(cv, x):
    """A cast-iron fire hydrant, about 0.75 m tall (32 px next to the 80 px detective)."""
    red = C("#8a1a14")
    y = m.CURB_TOP - 4
    def band(y0, y1, half, k=1.0):
        for yy in range(y0, y1):
            for xx in range(-half, half + 1):
                lit = 1.0 + 0.45 * (xx < -half + 2) - 0.35 * (xx > half - 2)
                cv.p(x + xx, yy, red * k * lit)
    band(y - 3, y, 8, 0.55)                                      # flange bolted to the pavement
    for bx in (-6, -2, 2, 6):
        cv.p(x + bx, y - 2, red * 0.3)
    band(y - 24, y - 3, 5)                                       # barrel
    band(y - 26, y - 24, 7, 0.8)                                 # top flange
    band(y - 31, y - 26, 4, 0.95)                                # bonnet
    band(y - 33, y - 31, 2, 0.7)                                 # operating nut
    for sx in (-1, 1):                                           # side outlets with caps and chains
        x0 = x + (6 if sx > 0 else -10)
        cv.r(x0, y - 18, x0 + 5, y - 12, red * (0.9 if sx < 0 else 0.6))
        cv.r(x0 + (4 if sx > 0 else 0), y - 19, x0 + (5 if sx > 0 else 1), y - 11, red * 0.45)
        for k in range(5):
            cv.p(x0 + 2 + sx * (k // 2), y - 11 + k, (60, 56, 52))
    cv.r(x - 3, y - 16, x + 4, y - 11, red * 0.7)                # front outlet
    cv.r(x - 2, y - 15, x + 3, y - 12, red * 0.5)
    cv.occ[y - 33:y, x - 10:x + 11] = True


def trash_can(cv, x):
    """A dented city trash can with a lid, about 1 m tall (40 px)."""
    mtl = C("#7a7e86")
    y = m.CURB_TOP - 5
    for k in range(38):
        half = 11 - k // 19
        for xx in range(-half, half + 1):
            lit = 1.0 + 0.5 * (xx < -half + 3) - 0.4 * (xx > half - 3)
            rib = 0.7 if k in (6, 7, 20, 21, 33) else 1.0
            dent = 0.8 if (xx in (3, 4) and 12 < k < 18) else 1.0
            cv.p(x + xx, y - k, mtl * lit * rib * dent)
            cv.p(x + xx, y - k, C("#8090b0") * 0.10 * lit, layer="emi")   # wet galvanised sheen, reads even in the dark
    cv.r(x - 12, y - 41, x + 13, y - 37, mtl * 1.25)             # lid
    cv.r(x - 11, y - 42, x + 12, y - 41, mtl * 1.5)
    cv.r(x - 3, y - 45, x + 4, y - 42, mtl * 0.9)                 # handle
    cv.r(x - 2, y - 44, x + 3, y - 43, mtl * 0.4)
    cv.r(x + 5, y - 41, x + 14, y - 38, (190, 180, 160))          # a newspaper pushed under the lid
    cv.r(x - 13, y - 1, x + 14, y + 1, (10, 10, 12), 0.5)         # shadow at the foot
    cv.occ[y - 45:y, x - 13:x + 15] = True


# ------------------------------------------------------------------ bus stop + bus
BUS_STOP_X = 790          # left edge of the shelter, in world pixels
BUS_STOP_W = 128          # shelter width: room for a crowd and for the bus's two doors


def bus_stop_back(cv, x):
    """The parts of the stop that stand behind people: glass, a route map, the lit ad panel and benches."""
    W_ = BUS_STOP_W
    y_top = m.WALK_TOP - 34
    ad = x + W_ - 18
    cv.r(x + 2, y_top, ad, m.CURB_TOP - 30, (20, 26, 34), 0.5)             # back wall: dark glass
    for gx in range(x + 2 + 30, ad - 4, 30):                               # glass panel joints
        cv.r(gx, y_top, gx + 1, m.CURB_TOP - 30, (50, 56, 66))
    E(cv, x + 8, y_top + 6, x + 24, y_top + 18, "#e0e8f0", 0.35)            # route map, lit from the roof
    for k in range(3):
        E(cv, x + 10, y_top + 8 + k * 3, x + 22, y_top + 9 + k * 3, ["#ff4060", "#40a0ff", "#ffd040"][k], 0.6)
    cv.r(ad, y_top, ad + 18, m.CURB_TOP - 26, (30, 30, 36))               # the lightbox at the right end
    E(cv, ad + 2, y_top + 3, ad + 16, m.CURB_TOP - 29, "#f0d8ff", 0.75)
    E(cv, ad + 4, y_top + 8, ad + 14, y_top + 22, "#ff2aa0", 0.9)            # the poster: a face in pink
    E(cv, ad + 6, y_top + 11, ad + 12, y_top + 18, "#2a0a20", 1.0)
    E(cv, ad + 4, y_top + 28, ad + 14, y_top + 31, "#202030", 1.0)
    cv.light(ad + 9, m.WALK_TOP + 6, "#f0c8ff", 34, 0.7)
    for b0, b1 in ((x + 6, x + 50), (x + 60, ad - 6)):                      # two benches
        cv.r(b0, m.CURB_TOP - 30, b1, m.CURB_TOP - 27, (90, 70, 50))
        cv.r(b0, m.CURB_TOP - 27, b1, m.CURB_TOP - 26, (40, 30, 24))
        for lx in (b0 + 2, b1 - 4):
            cv.r(lx, m.CURB_TOP - 26, lx + 2, m.CURB_TOP - 18, (30, 30, 34))


def bus_stop_front(cv, x):
    """Roof, posts and the sign: they stand in front of the people waiting."""
    W_ = BUS_STOP_W
    roof_y = m.WALK_TOP - 44
    cv.r(x - 4, roof_y, x + W_ + 4, roof_y + 4, (60, 64, 74))
    cv.r(x - 4, roof_y, x + W_ + 4, roof_y + 1, (120, 124, 136))
    E(cv, x + 4, roof_y + 4, x + W_ - 4, roof_y + 5, "#d0f0ff", 0.8)        # strip light under the roof
    for k in (0.3, 0.7):
        cv.cones.append((x + W_ * k, roof_y + 5, m.CURB_TOP, 0.35, C("#d0f0ff"), 0.22))
    for px in (x - 2, x + W_ // 2 - 1, x + W_):
        cv.r(px, roof_y + 4, px + 2, m.CURB_TOP - 1, (50, 54, 62))
        cv.r(px, roof_y + 4, px + 1, m.CURB_TOP - 1, (100, 104, 116))
    sx = x - 12                                                            # the bus stop sign
    cv.r(sx, roof_y - 16, sx + 2, m.CURB_TOP - 1, (60, 62, 70))
    cv.r(sx - 6, roof_y - 26, sx + 8, roof_y - 12, (230, 230, 220))
    cv.r(sx - 5, roof_y - 25, sx + 7, roof_y - 22, (200, 30, 40))
    text(cv, sx - 5, roof_y - 20, "BUS", C("#102060") * 0 + C("#202020"))
    for k in range(sx - 4, sx + 7):                                       # little bus pictogram
        cv.p(k, roof_y - 16, (30, 60, 140))
    cv.r(sx - 4, roof_y - 18, sx + 7, roof_y - 15, (30, 60, 140))


def bus_sprite():
    """A city bus driving left in the kerb lane, seen from the road side (its doors face the kerb). Two frames: driving, and kneeling at the stop. Returns RGBA, front-door and rear-door centres."""
    W_, H_ = 240, 84
    out = np.zeros((H_, W_ * 2, 4), np.uint8)
    for f in range(2):
        img = np.zeros((H_, W_, 3))
        a = np.zeros((H_, W_))
        def R(x0, y0, x1, y1, col):
            img[y0:y1, x0:x1] = C(col) if isinstance(col, str) else col
            a[y0:y1, x0:x1] = 255
        R(2, 6, W_ - 2, 70, "#1c4250")                                   # body, two-tone
        R(2, 6, W_ - 2, 12, "#14303a")
        R(2, 42, W_ - 2, 46, "#c8b890")
        R(0, 10, 2, 68, "#1c4250")
        img[6, 2:W_ - 2] = C("#ff60b0") * 0.7 + img[6, 2:W_ - 2] * 0.3       # neon rim like the cars
        R(4, 14, 20, 40, (40, 70, 90))                                    # windscreen
        img[15:39, 5:19] += np.linspace(30, 0, 24)[:, None, None]
        R(6, 8, 62, 14, (20, 14, 6))                                      # destination sign
        for i, ch in enumerate("12 HARBR"):
            g = FONT.get(ch)
            if g:
                for r_, row in enumerate(g):
                    for c_, v_ in enumerate(row):
                        if v_ == "1":
                            img[8 + r_, 8 + i * 6 + c_ * 1] = C("#ffb020")
        for wx in range(52, W_ - 12, 24):                                 # passenger windows, lit inside
            R(wx, 16, wx + 20, 38, (255, 214, 160))
            img[16:38, wx:wx + 20] *= np.linspace(0.75, 0.55, 22)[:, None, None]
            if (wx // 24) % 3 != 1:                                       # heads and shoulders
                hx = wx + 6 + (wx * 7) % 8
                R(hx, 26, hx + 7, 38, (12, 10, 12))
                R(hx + 1, 21, hx + 6, 27, (12, 10, 12))
        # the doors are on the kerb side, away from us: this side is driver's window and panels
        R(24, 16, 46, 38, (40, 70, 90))                                   # driver's side window
        img[16:38, 24:46] += np.linspace(24, 0, 22)[:, None, None]
        R(32, 24, 38, 38, (12, 10, 12))                                   # the driver
        R(33, 19, 37, 25, (12, 10, 12))
        for px in range(6, W_ - 6, 40):                                   # panel seams under the windows
            img[46:68, px] = img[46:68, px] * 0.7
        R(64, 50, 140, 66, "#e8e0d0")                                     # ad on the side
        R(66, 52, 96, 64, "#c02838")
        for i, ch in enumerate("CASEFILE"):
            g = FONT.get(ch)
            if g:
                for r_, row in enumerate(g):
                    for c_, v_ in enumerate(row):
                        if v_ == "1":
                            img[55 + r_, 99 + i * 5 + c_] = C("#202020")
        R(0, 54, 4, 60, (255, 250, 220))                                  # headlight
        R(W_ - 4, 50, W_, 58, (255, 40, 50))                              # tail light
        for wcx in (44, 200):                                             # wheels in their arches
            for y in range(56, 84):
                for x in range(wcx - 14, wcx + 15):
                    d = ((x - wcx) ** 2 + (y - 72) ** 2) ** 0.5
                    if d <= 14 and y >= 58:
                        img[y, x] = (8, 8, 10)
                        a[y, x] = 255
                    if d <= 10:
                        img[y, x] = (24, 24, 28) if d > 4 else (90, 90, 96)
                        a[y, x] = 255
        img[70:72, 2:W_ - 2] = np.where(a[70:72, 2:W_ - 2, None] > 0, img[70:72, 2:W_ - 2], (14, 14, 16))
        a[70:72, 2:W_ - 2] = 255
        if f == 1:                                                        # kneeling: body drops 2 px onto the axles
            body, ba = img[0:56].copy(), a[0:56].copy()
            img[2:58] = np.where(ba[:, :, None] > 0, body, img[2:58]); a[2:58] = np.maximum(ba, a[2:58])
            img[0:2] = 0; a[0:2] = 0
        out[:, f * W_:(f + 1) * W_, :3] = np.clip(img, 0, 255)
        out[:, f * W_:(f + 1) * W_, 3] = a
    return out, 34, 160
