"""The Neon Noon office (concept 10) seen all the way round: 8 phone frames, 45 degrees apart.

    python3 tools/concepts/make_office_pan.py OUT_DIR
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(__file__))
import make_office_concepts as oc  # noqa: E402

W, H = oc.W, oc.H
DESIGN = oc.D(seed=10, blinds_down=0.55, blinds_open=0.35, neon_power=3.4, wall="#3a2440",
              detective=(2.4, 4.45), haze=2.0, front_wall=True, desk=(2.3, 3.3), door_x=99,
              coat_rack=False, rack_detail=(0.42, 4.05), left_door=2.75, files_back=True,
              shelf_z=1.1, rug=True, extras=True, couch=(0.35, 1.8), floor_lamp=(0.35, 0.2), cork=(0.55, 1.75, 1.5, 2.3))
EYE = (3.0, 1.62, 1.55)
START = 6                          # begin the strip at the office door, on the far left
VIEWS = ["Window & desk", "Corner", "Bookshelf & plant", "Front corner", "Calendar", "Cooler, safe, clock", "Office door", "Coat rack & files"]


def main(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    frames = []
    for i in range(8):
        k = (i + START) % 8
        yaw = k * math.pi / 4          # 0 = looking at the window (+z), turning right
        tgt = (EYE[0] + math.sin(yaw), EYE[1] - 0.12, EYE[2] + math.cos(yaw))
        raw = Image.fromarray(oc.render(DESIGN, dict(pos=EYE, target=tgt, fov=86), seed=500))
        raw.resize((W * 4, H * 4), Image.NEAREST).save(os.path.join(out_dir, f"pan-{i + 1}.png"))
        frames.append(raw.resize((W * 2, H * 2), Image.NEAREST))
        print("frame", i + 1)
    gap, pad, title_h, lab = 6, 40, 150, 70
    fw, fh = frames[0].size
    sheet = Image.new("RGB", (pad * 2 + 8 * fw + 7 * gap, title_h + fh + lab + pad), (12, 12, 14))
    d = ImageDraw.Draw(sheet)
    ft = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 64)
    fs = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 26)
    fn = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 30)
    d.text((pad, 30), "CASEFILE  -  the office all the way round (Neon Noon)", font=ft, fill=(230, 220, 200))
    d.text((pad + 4, 108), "Standing in the middle of the room and turning right, 45 degrees per phone screen, starting at the office door. "
           "The last frame wraps back to the first.", font=fs, fill=(150, 150, 150))
    for i, f in enumerate(frames):
        x = pad + i * (fw + gap)
        sheet.paste(f, (x, title_h))
        k = (i + START) % 8
        d.text((x + 8, title_h + fh + 14), f"{k * 45}°  {VIEWS[k]}", font=fn, fill=(235, 225, 205))
    sheet.save(os.path.join(out_dir, "office-pan.png"))
    print("sheet", sheet.size)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "office_pan")
