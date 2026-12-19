"""Builds the extra art that case 1 (Spin Cycle) needs: three rooms and the people in them.

    python3 tools/assets/make_story_assets.py app/src/main/assets

Writes:
  rooms/laundromat.png|json    Tam's Laundromat, under the office
  rooms/golden_lotus.png|json  the noodle bar next door
  rooms/back_lane.png|json     the wet lane behind the laundromat's back door
  npcs.png|json                one row per person: 2 idle frames facing us, 6 walking frames facing right

Rooms are side-on like the office: 600 px tall, the detective walks the line at feet_y, and the door he
came in by is at `door` (the game redraws that patch to swing it open). A room json may also say
`exit_to` (a room id instead of the street), `rain` and `links` (where you appear when you arrive from a room).
New rooms for later cases can follow the same shape: draw a strip, write the json, name it in the case file.
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

H = 600
FEET = 478
DOOR = dict(x=95, y=222, w=100, h=199)
DOOR_FLOOR = 421
OUT = (8, 6, 12)

# ---------------------------------------------------------------- tiny 3x5 pixel font for signs
FONT = {
    "A": "010101111101101", "B": "110101110101110", "C": "011100100100011", "D": "110101101101110",
    "E": "111100110100111", "F": "111100110100100", "G": "011100101101011", "H": "101101111101101",
    "I": "111010010010111", "J": "001001001101010", "K": "101101110101101", "L": "100100100100111",
    "M": "101111111101101", "N": "110101101101101", "O": "010101101101010", "P": "110101110100100",
    "Q": "010101101111011", "R": "110101110101101", "S": "011100010001110", "T": "111010010010010",
    "U": "101101101101111", "V": "101101101101010", "W": "101101111111101", "X": "101101010101101",
    "Y": "101101010010010", "Z": "111001010100111", "0": "111101101101111", "1": "010110010010111",
    "2": "110001010100111", "3": "110001010001110", "4": "101101111001001", "5": "111100110001110",
    "6": "011100111101111", "7": "111001010010010", "8": "111101111101111", "9": "111101111001110",
    "'": "010010000000000", " ": "000000000000000", ".": "000000000000010", "-": "000000111000000",
}


def text(d, x, y, s, col, scale=2, gap=1):
    for ch in s.upper():
        g = FONT.get(ch, FONT[" "])
        for i, b in enumerate(g):
            if b == "1":
                px, py = x + (i % 3) * scale, y + (i // 3) * scale
                d.rectangle([px, py, px + scale - 1, py + scale - 1], fill=col)
        x += 3 * scale + gap * scale


def text_w(s, scale=2, gap=1):
    return len(s) * (3 * scale + gap * scale) - gap * scale


# ---------------------------------------------------------------- drawing helpers
class Canvas:
    def __init__(self, w):
        self.w = w
        self.img = Image.new("RGB", (w, H), OUT)
        self.d = ImageDraw.Draw(self.img)
        self.rng = np.random.default_rng(w)

    def rect(self, x0, y0, x1, y1, col, outline=None):
        self.d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=col, outline=outline)

    def vgrad(self, x0, y0, x1, y1, c0, c1):
        a = np.asarray(self.img).astype(float)
        t = np.linspace(0, 1, y1 - y0)[:, None, None]
        a[y0:y1, x0:x1] = np.array(c0) * (1 - t) + np.array(c1) * t
        self.img = Image.fromarray(a.clip(0, 255).astype("uint8")); self.d = ImageDraw.Draw(self.img)

    def noise(self, x0, y0, x1, y1, amt):
        a = np.asarray(self.img).astype(float)
        n = self.rng.normal(0, amt, (y1 - y0, x1 - x0, 1))
        a[y0:y1, x0:x1] += n
        self.img = Image.fromarray(a.clip(0, 255).astype("uint8")); self.d = ImageDraw.Draw(self.img)

    def glow(self, cx, cy, rx, ry, col, strength=1.0, clip=None):
        """Additive soft light, brighter in the middle."""
        a = np.asarray(self.img).astype(float)
        y0, y1 = max(0, int(cy - ry)), min(H, int(cy + ry))
        x0, x1 = max(0, int(cx - rx)), min(self.w, int(cx + rx))
        if clip:
            x0, y0, x1, y1 = max(x0, clip[0]), max(y0, clip[1]), min(x1, clip[2]), min(y1, clip[3])
        if x1 <= x0 or y1 <= y0:
            return
        yy, xx = np.mgrid[y0:y1, x0:x1]
        r = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
        k = (np.clip(1 - r, 0, 1) ** 2 * strength)[..., None]
        a[y0:y1, x0:x1] += k * np.array(col)
        self.img = Image.fromarray(a.clip(0, 255).astype("uint8")); self.d = ImageDraw.Draw(self.img)

    def shade(self, x0, y0, x1, y1, amount):
        a = np.asarray(self.img).astype(float)
        a[y0:y1, x0:x1] *= (1 - amount)
        self.img = Image.fromarray(a.clip(0, 255).astype("uint8")); self.d = ImageDraw.Draw(self.img)

    def bricks(self, x0, y0, x1, y1, base, mortar, bw=22, bh=9, jitter=14):
        self.rect(x0, y0, x1, y1, mortar)
        for r, y in enumerate(range(y0, y1, bh)):
            off = (bw // 2) if r % 2 else 0
            for x in range(x0 - off, x1, bw):
                j = int(self.rng.integers(-jitter, jitter + 1))
                c = tuple(int(np.clip(v + j, 0, 255)) for v in base)
                self.d.rectangle([max(x0, x + 1), y + 1, min(x1, x + bw - 1) - 1, min(y1, y + bh - 1) - 1], fill=c)

    def frame(self, top_brick=(36, 24, 34), side=True):
        """The dark brick surround the office has: ceiling, beam, side columns, kerb at the bottom."""
        self.bricks(0, 0, self.w, 48, top_brick, (18, 12, 20))
        self.rect(0, 48, self.w, 52, (70, 60, 70))
        self.vgrad(0, 52, self.w, 80, (50, 46, 56), (30, 26, 36))
        if side:
            self.bricks(0, 48, 40, 540, (86, 44, 40), (40, 24, 28))
            self.bricks(self.w - 40, 48, self.w, 540, (86, 44, 40), (40, 24, 28))
        self.bricks(0, 530, self.w, H, (30, 22, 32), (14, 10, 18))
        for x in range(40, self.w - 40, 16):                      # the worn strip along the bottom of the floor
            self.rect(x, 497, x + 8, 513, (120, 92, 52)); self.rect(x + 8, 497, x + 16, 513, (50, 40, 34))

    def save(self, path):
        self.img.save(path)


def door_in(cv, label, tint):
    """The street door, at the same spot in every room so the game can swing it open."""
    x, y, w, h = DOOR["x"], DOOR["y"], DOOR["w"], DOOR["h"]
    cv.rect(x - 16, y - 12, x + w + 16, y + h + 2, (46, 30, 28))
    cv.rect(x - 4, y - 4, x + w + 4, y + h, (78, 50, 38))
    cv.rect(x, y, x + w, y + h, (104, 66, 46))
    cv.rect(x + 10, y + 14, x + w - 10, y + 108, tint)                     # the glass, lit from the street
    cv.vgrad(x + 10, y + 14, x + w - 10, y + 108, tint, tuple(int(c * 0.55) for c in tint))
    for i in range(0, 94, 5):
        cv.d.line([x + 10, y + 14 + i, x + w - 10, y + 14 + i + 3], fill=tuple(int(c * 0.8) for c in tint))
    cv.d.rectangle([x + 10, y + 14, x + w - 11, y + 107], outline=(30, 18, 16))
    tw = text_w(label, 2)
    text(cv.d, x + (w - tw) // 2, y + 56, label, (255, 218, 120), 2)
    cv.rect(x + w - 16, y + 120, x + w - 10, y + 128, (230, 190, 90))      # the handle
    cv.rect(x + 10, y + 130, x + w - 10, y + h - 14, (88, 54, 38), (60, 36, 28))
    cv.rect(x - 2, y + h, x + w + 2, y + h + 6, (36, 22, 22))              # the sill / mat
    cv.rect(x - 6, DOOR_FLOOR + 2, x + w + 6, DOOR_FLOOR + 14, (30, 52, 44))


def floor(cv, y0, y1, c0, c1, plank=None, tile=None):
    cv.vgrad(40, y0, cv.w - 40, y1, c0, c1)
    if tile:
        for x in range(40, cv.w - 40, tile):
            cv.d.line([x, y0, x - 30, y1], fill=tuple(int(c * 0.72) for c in c1))
        for y in range(y0, y1, 18):
            cv.d.line([40, y, cv.w - 40, y], fill=tuple(int(c * 0.72) for c in c1))
    cv.noise(40, y0, cv.w - 40, y1, 3)


def dark_pool(cv, x, w, y0=421, y1=495, a=0.35):
    cv.shade(x, y0, x + w, y1, a)


# ---------------------------------------------------------------- the laundromat
def laundromat():
    W = 1560
    cv = Canvas(W)
    cv.frame()
    # wall: a faded mint-green tile with a dark dado, lit from fluorescent tubes
    cv.vgrad(40, 80, W - 40, 421, (44, 62, 66), (28, 38, 46))
    for x in range(40, W - 40, 26):
        cv.d.line([x, 80, x, 421], fill=(34, 48, 54))
    for y in range(80, 421, 26):
        cv.d.line([40, y, W - 40, y], fill=(34, 48, 54))
    cv.rect(40, 360, W - 40, 421, (30, 28, 40))                              # dado
    cv.rect(40, 358, W - 40, 362, (92, 70, 76))
    cv.noise(40, 80, W - 40, 421, 3)
    floor(cv, 421, 497, (92, 84, 94), (48, 44, 58), tile=44)
    # window on the street side, rain-streaked, neon bleeding through
    cv.rect(210, 120, 400, 260, (28, 24, 34), (96, 80, 80))
    cv.vgrad(214, 124, 396, 256, (60, 20, 70), (20, 10, 30))
    for i in range(30):
        x = 216 + int(cv.rng.integers(0, 176)); y = 126 + int(cv.rng.integers(0, 110))
        cv.d.line([x, y, x - 2, y + int(cv.rng.integers(12, 40))], fill=(140, 150, 190))
    cv.d.line([305, 124, 305, 256], fill=(96, 80, 80), width=3)
    cv.glow(305, 190, 130, 90, (210, 30, 150), 0.30, clip=(214, 124, 396, 256))
    text(cv.d, 232, 138, "WASH", (255, 90, 190), 3)
    # notice board and the clock
    cv.rect(430, 150, 560, 244, (116, 82, 54), (60, 40, 30))
    for i, (nx, ny, c) in enumerate([(440, 160, (226, 220, 200)), (484, 158, (230, 210, 150)), (520, 166, (210, 226, 210)),
                                       (446, 202, 214 and (220, 200, 200)), (500, 204, (226, 226, 190))]):
        cv.rect(nx, ny, nx + 30, ny + 34, c); cv.rect(nx + 13, ny - 2, nx + 17, ny + 2, (190, 40, 50))
        for k in range(5):
            cv.d.line([nx + 4, ny + 6 + k * 6, nx + 26, ny + 6 + k * 6], fill=(120, 116, 108))
    cv.d.ellipse([600, 140, 650, 190], fill=(226, 220, 204), outline=(40, 30, 30), width=3)
    cv.d.line([625, 165, 625, 146], fill=(30, 20, 20), width=2); cv.d.line([625, 165, 640, 172], fill=(30, 20, 20), width=2)
    # washers: eight in a row, numbered. Number 7 is the one that matters.
    for n in range(8):
        x = 440 + n * 66
        cv.rect(x + 2, 262, x + 62, 421, (186, 190, 198), (60, 64, 76))
        cv.vgrad(x + 3, 263, x + 61, 421, (206, 208, 214), (150, 152, 166))
        cv.rect(x + 6, 266, x + 58, 300, (60, 64, 80), (36, 36, 50))                      # coin box / control panel
        cv.rect(x + 12, 272, x + 22, 280, (20, 18, 24)); cv.rect(x + 14, 274, x + 20, 278, (255, 220, 90))
        cv.rect(x + 28, 270, x + 52, 282, (24, 30, 40)); text(cv.d, x + 36, 273, str(n + 1), (90, 240, 220), 2)
        cv.rect(x + 28, 286, x + 38, 292, (200, 60, 70)); cv.rect(x + 42, 286, x + 52, 292, (90, 200, 120))
        cx, cy = x + 32, 354
        cv.d.ellipse([cx - 24, cy - 24, cx + 24, cy + 24], fill=(70, 74, 88), outline=(30, 30, 40), width=3)
        cv.d.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], fill=(36, 46, 66))
        if n in (0, 2, 4):
            cv.d.ellipse([cx - 16, cy - 16, cx + 16, cy + 16], fill=(70, 120, 160))
            cv.d.arc([cx - 12, cy - 12, cx + 12, cy + 12], 200, 330, fill=(200, 230, 250), width=2)
            cv.d.pieslice([cx - 16, cy - 16, cx + 16, cy + 16], 20, 160, fill=(190, 80, 90))   # tumbling clothes
        cv.d.arc([cx - 14, cy - 14, cx + 14, cy + 14], 210, 300, fill=(150, 170, 200), width=2)
        cv.rect(x + 4, 417, x + 60, 421, (50, 50, 64))
    # the seventh machine gets a small sign, as if someone had marked it ("OUT OF ORDER" - for the drum)
    cv.rect(836 + 8, 304, 836 + 56, 330, (240, 236, 200), (120, 40, 40))
    text(cv.d, 836 + 12, 309, "WIP", (140, 30, 40), 2)
    # dryers, two high
    for r in range(2):
        for c in range(2):
            x = 1010 + c * 78; y = 262 + r * 82
            cv.rect(x, y, x + 72, y + 78, (176, 178, 190), (56, 58, 70))
            cv.d.ellipse([x + 14, y + 14, x + 58, y + 58], fill=(56, 62, 80), outline=(30, 30, 44), width=3)
            cv.d.ellipse([x + 20, y + 20, x + 52, y + 52], fill=(34, 40, 56))
            cv.rect(x + 8, y + 4, x + 64, y + 10, (60, 64, 80))
    # folding table, baskets
    cv.rect(260, 372, 420, 382, (150, 120, 90), (70, 50, 40))
    cv.rect(268, 382, 276, 421, (60, 54, 62)); cv.rect(404, 382, 412, 421, (60, 54, 62))
    cv.rect(282, 350, 332, 372, (190, 80, 90), (90, 30, 40)); cv.rect(344, 354, 392, 372, (90, 150, 190), (40, 70, 100))
    cv.rect(700 - 700 + 1160, 395, 1210, 421, (200, 170, 70), (110, 90, 30))            # a plastic basket
    # chairs along the wall
    for x in (1210, 1240):
        cv.rect(x, 388, x + 24, 396, (210, 120, 60)); cv.rect(x + 2, 396, x + 6, 421, (60, 56, 66)); cv.rect(x + 18, 396, x + 22, 421, (60, 56, 66))
        cv.rect(x + 20, 360, x + 24, 390, (210, 120, 60))
    # Mrs. Tam's counter on the right with the register and the soap vending machine
    cv.rect(1330, 366, 1478, 421, (106, 70, 56), (50, 32, 28)); cv.rect(1326, 358, 1482, 368, (170, 126, 90), (70, 50, 40))
    cv.rect(1350, 338, 1396, 358, (200, 190, 150), (60, 50, 40)); cv.rect(1356, 342, 1390, 350, (30, 40, 30)); text(cv.d, 1360, 343, "0.00", (120, 230, 130), 1)
    cv.rect(1176, 262, 1250, 421, (36, 40, 90), (20, 20, 44))                                # soap vending machine
    cv.rect(1182, 270, 1244, 340, (20, 24, 56))
    for i in range(3):
        for j in range(3):
            cv.rect(1188 + j * 19, 276 + i * 20, 1202 + j * 19, 290 + i * 20, [(220, 80, 90), (90, 190, 220), (240, 220, 110)][(i + j) % 3])
    # back door, far right: steel, bolted, with a little frosted window and the stencilled word
    bx, by = 1400, 222
    cv.rect(bx - 8, by - 8, bx + 108, 424, (40, 40, 48))
    cv.rect(bx, by, bx + 100, DOOR_FLOOR, (96, 100, 112), (34, 36, 44))
    cv.vgrad(bx + 4, by + 4, bx + 96, DOOR_FLOOR - 2, (112, 116, 128), (78, 82, 94))
    cv.rect(bx + 12, by + 24, bx + 88, by + 70, (28, 34, 50), (50, 54, 64))
    text(cv.d, bx + 24, by + 38, "BACK", (150, 60, 60), 2)
    cv.rect(bx + 76, by + 110, bx + 90, by + 116, (200, 170, 60))
    cv.rect(bx + 70, by + 126, bx + 94, by + 138, (60, 40, 40), (20, 10, 10))                 # the bolt
    cv.rect(bx + 60, by + 130, bx + 72, by + 134, (140, 140, 150))                            # drawn back
    # door in from the street
    door_in(cv, "OPEN", (214, 226, 232))
    # lights: fluorescent tubes with a flicker-prone hum, and the glow from the washers
    for x in (260, 680, 1100, 1380):
        cv.rect(x, 86, x + 120, 94, (226, 238, 230), (120, 130, 128))
        cv.glow(x + 60, 94, 220, 280, (80, 120, 120), 0.40, clip=(40, 80, W - 40, 421))
        cv.glow(x + 60, 440, 200, 60, (120, 140, 130), 0.28, clip=(40, 421, W - 40, 497))
    cv.glow(305, 400, 160, 70, (180, 30, 140), 0.25, clip=(40, 421, W - 40, 497))            # neon through the window
    dark_pool(cv, 40, 90, a=0.45)
    dark_pool(cv, W - 160, 120, 421, 497, 0.3)
    cv.shade(40, 80, W - 40, 130, 0.25)
    cv.save("laundromat.png")
    meta = dict(width=W, height=H, feet_y=FEET, walk_min=65, walk_max=W - 65, door=DOOR, door_floor_y=DOOR_FLOOR,
                sprite_scale=2.75, hall_light=[200, 214, 230], name="Tam's Laundromat",
                links=dict(back_lane=1450))
    return "laundromat", cv, meta


# ---------------------------------------------------------------- the noodle bar
def golden_lotus():
    W = 1320
    cv = Canvas(W)
    cv.frame()
    cv.vgrad(40, 80, W - 40, 421, (58, 22, 30), (34, 14, 24))                               # deep lacquer red
    for x in range(40, W - 40, 40):
        cv.rect(x, 80, x + 2, 421, (74, 30, 36))
    cv.rect(40, 360, W - 40, 421, (28, 16, 22)); cv.rect(40, 358, W - 40, 362, (190, 150, 70))
    cv.noise(40, 80, W - 40, 421, 3)
    floor(cv, 421, 497, (70, 50, 48), (34, 26, 30), tile=36)
    # neon: the golden lotus over the counter, pink and gold, and the word NOODLES
    cv.glow(520, 170, 260, 150, (230, 60, 150), 0.34, clip=(40, 80, W - 40, 421))
    cx, cy = 520, 168
    for k, ang in enumerate(range(-80, 81, 32)):
        a = np.radians(ang - 90)
        for rr in range(8, 52, 2):
            x = cx + int(np.cos(a) * rr * 0.85); y = cy + int(np.sin(a) * rr * 0.62) + 24
            cv.d.rectangle([x - 5, y - 6, x + 5, y + 6], outline=(255, 120, 190))
    cv.d.ellipse([cx - 16, cy + 8, cx + 16, cy + 44], outline=(255, 200, 90), width=3)
    tw = text_w("GOLDEN LOTUS", 4)
    text(cv.d, cx - tw // 2, cy + 64, "GOLDEN LOTUS", (255, 214, 110), 4)
    text(cv.d, 760, 140, "NOODLES", (80, 240, 230), 3)
    cv.rect(758, 164, 758 + text_w("NOODLES", 3), 167, (60, 180, 180))
    # menu board and a calendar
    cv.rect(850, 120, 1010, 236, (20, 20, 24), (90, 70, 40))
    for i, s in enumerate(["PHO", "RAMEN", "WONTON", "DUMPLING", "CONGEE"]):
        text(cv.d, 862, 130 + i * 20, s, (240, 230, 190), 2); text(cv.d, 960, 130 + i * 20, str(6 + i) + ".50", (240, 200, 90), 2)
    # the kitchen pass-through: bright window, steam, a cook's silhouette
    cv.rect(180, 250, 330, 358, (30, 20, 20), (110, 90, 60))
    cv.vgrad(186, 256, 324, 352, (255, 210, 130), (220, 130, 70))
    cv.rect(230, 290, 262, 352, (60, 36, 30))                                                 # cook
    cv.d.ellipse([234, 272, 258, 298], fill=(60, 36, 30)); cv.rect(232, 262, 260, 274, (230, 226, 214))
    cv.glow(255, 310, 100, 80, (255, 170, 80), 0.6, clip=(186, 256, 324, 352))
    cv.rect(180, 356, 330, 364, (160, 130, 80), (70, 50, 30))
    # the counter, long, with six stools
    cv.rect(380, 368, 800, 380, (200, 160, 100), (90, 60, 40))
    cv.rect(380, 380, 800, 421, (100, 40, 44), (50, 20, 24))
    for x in range(390, 800, 24):
        cv.d.line([x, 384, x, 418], fill=(76, 30, 34))
    for i, sx in enumerate(range(410, 800, 66)):
        cv.rect(sx, 392, sx + 30, 402, (40, 130, 120), (20, 70, 64))
        cv.rect(sx + 12, 402, sx + 18, 454, (90, 90, 100)); cv.rect(sx + 2, 452, sx + 28, 458, (70, 70, 80))
    for bx in (430, 540, 700):                                                               # bowls and chopsticks
        cv.d.ellipse([bx, 358, bx + 34, 372], fill=(230, 226, 214), outline=(90, 90, 100))
        cv.d.ellipse([bx + 4, 360, bx + 30, 368], fill=(210, 150, 70))
        cv.d.line([bx + 20, 356, bx + 40, 346], fill=(60, 40, 30), width=2)
    cv.rect(612, 340, 628, 368, (200, 70, 70), (80, 20, 20)); cv.rect(616, 336, 624, 342, (230, 220, 200))  # chilli oil
    # booths along the right
    for bx in (840, 1020):
        cv.rect(bx, 330, bx + 150, 421, (96, 30, 40), (40, 12, 18))
        cv.vgrad(bx + 6, 336, bx + 144, 410, (126, 40, 52), (74, 24, 34))
        cv.rect(bx + 46, 380, bx + 150, 392, (210, 170, 110), (80, 56, 40))                  # the table
        cv.rect(bx + 90, 392, bx + 98, 421, (70, 70, 80))
        cv.d.line([bx + 20, 340, bx + 20, 404], fill=(40, 12, 18), width=2)
    cv.rect(1196, 262, 1258, 421, (40, 38, 60), (20, 18, 32))                                # a jukebox glowing
    cv.d.pieslice([1196, 262, 1258, 324], 180, 360, fill=(40, 38, 60))
    for k in range(5):
        cv.rect(1204, 286 + k * 14, 1250, 292 + k * 14, [(255, 80, 150), (80, 220, 230), (255, 214, 110)][k % 3])
    cv.glow(1227, 330, 120, 100, (255, 60, 150), 0.45, clip=(40, 80, W - 40, 497))
    # lanterns hanging
    for lx in (360, 700, 960):
        cv.d.line([lx, 52, lx, 92], fill=(50, 30, 20), width=2)
        cv.d.ellipse([lx - 14, 92, lx + 14, 128], fill=(220, 50, 50), outline=(110, 20, 24))
        cv.rect(lx - 6, 90, lx + 6, 94, (230, 190, 90)); cv.rect(lx - 6, 126, lx + 6, 130, (230, 190, 90))
        cv.glow(lx, 112, 80, 70, (255, 90, 70), 0.45, clip=(40, 80, W - 40, 421))
    cv.glow(580, 440, 300, 50, (255, 180, 110), 0.25, clip=(40, 421, W - 40, 497))
    door_in(cv, "OPEN", (255, 200, 150))
    cv.shade(40, 80, W - 40, 120, 0.25)
    cv.save("golden_lotus.png")
    meta = dict(width=W, height=H, feet_y=FEET, walk_min=65, walk_max=W - 65, door=DOOR, door_floor_y=DOOR_FLOOR,
                sprite_scale=2.75, hall_light=[255, 190, 130], name="Golden Lotus")
    return "golden_lotus", cv, meta


# ---------------------------------------------------------------- the back lane
def back_lane():
    W = 1320
    cv = Canvas(W)
    cv.bricks(0, 0, W, 530, (62, 40, 46), (24, 16, 22), bw=26, bh=11, jitter=12)       # the backs of the buildings
    cv.vgrad(0, 0, W, 90, (6, 4, 14), (0, 0, 0))                                          # roofline / night sky above
    a = np.asarray(cv.img).astype(float)
    a[:, :] *= np.linspace(0.55, 0.9, 530 + 70)[:, None, None][:H]
    cv.img = Image.fromarray(a.clip(0, 255).astype("uint8")); cv.d = ImageDraw.Draw(cv.img)
    # windows, boarded or dark, and a fire escape zig-zagging down the middle
    for x in (230, 330, 800, 900, 1050):
        cv.rect(x, 130, x + 50, 200, (16, 14, 24), (70, 50, 50))
        if x in (330, 900):
            cv.rect(x + 3, 133, x + 47, 197, (96, 70, 40))
            cv.d.line([x + 3, 133, x + 47, 197], fill=(60, 40, 24), width=2)
    cv.rect(790, 238, 970, 244, (50, 52, 60))
    for k in range(3):
        y = 120 + k * 100
        cv.rect(430, y, 620, y + 6, (30, 32, 38), (60, 62, 70))
        for x in range(432, 620, 14):
            cv.d.line([x, y - 26, x, y], fill=(30, 32, 38))
        cv.d.line([430, y - 26, 620, y - 26], fill=(40, 42, 48), width=2)
        cv.d.line([440 + k * 40, y + 6, 600 - k * 40, y + 100], fill=(32, 34, 40), width=3)
    # pipes
    cv.rect(700, 52, 712, 421, (62, 66, 72), (30, 32, 36)); cv.rect(1180, 52, 1190, 421, (62, 66, 72), (30, 32, 36))
    # the wet ground, with puddles that mirror the light
    cv.vgrad(0, 421, W, 530, (66, 66, 86), (36, 36, 52))
    cv.noise(0, 421, W, 530, 4)
    cv.rect(0, 421, W, 425, (70, 72, 84))
    for (px, py, pw) in [(240, 470, 140), (520, 452, 90), (880, 480, 200), (1100, 458, 110)]:
        cv.d.ellipse([px, py, px + pw, py + 16], fill=(62, 54, 90))
    # the laundromat's back door at the left, with a caged lamp
    bx, by = 95, 222
    door_in(cv, "", (28, 30, 44))
    cv.rect(bx, by, bx + 100, DOOR_FLOOR, (98, 102, 114), (34, 36, 44))
    cv.vgrad(bx + 4, by + 4, bx + 96, DOOR_FLOOR - 2, (116, 120, 132), (78, 82, 94))
    cv.rect(bx + 10, by + 130, bx + 30, by + 140, (200, 170, 60))
    cv.rect(bx + 40, by + 20, bx + 90, by + 28, (150, 60, 60))
    cv.rect(bx + 20, by - 40, bx + 80, by - 22, (46, 44, 50), (20, 20, 24))
    cv.rect(bx + 24, by - 36, bx + 76, by - 26, (255, 232, 170))
    cv.glow(bx + 50, by - 30, 220, 230, (255, 190, 100), 0.55)
    # dumpsters and bins: the bins at 520..640 are the ones to search
    cv.rect(520, 330, 660, 421, (30, 86, 74), (14, 44, 38))
    cv.rect(514, 322, 666, 334, (40, 110, 94), (14, 44, 38))
    cv.rect(520, 354, 660, 358, (22, 62, 54))
    text(cv.d, 536, 368, "WASTE", (170, 220, 200), 2)
    for bx2 in (700, 748):
        cv.rect(bx2, 372, bx2 + 40, 421, (74, 74, 84), (30, 30, 38))
        cv.rect(bx2 - 3, 366, bx2 + 43, 374, (96, 96, 108), (30, 30, 38))
    cv.rect(1010, 392, 1060, 421, (120, 88, 56), (60, 40, 28)); cv.rect(1030, 372, 1090, 421, (130, 96, 60), (60, 40, 28))   # crates
    cv.rect(300, 400, 330, 421, (60, 60, 70))
    # chain-link gate at the far end, the street's neon beyond
    cv.rect(1240, 250, 1320, 421, (18, 10, 26))
    cv.glow(1280, 320, 100, 160, (240, 60, 150), 0.6, clip=(1240, 250, 1320, 421))
    for x in range(1240, 1320, 8):
        cv.d.line([x, 250, x - 40, 421], fill=(80, 84, 96)); cv.d.line([x, 250, x + 40, 421], fill=(80, 84, 96))
    cv.glow(580, 330, 170, 120, (60, 160, 150), 0.2, clip=(0, 250, W, 530))
    cv.glow(240, 470, 200, 30, (255, 190, 100), 0.35, clip=(0, 421, W, 530))
    cv.shade(0, 0, W, 530, 0.12)
    cv.save("back_lane.png")
    meta = dict(width=W, height=H, feet_y=FEET, walk_min=45, walk_max=W - 150, door=DOOR, door_floor_y=DOOR_FLOOR,
                sprite_scale=2.75, hall_light=[200, 170, 120], name="The back lane", exit_to="laundromat", rain=True)
    return "back_lane", cv, meta


# ---------------------------------------------------------------- people
SK = (216, 168, 130)


def px(a, x, y, col):
    if 0 <= x < a.shape[1] and 0 <= y < a.shape[0]:
        a[y, x] = (*col, 255)


def box(a, x0, y0, x1, y1, col):
    for y in range(y0, y1):
        for x in range(x0, x1):
            px(a, x, y, col)


def rim(a):
    """Pink on the left edge, cyan on the right, like the detective, plus a dark outline."""
    out = a.copy()
    h, w = a.shape[:2]
    for y in range(h):
        for x in range(w):
            if a[y, x, 3] == 0:
                continue
            l = x == 0 or a[y, x - 1, 3] == 0
            r = x == w - 1 or a[y, x + 1, 3] == 0
            if l:
                out[y, x, :3] = (out[y, x, :3] * 0.6 + np.array([255, 60, 170]) * 0.4).astype("uint8")
            if r:
                out[y, x, :3] = (out[y, x, :3] * 0.6 + np.array([60, 220, 255]) * 0.4).astype("uint8")
    return out


def person_front(breath, p):
    a = np.zeros((80, 32, 4), "uint8")
    top = 80 - p["h"]
    cx = 16
    skin, coat, pants, shoes = p["skin"], p["coat"], p["pants"], p.get("shoes", (24, 20, 26))
    hair = p["hair"]
    # legs
    box(a, cx - 7, 80 - 22, cx - 1, 79, pants); box(a, cx + 1, 80 - 22, cx + 7, 79, pants)
    box(a, cx - 8, 77, cx - 1, 80, shoes); box(a, cx + 1, 77, cx + 8, 80, shoes)
    # coat / body
    bw = p["bw"]
    y0 = top + 16 + breath
    box(a, cx - bw, y0, cx + bw, 80 - p["coatlen"], coat)
    box(a, cx - bw - 2, y0 + 2, cx - bw, y0 + 26, coat); box(a, cx + bw, y0 + 2, cx + bw + 2, y0 + 26, coat)   # arms
    box(a, cx - bw - 2, y0 + 26, cx - bw, y0 + 30, skin); box(a, cx + bw, y0 + 26, cx + bw + 2, y0 + 30, skin)   # hands
    if p.get("apron"):
        box(a, cx - bw + 2, y0 + 8, cx + bw - 2, 80 - p["coatlen"], p["apron"])
        box(a, cx - 1, y0, cx + 1, y0 + 8, p["apron"])
    if p.get("belt"):
        box(a, cx - bw, y0 + 18, cx + bw, y0 + 21, p["belt"]); box(a, cx + 3, y0 + 21, cx + 6, y0 + 28, (150, 150, 160))
    if p.get("tie"):
        box(a, cx - 1, y0, cx + 1, y0 + 14, p["tie"])
    if p.get("lapel"):
        for i in range(10):
            px(a, cx - 1 - i // 3, y0 + i, p["lapel"]); px(a, cx + i // 3, y0 + i, p["lapel"])
    if p.get("badge"):
        box(a, cx + 3, y0 + 6, cx + 6, y0 + 9, (230, 200, 90))
    # head
    hy = top + 2 + breath
    box(a, cx - 5, hy + 4, cx + 5, hy + 15, skin)
    box(a, cx - 2, hy + 15, cx + 2, hy + 17, skin)
    px(a, cx - 3, hy + 8, (24, 20, 26)); px(a, cx + 2, hy + 8, (24, 20, 26))
    if p.get("scar"):
        box(a, cx - 4, hy + 6, cx - 1, hy + 7, (170, 90, 90))
    if p.get("glasses"):
        box(a, cx - 4, hy + 7, cx - 1, hy + 10, (30, 30, 40)); box(a, cx + 1, hy + 7, cx + 4, hy + 10, (30, 30, 40))
        px(a, cx - 3, hy + 8, (180, 220, 240)); px(a, cx + 2, hy + 8, (180, 220, 240))
    box(a, cx - 2, hy + 12, cx + 2, hy + 13, (150, 80, 80))
    style = p["style"]
    if style == "bun":
        box(a, cx - 6, hy + 1, cx + 6, hy + 6, hair); box(a, cx - 3, hy - 2, cx + 3, hy + 2, hair)
        box(a, cx - 6, hy + 5, cx - 5, hy + 10, hair); box(a, cx + 5, hy + 5, cx + 6, hy + 10, hair)
    elif style == "short":
        box(a, cx - 6, hy + 1, cx + 6, hy + 6, hair); box(a, cx - 6, hy + 5, cx - 5, hy + 8, hair); box(a, cx + 5, hy + 5, cx + 6, hy + 8, hair)
    elif style == "hood":
        box(a, cx - 7, hy + 1, cx + 7, hy + 7, coat); box(a, cx - 7, hy + 6, cx - 5, hy + 16, coat); box(a, cx + 5, hy + 6, cx + 7, hy + 16, coat)
        box(a, cx - 5, hy + 3, cx + 5, hy + 6, hair)
    elif style == "cap":
        box(a, cx - 6, hy, cx + 6, hy + 5, p["hat"]); box(a, cx - 7, hy + 4, cx + 7, hy + 6, p["hat"]); box(a, cx - 2, hy + 1, cx + 2, hy + 3, (230, 200, 90))
        box(a, cx - 6, hy + 5, cx - 5, hy + 8, hair)
    elif style == "fedora":
        box(a, cx - 9, hy + 3, cx + 9, hy + 5, p["hat"]); box(a, cx - 5, hy - 3, cx + 5, hy + 3, p["hat"]); box(a, cx - 5, hy + 1, cx + 5, hy + 2, (120, 30, 40))
    elif style == "bald":
        box(a, cx - 5, hy + 3, cx + 5, hy + 5, skin)
        box(a, cx - 6, hy + 4, cx - 5, hy + 8, hair); box(a, cx + 5, hy + 4, cx + 6, hy + 8, hair)
    return a


def person_side(phase, p):
    """Facing right, six frames of a walk: enough for a man in a grey suit crossing the sidewalk."""
    a = np.zeros((80, 32, 4), "uint8")
    top = 80 - p["h"]
    cx = 16
    skin, coat, pants, shoes = p["skin"], p["coat"], p["pants"], p.get("shoes", (24, 20, 26))
    sw = [-5, -3, 0, 4, 3, 0][phase % 6]
    sw2 = [4, 3, 0, -5, -3, 0][phase % 6]
    bob = 1 if phase % 3 == 1 else 0
    box(a, cx - 2 + sw, 80 - 22, cx + 3 + sw, 78, pants); box(a, cx - 2 + sw, 77, cx + 6 + sw, 80, shoes)
    box(a, cx - 2 + sw2, 80 - 22, cx + 3 + sw2, 78, pants); box(a, cx - 2 + sw2, 77, cx + 6 + sw2, 80, shoes)
    y0 = top + 16 + bob
    box(a, cx - 4, y0, cx + 4, 80 - p["coatlen"], coat)
    box(a, cx - 1 + sw2 // 3, y0 + 2, cx + 2 + sw2 // 3, y0 + 24, coat)
    box(a, cx - 1 + sw2 // 3, y0 + 24, cx + 2 + sw2 // 3, y0 + 28, skin)
    if p.get("bag"):
        box(a, cx + 2, y0 + 24, cx + 12, y0 + 34, p["bag"])
    hy = top + 2 + bob
    box(a, cx - 3, hy + 4, cx + 4, hy + 15, skin); box(a, cx + 4, hy + 8, cx + 6, hy + 11, skin)
    px(a, cx + 2, hy + 8, (24, 20, 26))
    if p.get("scar"):
        box(a, cx + 1, hy + 6, cx + 4, hy + 7, (170, 90, 90))
    box(a, cx - 6, hy + 3, cx + 4, hy + 5, p.get("hat", p["hair"])); box(a, cx - 4, hy - 3, cx + 3, hy + 3, p.get("hat", p["hair"])); box(a, cx - 4, hy + 1, cx + 3, hy + 2, p.get("band", (40, 40, 48)))
    box(a, cx - 4, hy + 5, cx - 3, hy + 9, p["hair"])
    return a


PEOPLE = [
    # Mrs. Tam: small, grey bun, an apron over a plum cardigan
    dict(h=70, bw=7, skin=SK, hair=(170, 170, 178), coat=(104, 44, 74), pants=(40, 34, 52), apron=(206, 200, 182), coatlen=24, style="bun"),
    # Danny: tall, nervous, a faded hoodie with the hood half up
    dict(h=79, bw=7, skin=(224, 178, 140), hair=(24, 20, 26), coat=(72, 90, 120), pants=(40, 44, 60), coatlen=24, style="hood"),
    # Rosa: night nurse, teal scrubs under a long cardigan, hair up
    dict(h=75, bw=7, skin=(172, 118, 88), hair=(40, 24, 24), coat=(46, 130, 128), pants=(40, 110, 108), coatlen=22, style="bun", badge=True),
    # Mr. Kwok: blue coveralls, a tool belt, short hair, a scar through the left eyebrow
    dict(h=77, bw=8, skin=(214, 166, 120), hair=(20, 18, 22), coat=(44, 78, 130), pants=(40, 70, 118), coatlen=22, style="short", belt=(110, 74, 40), scar=True),
    # Officer Brennan: navy uniform, cap, a badge
    dict(h=80, bw=8, skin=(226, 178, 148), hair=(120, 70, 50), coat=(34, 44, 84), pants=(26, 32, 62), coatlen=20, style="cap", hat=(26, 34, 70), badge=True, shoes=(14, 12, 16)),
    # Kwok again, the way he looks on a Tuesday night: grey suit, grey hat, a gym bag
    dict(h=78, bw=8, skin=(214, 166, 120), hair=(20, 18, 22), coat=(112, 116, 124), pants=(96, 100, 108), coatlen=20, style="fedora", hat=(84, 88, 96),
         tie=(150, 30, 50), lapel=(88, 92, 100), scar=True, bag=(36, 38, 44), band=(40, 40, 48)),
]


def people():
    cols = 8
    sheet = np.zeros((80 * len(PEOPLE), 32 * cols, 4), "uint8")
    for r, p in enumerate(PEOPLE):
        frames = [person_front(0, p), person_front(1, p)] + [person_side(i, p) for i in range(6)]
        for c, f in enumerate(frames):
            sheet[r * 80:(r + 1) * 80, c * 32:(c + 1) * 32] = rim(f)
    return Image.fromarray(sheet, "RGBA")


def main(out):
    os.makedirs(os.path.join(out, "rooms"), exist_ok=True)
    for build in (laundromat, golden_lotus, back_lane):
        name, cv, meta = build()
        # the png was saved relative to cwd by the builders; move it into place
        src = f"{name}.png"
        cv.save(os.path.join(out, "rooms", src))
        if os.path.exists(src):
            os.remove(src)
        with open(os.path.join(out, "rooms", f"{name}.json"), "w") as f:
            json.dump(meta, f, indent=2)
        print("room", name, meta["width"])
    people().save(os.path.join(out, "npcs.png"))
    with open(os.path.join(out, "npcs.json"), "w") as f:
        json.dump(dict(sprite_w=32, sprite_h=80, idle_frames=2, walk_frames=6,
                       rows=["tam", "danny", "rosa", "kwok", "brennan", "kwok_suit"]), f, indent=2)
    print("people written")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "app/src/main/assets")
