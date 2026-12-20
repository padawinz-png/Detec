import sys, inspect, textwrap
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
from PIL import Image
import make_game_assets as g
v, m = g.v, g.m
C = m.C

# ---------- new kerb props
def mailbox(cv, x):
    blue = C("#1c3a7a"); y = m.CURB_TOP - 4
    for k in range(30):
        half = 8 if k < 22 else 8 - (k - 21)
        for xx in range(-half, half + 1):
            lit = 1.0 + 0.45 * (xx < -half + 2) - 0.35 * (xx > half - 2)
            cv.p(x + xx, y - k, blue * lit)
    cv.r(x - 6, y - 17, x + 7, y - 15, (8, 8, 10)); cv.r(x - 5, y - 9, x + 6, y - 8, (200, 190, 150))
    cv.r(x - 6, y, x - 3, y + 4, blue * 0.5); cv.r(x + 4, y, x + 7, y + 4, blue * 0.5)
    cv.occ[y - 30:y + 4, x - 10:x + 11] = True

def news_box(cv, x):
    red = C("#a02a1e"); y = m.CURB_TOP - 4
    cv.r(x - 9, y - 26, x + 10, y, red); cv.r(x - 9, y - 26, x - 7, y, red * 1.4)
    cv.r(x - 6, y - 22, x + 7, y - 12, (24, 30, 40)); cv.r(x - 5, y - 21, x + 6, y - 14, (190, 180, 150), 0.6)
    cv.r(x - 3, y - 9, x + 4, y - 6, (60, 60, 64)); cv.r(x - 8, y - 29, x + 9, y - 26, red * 0.8)
    cv.r(x - 8, y, x - 6, y + 4, (30, 30, 34)); cv.r(x + 7, y, x + 9, y + 4, (30, 30, 34))
    cv.occ[y - 29:y + 4, x - 11:x + 12] = True

def parking_meter(cv, x):
    gr = C("#6a707a"); y = m.CURB_TOP - 4
    cv.r(x - 1, y - 28, x + 2, y, gr * 0.8)
    for k in range(12):
        half = 5
        for xx in range(-half, half + 1):
            cv.p(x + xx, y - 40 + k, gr * (1.3 if xx < -3 else 0.8 if xx > 3 else 1.0))
    cv.r(x - 3, y - 38, x + 4, y - 33, (40, 70, 60)); cv.r(x - 2, y - 37, x + 3, y - 34, (120, 220, 160), 0.7)
    cv.light(x, y - 36, "#60e0a0", 8, 0.12)
    cv.occ[y - 40:y + 2, x - 7:x + 8] = True

def barrel_fire(cv, x, rng):
    rust = C("#5a3a2a"); y = m.CURB_TOP - 4
    for k in range(26):
        half = 10 if 3 < k < 22 else 9
        for xx in range(-half, half + 1):
            lit = 1.0 + 0.5 * (xx < -half + 3) - 0.4 * (xx > half - 3)
            cv.p(x + xx, y - k, rust * lit * (0.7 if k in (8, 17) else 1.0))
    for fy in range(8):
        for xx in range(-7, 8):
            if rng.random() < 0.8 - fy * 0.09 - abs(xx) * 0.04:
                col = ["#ffd060", "#ff9030", "#ff5a20"][min(2, fy // 3)]
                cv.p(x + xx, y - 27 - fy, C(col), layer="emi")
                cv.p(x + xx, y - 27 - fy, C(col))
    cv.light(x, y - 30, "#ff8a30", 70, 0.55)
    cv.occ[y - 36:y + 2, x - 12:x + 13] = True

def phone_booth(cv, x):
    """a red kiosk, the kind that survives in rough districts"""
    red = C("#7a1612"); y = m.CURB_TOP - 4; w = 14
    cv.r(x - w, y - 70, x + w, y, red * 0.55)
    cv.r(x - w, y - 70, x - w + 3, y, red * 1.2); cv.r(x + w - 3, y - 70, x + w, y, red * 0.7)
    cv.r(x - w, y - 72, x + w, y - 68, red * 1.0)
    for r0 in range(3):
        cv.r(x - w + 5, y - 62 + r0 * 17, x + w - 5, y - 50 + r0 * 17, (230, 200, 130), 0.9)
        cv.r(x - w + 5, y - 62 + r0 * 17, x + w - 5, y - 50 + r0 * 17, (230, 200, 130), 0.5, ) if False else None
        cv.r(x - w + 5, y - 62 + r0 * 17, x + w - 5, y - 50 + r0 * 17, C("#ffc870") * 0.5, layer="emi")
    cv.light(x, y - 40, "#ffc070", 60, 0.5)
    cv.occ[y - 72:y, x - w:x + w + 1] = True

def render(seed, alley_after, lamp_off, lamp_step, manholes, prop_plan, bus_x, shop_first):
    v.BUS_STOP_X = bus_x
    g.ALLEY_AFTER = alley_after
    src = inspect.getsource(g.render_near)
    src = src.replace("lamps = list(range(60, WORLD_W, 175))", "lamps = list(range(LAMP_OFF, WORLD_W, LAMP_STEP))")
    src = src.replace("manholes = [190, 520, 880]", "manholes = MANHOLES")
    src = src.replace("drains=[30, 330, 700, 980]", "drains=[120, 450, 760, 1040]")
    src = src.replace('shops.remove("laundromat"); shops.insert(0, "laundromat")', 'shops.remove(SHOP_FIRST); shops.insert(0, SHOP_FIRST)')
    # replace the prop placement loop
    a = src.index("    for k, px in enumerate(range(120")
    b = src.index("    v.bus_stop_front")
    src = src[:a] + "    for kind, px in PROPS:\n        PROPFN[kind](cv, px) if kind != 'fire' else barrel_fire(cv, px, rng)\n" + src[b:]
    ns = dict(g.__dict__)
    ns.update(LAMP_OFF=lamp_off, LAMP_STEP=lamp_step, MANHOLES=manholes, SHOP_FIRST=shop_first, PROPS=prop_plan,
              PROPFN=dict(hydrant=v.hydrant, trash=v.trash_can, mail=mailbox, news=news_box, meter=parking_meter, booth=phone_booth),
              barrel_fire=barrel_fire, mailbox=mailbox)
    exec(textwrap.dedent(src), ns)
    return ns["render_near"](seed)

if __name__ == "__main__":
    seed = int(sys.argv[1]); out = sys.argv[2]
    props = [("trash", 40), ("meter", 100), ("booth", 215), ("hydrant", 330), ("trash", 395), ("news", 470),
             ("mail", 560), ("meter", 610), ("trash", 700), ("fire", 960), ("hydrant", 1040), ("news", 840), ("meter", 905)]
    props = [p for p in props]
    near, front, meta = render(seed, 5, 130, 205, [90, 400, 760], props, 330, "noodle")
    far = g.render_far(seed + 7)
    far = np.array(Image.fromarray(far).resize((g.WORLD_W, g.H), Image.NEAREST))
    bg = Image.fromarray(far).convert("RGBA")
    bg.alpha_composite(Image.fromarray(near, "RGBA")); bg.alpha_composite(Image.fromarray(front, "RGBA"))
    bg = bg.convert("RGB").resize((2160, 1200), Image.NEAREST); bg.save(out); print(meta["alley"], meta["lamps"])
