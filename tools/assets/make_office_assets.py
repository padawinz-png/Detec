"""Builds the detective's office (Neon Noon, side-on like the street) for the game.

    python3 tools/assets/make_office_assets.py app/src/main/assets

Writes:
  office.png    the whole room as one strip, 1440x600 game pixels, no detective in it
  office.json   where the game needs things: walk line, room ends, the door back out
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "concepts"))
import make_office_side as s  # noqa: E402
import make_office_concepts as oc  # noqa: E402


def main(out):
    os.makedirs(out, exist_ok=True)
    s.DESIGN["detective"] = None
    strip = s.render_strip()
    strip.save(os.path.join(out, "office.png"))
    # intro-player variant: no bottle behind the phone and no painted-on rain (the player animates the rain itself)
    if os.environ.get("INTRO_OFFICE"):
        s.DESIGN.update(bottle=False, rain=0)
        clean = s.render_strip()
        merged = strip.copy()          # keep the committed pixels everywhere except the window glass and the bottle
        for box in ((497, 130, 747, 334), (664, 338, 688, 374)):
            merged.paste(clean.crop(box), box[:2])
        merged.save(os.environ["INTRO_OFFICE"])
    cam = oc.Camera(**s.make_camera())

    def px(p):
        x, y = cam.project(cam.to_cam(np.asarray(p, float)))
        return int(round(x)), int(round(y))

    dl, dt = px((0.55, 2.04, s.RD))
    dr, db = px((1.55, 0.0, s.RD))
    _, feet = px((s.RW / 2, 0, s.WALK_Z))
    left, _ = px((0.25, 0, s.WALK_Z))
    right, _ = px((s.RW - 0.25, 0, s.WALK_Z))
    meta = dict(width=strip.width, height=strip.height, feet_y=feet, walk_min=left, walk_max=right,
                door=dict(x=dl, y=dt, w=dr - dl, h=db - dt), door_floor_y=db, sprite_scale=2.75,
                hall_light=[255, 214, 150])
    with open(os.path.join(out, "office.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print("office written", meta)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "app/src/main/assets")
