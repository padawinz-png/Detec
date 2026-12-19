"""Five designs each for the office clock, cork board and the pictures over the couch.

decor(q, Z, rng, clock=k, cork=k, pics=k) appends quads; k = 1..5 picks a design (0 = leave as is).
All in metres on the back wall (z = Z), 100 px per metre in the game.
"""
import math

import numpy as np

import make_office_concepts as oc

C, Quad, box = oc.C, oc.Quad, oc.box


def fq(x0, y0, x1, y1, z, col, emit=False):
    return Quad([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], C(col) if isinstance(col, str) else col, (0, 0, -1), emit=emit)


def disc(q, cx, cy, r, z, col, r_in=0.0, emit=False, sy=1.0):
    """A filled circle (or ring, if r_in > 0) built from 1 px rows."""
    y = -r
    while y < r:
        h = math.sqrt(max(0.0, r * r - y * y)) * sy
        hi = math.sqrt(max(0.0, r_in * r_in - y * y)) * sy if r_in and abs(y) < r_in else 0
        if hi:
            q.append(fq(cx - h, cy + y, cx - hi, cy + y + 0.011, z, col, emit))
            q.append(fq(cx + hi, cy + y, cx + h, cy + y + 0.011, z, col, emit))
        else:
            q.append(fq(cx - h, cy + y, cx + h, cy + y + 0.011, z, col, emit))
        y += 0.01


def hand(q, cx, cy, ang, ln, w, z, col, emit=False):
    """A clock hand from the centre at angle ang (0 = 12 o'clock, clockwise), drawn as dots."""
    n = int(ln / 0.008) + 1
    for i in range(n):
        t = i / max(1, n - 1)
        x, y = cx + math.sin(ang) * ln * t, cy + math.cos(ang) * ln * t
        q.append(fq(x - w / 2, y - w / 2, x + w / 2, y + w / 2, z, col, emit))


def line(q, ax, ay, bx, by, w, z, col, emit=False):
    n = int(max(abs(bx - ax), abs(by - ay)) / 0.008) + 1
    for i in range(n + 1):
        t = i / n
        x, y = ax + (bx - ax) * t, ay + (by - ay) * t
        q.append(fq(x - w / 2, y - w / 2, x + w / 2, y + w / 2, z, col, emit))


def frame(q, x0, y0, x1, y1, z, col, border=0.04):
    q += box(x0, y0, z - 0.035, x1, y1, z, C(col), faces="z")
    return x0 + border, y0 + border, x1 - border, y1 - border


# ------------------------------------------------------------------ clocks (centre 7.27, 2.5)
CLOCKS = ["Schoolhouse", "Neon diner", "Deco sunburst", "Pendulum regulator", "Stopped and cracked"]


def clock(q, Z, k, cx=7.39, cy=2.64):
    z = Z - 0.02
    t_h, t_m = (11 + 58 / 60) / 12 * 2 * math.pi, 58 / 60 * 2 * math.pi       # 11:58, the hour of the case
    if k == 1:                                   # round schoolhouse clock: dark wood rim, cream face
        disc(q, cx, cy, 0.22, z, "#3a2414")
        disc(q, cx, cy, 0.18, z - 0.002, "#e8dcc0")
        for i in range(12):
            a = i / 12 * 2 * math.pi
            x, y = cx + math.sin(a) * 0.155, cy + math.cos(a) * 0.155
            q.append(fq(x - 0.012, y - 0.012, x + 0.012, y + 0.012, z - 0.004, "#1a1a1a"))
        hand(q, cx, cy, t_h, 0.09, 0.02, z - 0.005, "#111111")
        hand(q, cx, cy, t_m, 0.14, 0.014, z - 0.006, "#111111")
        hand(q, cx, cy, 2.2, 0.15, 0.008, z - 0.007, "#c02020")
    elif k == 2:                                 # diner clock with a pink neon ring
        disc(q, cx, cy, 0.23, z, "#202024")
        disc(q, cx, cy, 0.21, z - 0.002, "#ff40b0", r_in=0.19, emit=True)
        disc(q, cx, cy, 0.18, z - 0.002, "#14121a")
        for i in range(0, 12, 3):
            a = i / 12 * 2 * math.pi
            x, y = cx + math.sin(a) * 0.15, cy + math.cos(a) * 0.15
            q.append(fq(x - 0.015, y - 0.015, x + 0.015, y + 0.015, z - 0.004, "#5ae8ff", True))
        hand(q, cx, cy, t_h, 0.09, 0.02, z - 0.005, "#5ae8ff", True)
        hand(q, cx, cy, t_m, 0.14, 0.014, z - 0.006, "#5ae8ff", True)
    elif k == 3:                                 # art deco sunburst in brass
        for i in range(24):
            a = i / 24 * 2 * math.pi
            ln = 0.3 if i % 2 == 0 else 0.22
            line(q, cx + math.sin(a) * 0.14, cy + math.cos(a) * 0.14, cx + math.sin(a) * ln, cy + math.cos(a) * ln, 0.014, z, "#b08a3a")
        disc(q, cx, cy, 0.15, z - 0.002, "#c8a050")
        disc(q, cx, cy, 0.125, z - 0.003, "#20201c")
        hand(q, cx, cy, t_h, 0.07, 0.018, z - 0.005, "#e0c070")
        hand(q, cx, cy, t_m, 0.11, 0.012, z - 0.006, "#e0c070")
    elif k == 4:                                 # tall pendulum regulator in a wood case
        q += box(cx - 0.17, cy - 0.85, Z - 0.1, cx + 0.17, cy + 0.22, Z, C("#4a2a16"), top=C("#6a3e20"))
        q += box(cx - 0.2, cy + 0.22, Z - 0.12, cx + 0.2, cy + 0.27, Z, C("#5a3218"))   # crown
        disc(q, cx, cy + 0.02, 0.14, Z - 0.102, "#e8dcc0")
        hand(q, cx, cy + 0.02, t_h, 0.07, 0.016, Z - 0.104, "#111111")
        hand(q, cx, cy + 0.02, t_m, 0.11, 0.011, Z - 0.105, "#111111")
        q.append(fq(cx - 0.12, cy - 0.8, cx + 0.12, cy - 0.17, Z - 0.101, C("#1a2028") * 1.0))   # glass door
        line(q, cx + 0.02, cy - 0.2, cx - 0.03, cy - 0.62, 0.01, Z - 0.103, "#c8a040")
        disc(q, cx - 0.03, cy - 0.65, 0.05, Z - 0.104, "#d8b050")
    elif k == 5:                                 # cheap metal clock, cracked, stopped, hanging askew
        tilt = 0.06
        disc(q, cx, cy, 0.19, z, "#7a7e86")
        disc(q, cx, cy, 0.17, z - 0.002, "#d8d4c8")
        for i in range(12):
            a = i / 12 * 2 * math.pi + tilt
            x, y = cx + math.sin(a) * 0.145, cy + math.cos(a) * 0.145
            q.append(fq(x - 0.008, y - 0.008, x + 0.008, y + 0.008, z - 0.004, "#303030"))
        hand(q, cx, cy, 4.4 + tilt, 0.08, 0.018, z - 0.005, "#202020")          # stopped at 8:40
        hand(q, cx, cy, 4.2 + tilt, 0.13, 0.012, z - 0.006, "#202020")
        line(q, cx - 0.12, cy + 0.1, cx + 0.02, cy - 0.02, 0.006, z - 0.007, "#606060")   # the crack
        line(q, cx + 0.02, cy - 0.02, cx + 0.1, cy - 0.12, 0.006, z - 0.007, "#606060")
        line(q, cx, cy + 0.19, cx, cy + 0.32, 0.006, z, "#3a3a3a")                 # hanging off a nail


# ------------------------------------------------------------------ cork boards (2.6..4.0 x 1.6..2.45)
CORKS = ["Evidence web", "Chalkboard", "City map", "Newspaper clippings", "Suspects"]


def cork(q, Z, k, rng, x0=2.6, x1=4.0, y0=1.6, y1=2.45):
    z = Z - 0.045
    if k == 1:                                   # photos and notes joined by a web of red string
        q += box(x0, y0, Z - 0.04, x1, y1, Z, C("#8a6a40"), faces="zY")
        q += box(x0 - 0.03, y0 - 0.03, Z - 0.035, x1 + 0.03, y1 + 0.03, Z, C("#3a2614"), faces="z")
        q += box(x0, y0, Z - 0.04, x1, y1, Z, C("#8a6a40"), faces="z")
        spots = [(2.72, 2.2), (3.05, 2.25), (3.55, 2.22), (3.85, 2.15), (2.8, 1.75), (3.25, 1.9), (3.7, 1.72), (3.35, 2.08)]
        for i, (px, py) in enumerate(spots):
            col = "#f0ece0" if i % 3 else "#e8d890"
            q.append(fq(px - 0.09, py - 0.11, px + 0.09, py + 0.11, z, col))
            if i % 3:
                q.append(fq(px - 0.07, py - 0.06, px + 0.07, py + 0.09, z - 0.001, "#4a4a50"))   # the photo
        for a, b in ((0, 5), (5, 2), (1, 7), (7, 6), (5, 4), (3, 7), (2, 3), (0, 1)):
            line(q, spots[a][0], spots[a][1] + 0.08, spots[b][0], spots[b][1] + 0.08, 0.012, z - 0.003, "#d01020", True)
        for px, py in spots:
            q.append(fq(px - 0.012, py + 0.07, px + 0.012, py + 0.094, z - 0.004, "#ff3040"))
    elif k == 2:                                 # a school chalkboard: timeline, arrows, taped photos
        q += box(x0 - 0.04, y0 - 0.04, Z - 0.035, x1 + 0.04, y1 + 0.04, Z, C("#5a3a20"), faces="z")
        q.append(fq(x0, y0, x1, y1, Z - 0.036, "#1e2a24"))
        chalk = C("#c8ccc0") * 0.8
        line(q, x0 + 0.08, 2.0, x1 - 0.08, 2.0, 0.012, Z - 0.037, chalk)               # timeline
        for tx in (2.8, 3.15, 3.5, 3.8):
            line(q, tx, 1.96, tx, 2.04, 0.012, Z - 0.037, chalk)
            for j in range(3):
                line(q, tx - 0.06, 1.88 - j * 0.05, tx + 0.04 - (j % 2) * 0.03, 1.88 - j * 0.05, 0.008, Z - 0.037, chalk * 0.8)
        for px in (2.85, 3.5):
            q.append(fq(px - 0.09, 2.12, px + 0.09, 2.36, Z - 0.038, "#e8e4d8"))
            q.append(fq(px - 0.07, 2.15, px + 0.07, 2.33, Z - 0.039, "#505058"))
            q.append(fq(px - 0.04, 2.34, px + 0.04, 2.38, Z - 0.04, "#d8d0a0"))            # tape
        line(q, 2.95, 2.24, 3.4, 2.24, 0.012, Z - 0.037, chalk)                          # arrow between them
        line(q, 3.34, 2.28, 3.4, 2.24, 0.012, Z - 0.037, chalk)
        line(q, 3.34, 2.2, 3.4, 2.24, 0.012, Z - 0.037, chalk)
        disc(q, 3.85, 2.25, 0.08, Z - 0.037, chalk, r_in=0.068)                          # a circled question
        q.append(fq(x0, y0 - 0.06, x1, y0 - 0.03, Z - 0.05, "#6a4a28"))                   # chalk ledge
    elif k == 3:                                 # a big street map, pins and a route in string
        q += box(x0 - 0.03, y0 - 0.03, Z - 0.035, x1 + 0.03, y1 + 0.03, Z, C("#2a1a10"), faces="z")
        q.append(fq(x0, y0, x1, y1, Z - 0.036, "#d8ccaa"))
        for gx in np.arange(x0 + 0.1, x1, 0.17):                                          # streets
            q.append(fq(gx, y0, gx + 0.018, y1, Z - 0.037, "#b8a888"))
        for gy in np.arange(y0 + 0.08, y1, 0.14):
            q.append(fq(x0, gy, x1, gy + 0.018, Z - 0.037, "#b8a888"))
        q.append(fq(x0, 1.62, x0 + 0.5, 1.8, Z - 0.0372, "#8ab0c8"))                      # the river
        q.append(fq(3.4, 2.1, 3.7, 2.3, Z - 0.0372, "#90a878"))                           # a park
        route = [(2.75, 1.9), (3.0, 2.05), (3.32, 1.98), (3.6, 2.18), (3.88, 2.32)]
        for a, b in zip(route[:-1], route[1:]):
            line(q, a[0], a[1], b[0], b[1], 0.012, Z - 0.038, "#d01020", True)
        for i, (px, py) in enumerate(route + [(2.9, 2.3), (3.75, 1.75)]):
            col = ["#ff3040", "#3060ff", "#ffd030"][i % 3]
            disc(q, px, py, 0.022, Z - 0.039, col)
        q.append(fq(3.75, 1.7, 3.95, 1.85, Z - 0.04, "#f0e890"))                          # a sticky note
    elif k == 4:                                 # overlapping newspaper clippings and sticky notes
        q += box(x0, y0, Z - 0.04, x1, y1, Z, C("#8a6a40"), faces="zY")
        clips = [(2.65, 2.0, 0.4, 0.4), (3.0, 1.65, 0.45, 0.35), (3.35, 2.05, 0.38, 0.36), (3.65, 1.7, 0.3, 0.42),
                 (2.68, 1.65, 0.3, 0.3), (3.05, 2.12, 0.28, 0.3)]
        for i, (cx_, cy_, w, h) in enumerate(clips):
            zz = z - 0.001 * i
            q.append(fq(cx_, cy_, cx_ + w, cy_ + h, zz, C("#e0dccc") * (0.9 + 0.05 * (i % 3))))
            q.append(fq(cx_ + 0.03, cy_ + h - 0.08, cx_ + w - 0.03, cy_ + h - 0.03, zz - 0.0002, "#202020"))   # headline
            for j in range(int(h / 0.04) - 3):
                q.append(fq(cx_ + 0.03, cy_ + 0.03 + j * 0.035, cx_ + w * (0.5 if j % 4 == 3 else 0.9), cy_ + 0.042 + j * 0.035,
                            zz - 0.0002, "#8a8a84"))
            if i in (1, 3):
                q.append(fq(cx_ + 0.05, cy_ + h * 0.4, cx_ + w * 0.55, cy_ + h * 0.75, zz - 0.0003, "#4a4a50"))  # a photo
        for (px, py) in ((2.95, 2.3), (3.8, 2.2), (3.3, 1.8)):
            q.append(fq(px, py, px + 0.14, py + 0.13, z - 0.01, "#f0e060"))
            q.append(fq(px + 0.02, py + 0.06, px + 0.12, py + 0.07, z - 0.011, "#806020"))
    elif k == 5:                                 # three suspects' mugshots on a height chart, one circled
        q += box(x0 - 0.03, y0 - 0.03, Z - 0.035, x1 + 0.03, y1 + 0.03, Z, C("#3a2614"), faces="z")
        q.append(fq(x0, y0, x1, y1, Z - 0.036, "#2a2a30"))
        for gy in np.arange(y0 + 0.05, y1, 0.08):                                         # height lines
            q.append(fq(x0, gy, x1, gy + 0.008, Z - 0.037, "#6a6a70"))
        for i, sx in enumerate((2.75, 3.22, 3.69)):
            q.append(fq(sx - 0.02, 1.7, sx + 0.24, 2.36, Z - 0.038, "#e8e4d8"))             # card
            q.append(fq(sx + 0.02, 1.95, sx + 0.2, 2.3, Z - 0.039, "#3a3a42"))              # portrait
            disc(q, sx + 0.11, 2.2, 0.05, Z - 0.04, "#7a6a60")                             # head
            q.append(fq(sx + 0.04, 1.95, sx + 0.18, 2.12, Z - 0.04, "#5a5048"))            # shoulders
            q.append(fq(sx + 0.03, 1.76, sx + 0.19, 1.86, Z - 0.039, "#202020"))           # name plate
        disc(q, 3.33, 2.12, 0.2, Z - 0.041, "#d01020", r_in=0.185, emit=True)               # the one he's after
        q.append(fq(3.9, 1.62, 3.98, 2.4, Z - 0.04, "#c8a060"))                             # a case folder pinned at the edge


# ------------------------------------------------------------------ pictures over the couch (9.5..11.35, 1.3..2.15)
PICS = ["Night skyline painting", "Wall of little frames", "Badge and diploma", "Old posters", "Cracked mirror and a photo"]


def pictures(q, Z, k, c0=9.5, c1=11.35):
    z = Z
    if k == 1:                                   # one big painting: the city at dusk
        a, b, c, d = frame(q, c0 + 0.2, 1.3, c1 - 0.2, 2.15, z, "#3a2414", 0.06)
        steps = 8
        for i in range(steps):                                                           # orange sky to purple
            t = i / steps
            col = C("#e07a3a") * (1 - t) + C("#3a2050") * t
            q.append(fq(a, b + (d - b) * t, c, b + (d - b) * (t + 1 / steps) + 0.005, z - 0.036, col))
        disc(q, c - 0.35, d - 0.2, 0.07, z - 0.037, "#f8e0a0")                         # the sun going down
        rng = np.random.default_rng(5)
        x = a
        while x < c:
            w = 0.06 + rng.random() * 0.1
            h = 0.12 + rng.random() * 0.3
            q.append(fq(x, b, min(c, x + w), b + h, z - 0.038, "#141018"))
            for wy in np.arange(b + 0.04, b + h - 0.03, 0.05):
                if rng.random() < 0.4:
                    q.append(fq(x + 0.02, wy, x + 0.03, wy + 0.02, z - 0.039, "#f0c060"))
            x += w + 0.01
    elif k == 2:                                 # a crowded wall of small mismatched frames
        frames = [(c0 + 0.1, 1.75, 0.3, 0.38, "#2a1a10", "#c8b898"), (c0 + 0.48, 1.9, 0.22, 0.25, "#b09040", "#6a7a8a"),
                  (c0 + 0.48, 1.45, 0.3, 0.36, "#1a1a1a", "#e0d8c8"), (c0 + 0.86, 1.6, 0.4, 0.5, "#3a2414", "#5a6a50"),
                  (c0 + 1.34, 1.85, 0.2, 0.2, "#7a7a80", "#a08070"), (c0 + 1.34, 1.42, 0.3, 0.36, "#2a1a10", "#8a8aa0"),
                  (c0 + 0.12, 1.35, 0.24, 0.3, "#b09040", "#d8c0a0")]
        for (x, y, w, h, fcol, pcol) in frames:
            a, b, c, d = frame(q, x, y, x + w, y + h, z, fcol, 0.025)
            q.append(fq(a, b, c, d, z - 0.036, pcol))
            if h > 0.3:                                                                  # someone in the picture
                disc(q, (a + c) / 2, b + (d - b) * 0.62, (c - a) * 0.16, z - 0.037, C(pcol) * 0.45)
                q.append(fq(a + (c - a) * 0.28, b, c - (c - a) * 0.28, b + (d - b) * 0.42, z - 0.037, C(pcol) * 0.45))
    elif k == 3:                                 # police academy diploma, badge in a shadow box, a photo with his old partner
        a, b, c, d = frame(q, c0 + 0.15, 1.45, c0 + 0.7, 1.95, z, "#1a1a1a", 0.035)
        q.append(fq(a, b, c, d, z - 0.036, "#efe6cc"))
        q.append(fq(a + 0.05, d - 0.1, c - 0.05, d - 0.06, z - 0.037, "#2a2a2a"))
        for j in range(4):
            q.append(fq(a + 0.08, b + 0.12 + j * 0.05, c - 0.08, b + 0.13 + j * 0.05, z - 0.037, "#8a8070"))
        disc(q, c - 0.1, b + 0.07, 0.035, z - 0.037, "#c02020")                          # seal
        a, b, c, d = frame(q, c0 + 0.82, 1.4, c0 + 1.22, 2.05, z, "#3a2414", 0.05)       # shadow box
        q += box(a, b, z - 0.06, c, d, z - 0.035, C("#1a2440"), faces="z")
        for i in range(7):                                                               # the shield
            w = 0.12 - abs(i - 2) * 0.02
            q.append(fq((a + c) / 2 - w / 2, d - 0.18 - i * 0.03, (a + c) / 2 + w / 2, d - 0.15 - i * 0.03, z - 0.061, "#c8a040"))
        disc(q, (a + c) / 2, d - 0.26, 0.03, z - 0.062, "#8a6a20")
        q.append(fq(a + 0.04, b + 0.06, c - 0.04, b + 0.12, z - 0.061, "#a0a0a8"))       # name bar
        a, b, c, d = frame(q, c0 + 1.34, 1.55, c0 + 1.78, 1.9, z, "#2a1a10", 0.03)
        q.append(fq(a, b, c, d, z - 0.036, "#9a9a92"))
        for px in (a + 0.1, c - 0.13):                                                   # two men in hats
            q.append(fq(px, b, px + 0.08, b + 0.17, z - 0.037, "#3a3a3a"))
            disc(q, px + 0.04, b + 0.2, 0.03, z - 0.037, "#6a6058")
            q.append(fq(px - 0.015, b + 0.23, px + 0.095, b + 0.24, z - 0.037, "#2a2a2a"))
    elif k == 4:                                 # two old posters taped up: a prize fight and a picture show
        q.append(fq(c0 + 0.15, 1.3, c0 + 0.8, 2.15, z - 0.006, "#d8c8a0"))
        q.append(fq(c0 + 0.2, 1.95, c0 + 0.75, 2.08, z - 0.007, "#b02020"))              # FIGHT banner
        for j in range(3):
            q.append(fq(c0 + 0.24, 1.38 + j * 0.05, c0 + 0.71, 1.4 + j * 0.05, z - 0.007, "#3a3020"))
        for px, flip in ((c0 + 0.3, 1), (c0 + 0.55, -1)):                                 # two boxers squaring up
            q.append(fq(px, 1.55, px + 0.09, 1.82, z - 0.008, "#2a2420"))
            disc(q, px + 0.045, 1.87, 0.04, z - 0.008, "#2a2420")
            disc(q, px + 0.045 + flip * 0.08, 1.75, 0.03, z - 0.009, "#b02020")
        q.append(fq(c0 + 1.0, 1.35, c0 + 1.7, 2.1, z - 0.006, "#1a1420"))                 # the movie poster
        disc(q, c0 + 1.35, 1.85, 0.16, z - 0.007, "#d04060")                              # her red lips, big
        q.append(fq(c0 + 1.15, 1.83, c0 + 1.55, 1.87, z - 0.008, "#1a1420"))
        q.append(fq(c0 + 1.05, 1.42, c0 + 1.65, 1.55, z - 0.007, "#e0c060"))              # title strip
        for (tx, ty) in ((c0 + 0.15, 2.12), (c0 + 0.76, 2.12), (c0 + 1.0, 2.07), (c0 + 1.66, 2.07)):
            q.append(fq(tx, ty, tx + 0.05, ty + 0.04, z - 0.009, "#d8d0b0"))              # tape at the corners
    elif k == 5:                                 # a cracked mirror and a photo of a woman, hung crooked
        a, b, c, d = frame(q, c0 + 0.2, 1.35, c0 + 0.85, 2.1, z, "#8a6a30", 0.05)
        steps = 6
        for i in range(steps):
            t = i / steps
            q.append(fq(a, b + (d - b) * t, c, b + (d - b) * (t + 1 / steps) + 0.005, z - 0.036, C("#7a8090") * (0.7 + 0.4 * t)))
        line(q, a + 0.08, d - 0.05, a + 0.3, b + 0.35, 0.008, z - 0.037, "#e8ecf0")       # the crack
        line(q, a + 0.3, b + 0.35, a + 0.2, b + 0.05, 0.008, z - 0.037, "#e8ecf0")
        line(q, a + 0.3, b + 0.35, c - 0.05, b + 0.25, 0.008, z - 0.037, "#e8ecf0")
        a, b, c, d = frame(q, c0 + 1.05, 1.5, c0 + 1.5, 2.0, z, "#1a1a1a", 0.035)
        q.append(fq(a, b, c, d, z - 0.036, "#b8b0a0"))
        disc(q, (a + c) / 2, b + 0.3, 0.06, z - 0.037, "#3a3030")                         # her silhouette
        q.append(fq((a + c) / 2 - 0.1, b, (a + c) / 2 + 0.1, b + 0.22, z - 0.037, "#3a3030"))
        q.append(fq((a + c) / 2 - 0.09, b + 0.33, (a + c) / 2 + 0.09, b + 0.36, z - 0.038, "#2a2020"))   # hat brim
        line(q, c0 + 1.27, 2.0, c0 + 1.27, 2.12, 0.006, z, "#3a3a3a")


def decor(q, Z, rng, clock_k=0, cork_k=0, pics_k=0):
    start = len(q)
    if clock_k:
        clock(q, Z, clock_k)
    if cork_k:
        cork(q, Z, cork_k, rng)
    if pics_k:
        pictures(q, Z, pics_k)
    # These are flat layers stacked on the wall: draw them in the order they were made, after the
    # room, instead of by depth (on a tilted view the bottom of a picture sorts behind its frame).
    for i in range(start, len(q)):
        q[i].layer = 2 + (i - start) * 1e-7
