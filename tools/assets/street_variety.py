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
    if kind == "picture":
        px = gx0 + rng.integers(1, max(2, w - 7))
        E(cv, px, gy0 + 4, px + 6, gy0 + 9, wc, 0.4)
        E(cv, px + 1, gy0 + 5, px + 5, gy0 + 8, rng.choice(ROOM_COLS), 0.5)
    elif kind == "lamp":                                         # bare bulb on a cord
        lx = gx0 + rng.integers(2, max(3, w - 3))
        E(cv, lx, gy0, lx + 1, gy0 + h // 3, INK)
        E(cv, lx - 1, gy0 + h // 3, lx + 2, gy0 + h // 3 + 2, "#fff0c0", 1.6)
    elif kind == "sit":                                          # someone at a table
        sx = gx0 + rng.integers(1, max(2, w - 9))
        E(cv, sx + 1, floor - 9, sx + 5, floor - 2, INK)              # body
        E(cv, sx + 2, floor - 12, sx + 4, floor - 9, INK)             # head
        E(cv, sx + 5, floor - 5, sx + 10, floor - 4, INK)             # table top
        E(cv, sx + 8, floor - 4, sx + 9, floor, INK)
    elif kind == "two":                                          # two people talking
        for sx in (gx0 + 2, gx1 - 6):
            if sx + 4 <= gx1:
                E(cv, sx, floor - 13, sx + 4, floor, INK)
                E(cv, sx + 1, floor - 16, sx + 3, floor - 13, INK)
    elif kind == "tv":                                           # blue flicker from a set in the corner
        cv.emi[gy0:gy1, gx0:gx1] *= 0.35
        tx = gx0 + 1 if rng.random() < 0.5 else gx1 - 6
        E(cv, tx, floor - 5, tx + 5, floor, "#a0c8ff", 1.6)
        for y in range(gy0, gy1):
            cv.emi[y, gx0:gx1] += C("#4070c0") * 0.25 * (1 - abs(y - floor) / h)
        E(cv, gx0 + 1, floor - 4, gx1 - 1, floor, INK)                # couch back
        E(cv, cx - 1, floor - 8, cx + 2, floor - 4, INK)              # a head on the couch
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
        sx = gx0 + rng.integers(1, max(2, w - 5))
        E(cv, sx, gy0 + 6, sx + 5, gy1, INK)
        E(cv, sx + 1, gy0 + 2, sx + 4, gy0 + 6, INK)
        if rng.random() < 0.5:                                    # cigarette ember
            cv.p(sx + 5, gy0 + 7, (255, 120, 40), layer="emi")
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
    if style == "loft":                                          # factory grid
        for xx in range(gx0 + 5, gx1, 6):
            cv.r(xx, gy0, xx + 1, gy1, (30, 30, 34))
            cv.emi[gy0:gy1, xx] *= 0.1
        for yy in range(gy0 + 5, gy1, 6):
            cv.r(gx0, yy, gx1, yy + 1, (30, 30, 34))
            cv.emi[yy, gx0:gx1] *= 0.1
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
            for k in range(0, ww, 24):
                window(cv, P, x0 + 6 + k, y, min(24, ww - k), 18, base, rng.random() < lit_p, style, rng)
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
        for x in range(a + 3, b - 3, 9):                              # stools + customers
            E(cv, x, floor - 4, x + 5, floor - 3, INK)
            E(cv, x + 2, floor - 3, x + 3, gy1, INK)
            if rng.random() < 0.55:
                E(cv, x, floor - 18, x + 5, floor - 4, INK)
                E(cv, x + 1, floor - 22, x + 4, floor - 18, INK)
                if rng.random() < 0.5:
                    E(cv, x - 1, floor - 25, x + 6, floor - 23, INK)  # hat brim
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
        for x in range(a + 1, b - 9, 11):                             # washers
            E(cv, x, floor - 14, x + 10, floor, "#e8f0f4", 0.9)
            E(cv, x + 2, floor - 11, x + 8, floor - 3, "#203040", 1.0)
            E(cv, x + 3, floor - 10, x + 7, floor - 4, "#5090c0", 0.9)
            E(cv, x + 2, floor - 13, x + 4, floor - 12, "#30e060", 1.4)
        for x in range(a + 3, b - 6, 16):                             # tube lights
            E(cv, x, gy0 + 1, x + 10, gy0 + 2, "#ffffff", 1.6)
        sx = a + rng.integers(2, max(3, w - 8))                       # someone waiting, reading
        E(cv, sx, floor - 32, sx + 6, floor - 14, INK)
        E(cv, sx + 1, floor - 37, sx + 5, floor - 32, INK)
        E(cv, sx + 4, floor - 28, sx + 9, floor - 24, "#e0e0d0", 0.7)
    elif kind == "bar":
        for x in range(a + 2, b - 6, 9):                              # bottles on the back bar
            E(cv, x, gy0 + 10, x + 2, gy0 + 18, rng.choice(["#60a040", "#c08030", "#c0c0d0"]), 0.6)
        E(cv, a, gy0 + 19, b, gy0 + 20, "#40101a")
        E(cv, a, floor - 12, b, floor - 9, "#3a1810", 0.9)
        for x in range(a + 4, b - 4, 12):
            if rng.random() < 0.7:
                E(cv, x, floor - 24, x + 6, floor - 9, INK)
                E(cv, x + 1, floor - 29, x + 5, floor - 24, INK)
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


def storefront(cv, cfg, P, x0, x1, gf_top, base, kind):
    rng = cv.rng
    base = C(base)
    inner_l, inner_r = x0 + 6, x1 - 6
    door_w = cfg.get("door_w", 16)
    door_x = inner_l + 4 if rng.random() < 0.5 else inner_r - door_w - 4
    light, word = SHOP[kind]
    sc = C(light)
    # sign board with the shop's name in neon (or painted, for the shut shop)
    sb0, sb1 = gf_top + 2, gf_top + 14
    cv.r(inner_l, sb0, inner_r, sb1, base * 0.45)
    cv.r(inner_l, sb0, inner_r, sb0 + 1, base * 1.2)
    neon = C(cfg.get("board_neon") or "#ffe02a")
    tw = len(word) * 4 * 2 - 2
    tx = (inner_l + inner_r) // 2 - tw // 2
    if kind == "shuttered":
        for i, ch in enumerate(word):
            g = FONT.get(ch, [])
            for r, row in enumerate(g):
                for c, v in enumerate(row):
                    if v == "1" and rng.random() < 0.8:
                        cv.r(tx + i * 8 + c * 2, sb0 + 2 + r * 2, tx + i * 8 + c * 2 + 2, sb0 + 4 + r * 2, C("#c8b890") * 0.6)
    else:
        text(cv, tx, sb0 + 2, word, neon, 2)
        cv.light((inner_l + inner_r) / 2, sb1, neon, 40, 0.6)
    gy0, gy1 = sb1 + 4, m.WALK_TOP - 6
    lit = True
    for a, b in [(inner_l, door_x - 3), (door_x + door_w + 3, inner_r)]:
        if b - a < 8:
            continue
        cv.r(a - 1, gy0 - 1, b + 1, gy1 + 1, (24, 22, 22))
        lit = display(cv, rng, P, kind, a, b, gy0, gy1, sc)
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
        if kind in ("diner", "laundromat", "deli", "barber", "records", "noodle"):
            text(cv, door_x + 4, gy0 + 6, "OPEN", C("#ff3050"))
    else:
        cv.r(door_x + 3, gy0 + 3, door_x + door_w - 3, gy0 + int(door_h * 0.45), P["win_off"])
    cv.r(door_x + door_w - 5, gy0 + int(door_h * 0.6), door_x + door_w - 3, gy0 + int(door_h * 0.6) + 2, (190, 160, 90))
    if door_h > 50:
        cv.r(door_x + 3, gy0 + int(door_h * 0.52), door_x + door_w - 3, m.WALK_TOP - 5, dcol * 1.3)
        cv.r(door_x + 4, gy0 + int(door_h * 0.52) + 1, door_x + door_w - 4, m.WALK_TOP - 6, dcol * 0.85)
    cv.doors = getattr(cv, "doors", []) + [dict(x=int(door_x), y=int(gy0), w=int(door_w), h=int(m.WALK_TOP - 1 - gy0),
                                                lit=bool(lit), color=[int(v) for v in np.clip(sc if lit else C("#ffbe78"), 0, 255)])]
    cv.r(door_x - 3, m.WALK_TOP - 2, door_x + door_w + 3, m.WALK_TOP, base * 0.9)
    if kind == "barber":                                         # striped pole by the door
        px = door_x - 8 if door_x - 8 > inner_l else door_x + door_w + 4
        for y in range(gy0 + 10, gy0 + 40):
            for xx in range(px, px + 4):
                stripe = ((y + xx) // 3) % 3
                cv.p(xx, y, ["#ff3030", "#f0f0f0", "#3050ff"][stripe], layer="emi")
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


def alley(cv, P, x0, x1, top):
    """A narrow alley between two buildings, receding to a back wall."""
    rng = cv.rng
    w = x1 - x0
    back_y = m.WALK_TOP - 40                                     # where the alley floor meets the back wall
    vx0, vx1 = x0 + 9, x1 - 9                                     # back wall edges (perspective)
    back_top = top
    # side walls: dark brick wedges converging to the back
    for y in range(back_top, m.WALK_TOP):
        t = 1.0 if y < back_y else 1 - (y - back_y) / (m.WALK_TOP - back_y)
        lw = int(9 * t)
        for xx in range(x0, x0 + lw):
            shade = 0.55 + 0.15 * (((y // 4) + (xx // 6)) % 2) if y % 4 else 0.4
            cv.p(xx, y, C("#5a4044") * shade)
        for xx in range(x1 - lw, x1):
            shade = 0.45 + 0.12 * (((y // 4) + (xx // 6)) % 2) if y % 4 else 0.32
            cv.p(xx, y, C("#5a4044") * shade)
        cv.p(x0, y, (90, 80, 96))                                # corner highlights
        cv.p(x1 - 1, y, (70, 62, 76))
    # back wall of the building behind, with one lit window and a door under a bulb
    for y in range(back_top, back_y):
        for xx in range(vx0, vx1):
            v = 0.35 if (y % 3 == 0 or (xx + (y // 3) * 2) % 6 == 0) else 0.5
            cv.p(xx, y, C("#40303a") * v)
    wy = back_y - 70
    cv.r(vx0 + 6, wy, vx1 - 6, wy + 14, (10, 8, 10))
    E(cv, vx0 + 7, wy + 1, vx1 - 7, wy + 13, "#ffbe78", 0.55)
    E(cv, vx0 + 7, wy + 1, vx0 + 10, wy + 13, "#a03040", 0.6)
    dx = (vx0 + vx1) // 2 - 4
    cv.r(dx, back_y - 22, dx + 9, back_y, (26, 22, 20))
    E(cv, dx + 3, back_y - 28, dx + 6, back_y - 26, "#ffe0a0", 1.8)    # bare bulb
    cv.light(dx + 4, back_y - 24, "#ffd090", 60, 1.6)
    cv.light((x0 + x1) / 2, m.WALK_TOP - 8, P["shop"] if "shop" in P else C("#ff60b0"), 30, 0.5)   # street spill at the mouth
    cv.cones.append((dx + 4, back_y - 26, back_y, 0.45, C("#ffd090"), 0.5))
    # floor: wet cobbles running toward us, a puddle catching the bulb
    for y in range(back_y, m.WALK_TOP):
        t = (y - back_y) / (m.WALK_TOP - back_y)
        a = int(vx0 - (vx0 - x0) * t)
        b = int(vx1 + (x1 - vx1) * t)
        for xx in range(a, b):
            v = 0.6 + 0.25 * (((xx // 3) + (y // 2)) % 2)
            cv.p(xx, y, C("#4a4a58") * v)
        cv.wet[y, max(0, a):min(m.W, b)] = 0.8
    # dumpster, bags, a cat
    d0 = x0 + 6
    cv.r(d0, m.WALK_TOP - 22, d0 + 18, m.WALK_TOP - 4, (50, 96, 66))
    cv.r(d0 - 1, m.WALK_TOP - 24, d0 + 19, m.WALK_TOP - 21, (40, 74, 52))
    cv.r(d0 + 2, m.WALK_TOP - 20, d0 + 16, m.WALK_TOP - 19, (70, 120, 86))
    cv.r(d0 + 1, m.WALK_TOP - 4, d0 + 3, m.WALK_TOP - 1, (20, 20, 20))
    cv.r(d0 + 15, m.WALK_TOP - 4, d0 + 17, m.WALK_TOP - 1, (20, 20, 20))
    for bx in (x1 - 14, x1 - 9):
        cv.r(bx, m.WALK_TOP - 9, bx + 7, m.WALK_TOP - 2, (18, 18, 22))
        cv.r(bx + 1, m.WALK_TOP - 8, bx + 3, m.WALK_TOP - 6, (50, 50, 60))
    cv.p(d0 + 8, m.WALK_TOP - 27, (200, 230, 80), layer="emi")
    cv.p(d0 + 10, m.WALK_TOP - 27, (200, 230, 80), layer="emi")
    # fire escape zig-zagging up the alley's side wall (that's where they belong)
    iron = C("#18181c")
    for fy in range(top + 30, back_y - 30, 40):
        cv.r(x0 + 2, fy, x0 + 9, fy + 2, iron)
        for k in range(36):
            cv.p(x0 + 2 + (k % 7), fy + 2 + k, iron)
    # clothesline and a dripping pipe across the gap
    for k in range(w):
        sag = int(3 * math.sin(math.pi * k / w))
        cv.p(x0 + k, top + 60 + sag, (20, 20, 24))
        if k % 7 == 3:
            cv.r(x0 + k, top + 61 + sag, x0 + k + 4, top + 67 + sag, rng.choice(["#c0c0c8", "#902030", "#304a80"]))
    cv.occ[top:m.WALK_TOP, max(0, x0):min(m.W, x1)] = True
    # steam from a vent low on the side wall
    return dict(x0=int(x0), x1=int(x1), back_y=int(back_y), vent_x=int(x1 - 6), vent_y=int(m.WALK_TOP - 30))


def manhole(cv, mx, my, road):
    """A cast-iron cover with a grid and vent holes the steam comes out of."""
    for y in range(-6, 7):
        for x in range(-18, 19):
            d = (x / 18) ** 2 + (y / 6) ** 2
            if d <= 1:
                if d > 0.72:
                    col, sheen = C("#5a5a66"), 0.10                 # rim
                elif (x % 4 == 0) or (y % 2 == 0 and abs(x) < 14):
                    col, sheen = C("#76768a"), 0.14                 # raised grid
                else:
                    col, sheen = C("#2a2a32"), 0.03
                cv.p(mx + x, my + y, col)
                cv.p(mx + x, my + y, C("#b0a0d0") * sheen * 4, layer="add" if False else "emi")
                cv.wet[my + y, mx + x] = 0.15
        cv.p(mx - 19, my + 0, (10, 10, 12))
    for x in (-9, -4, 1, 6):                                     # vent holes, warm glow from below
        cv.r(mx + x, my - 1, mx + x + 3, my + 1, (0, 0, 0))
        cv.r(mx + x, my - 1, mx + x + 3, my + 1, (150, 70, 40), layer="emi")
    cv.r(mx - 15, my - 6, mx + 15, my - 5, (120, 120, 135))       # top edge catches the light
    cv.light(mx, my - 4, "#ff9060", 18, 0.4)
